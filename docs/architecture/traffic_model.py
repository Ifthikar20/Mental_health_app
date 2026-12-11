#!/usr/bin/env python3
"""Traffic and media-cost model for the streaming architecture notes.

Every figure in the Markdown files comes from this script. Change the
assumptions at the top, run it again, and you get your own tables:

    python3 traffic_model.py            # readable report
    python3 traffic_model.py --json     # the same numbers as JSON

Prices are US list prices checked on 10 December 2026 (see 00-README.md for
the sources). They exclude tax, support plans and any negotiated discount.

What is an assumption and what is a published figure: everything in the block
named "assumptions", the ladder bitrates, the library and live-session sizes in
TIERS, and the image figures are assumptions. Everything in the block named
"prices" and the service defaults further down are published figures.
"""
import json
import math
import sys

# ---------------------------------------------------------------- assumptions
A = {
    "dau_share": 0.20,         # share of monthly members active on a given day
    "streams_per_dau": 1.2,    # streams started per active member per day
    "video_share": 0.70,       # share of streams that are video (the rest are audio only)
    "video_minutes": 9.0,      # average minutes watched per video stream
    "audio_minutes": 10.0,     # average minutes listened per audio stream
    "peak_hour_share": 0.20,   # share of a day's streams that start in the busiest hour
    "burst": 2.0,              # busiest minutes compared with the average of that hour
    "video_mbps": 1.8,         # average delivered bitrate of a video stream, audio included
    "audio_mbps": 0.096,       # the audio-only rendition
    "segment_seconds": 6,      # HLS segment length
    "manifests_per_stream": 3,
    "api_per_dau": 40,         # API requests per active member per day
    "api_peak": 5.0,           # busiest hour compared with the daily average
    "rps_per_task": 25,        # planning capacity of one API task (half of its limit)
    "heartbeat_seconds": 30,   # how often a player reports progress
    "days": 30,
}

# The encoding ladder: (name, video kbit/s, MediaConvert multiplier for AVC up to 30 fps)
LADDER = [("1080p", 4500, 2), ("720p", 2500, 2), ("540p", 1400, 1), ("360p", 700, 1), ("234p", 300, 1)]
AUDIO_KBPS = 96                # one AAC-LC stereo rendition
SOURCE_MBPS = 12               # typical upload (mezzanine) bitrate; an assumption
AUDIO_SOURCE_GB_PER_HOUR = 0.5 # typical audio upload (WAV or high-bitrate file); an assumption

# --------------------------------------------------------------------- prices
CF_TIERS = [(1, 0.0), (9, 0.085), (40, 0.080), (100, 0.060), (350, 0.040), (524, 0.030), (4096, 0.025)]  # TB, $/GB
CF_LAST = 0.020                # above 5 PB
CF_HTTPS_PER_10K = 0.0100
CF_FREE_REQUESTS = 10_000_000
CF_PLANS = [  # name, $/month, TB allowance, requests allowance (millions)
    ("Free", 0, 0.1, 1), ("Pro", 15, 50, 10), ("Business", 200, 50, 125), ("Premium", 1000, 50, 500),
    ("Premium L2", 1450, 75, 750), ("Premium L3", 2250, 125, 1250), ("Premium L4", 3500, 200, 2000),
    ("Premium L5", 6000, 350, 3500), ("Premium L6", 10000, 600, 6000),
]
CF_PLAN_S3_CREDIT_GB = {"Free": 5, "Pro": 50, "Business": 1000, "Premium": 5000}  # offsets S3 Standard storage
S3_STANDARD = 0.023            # $/GB-month, first 50 TB
S3_GLACIER_IR = 0.004          # $/GB-month
MC_BASIC = [(100_000, 0.0075), (900_000, 0.0053), (19_000_000, 0.0038)]
MC_PRO = [(50_000, 0.0120), (950_000, 0.0096), (9_000_000, 0.0072), (float("inf"), 0.0036)]
MC_AUDIO_BASIC, MC_AUDIO_PRO = 0.4, 0.39
MC_AUDIO_NORMALIZATION_PRO = 0.17  # Professional add-on, billed on top of the audio output
IVS_INPUT_STANDARD = 2.00      # $/hour of live input
IVS_OUT = {"audio": [0.0072, 0.0066, 0.0060, 0.0056, 0.0048], "sd": [0.036, 0.033, 0.030, 0.028, 0.024],
           "hd": [0.072, 0.066, 0.060, 0.056, 0.048], "fullhd": [0.144, 0.132, 0.120, 0.112, 0.096]}
IVS_BANDS = [10_000, 40_000, 100_000, 350_000, float("inf")]
STREAM_STORED_PER_1000, STREAM_DELIVERED_PER_1000 = 5.0, 1.0   # Cloudflare Stream, $ per 1,000 minutes
MUX_FREE_MINUTES, MUX_PER_MINUTE, MUX_STORED_PER_MINUTE = 100_000, 0.0008, 0.0024  # 720p list

# Images (thumbnails, posters, avatars): assumptions, replace with measurements
IMAGE_MB_PER_ACTIVE_DAY = 1.5
IMAGE_REQUESTS_PER_ACTIVE_DAY = 40
IMAGE_KB = IMAGE_MB_PER_ACTIVE_DAY * 1000 / IMAGE_REQUESTS_PER_ACTIVE_DAY
IMAGES_PER_STREAM_START = IMAGE_REQUESTS_PER_ACTIVE_DAY / A["streams_per_dau"]

# AWS Fargate, Linux x86, US East: the task size is the 9 December design's 2 vCPUs, with 4 GB assumed
FARGATE_VCPU_HOUR, FARGATE_GB_HOUR = 0.04048, 0.004445
TASK_VCPU, TASK_GB = 2, 4
TASK_HOUR_USD = TASK_VCPU * FARGATE_VCPU_HOUR + TASK_GB * FARGATE_GB_HOUR

# The looping banner video behind the frosted glass: tiny, because nobody sees its detail
BANNER_KBPS, BANNER_SECONDS = 200, 10
API_WORKERS_PER_TASK = 5
PLAYBACK_RPS_PER_TASK = 200    # planning rate for a lean heartbeat service; confirm with a load test
IVS_CHAT_SENT_PER_1000, IVS_CHAT_DELIVERED_PER_1000 = 0.56, 0.008

# Defaults that matter for the big-hour scenario
CF_QUOTA_GBPS, CF_QUOTA_RPS = 150, 250_000
IVS_QUOTA_VIEWS = 15_000
S3_GET_PER_PREFIX = 5_500

GB_PER_VIDEO_MIN = A["video_mbps"] * 60 / 8 / 1000
GB_PER_AUDIO_MIN = A["audio_mbps"] * 60 / 8 / 1000
REQ_PER_VIDEO_MIN = 2 * 60 / A["segment_seconds"]   # one video and one audio segment
REQ_PER_AUDIO_MIN = 60 / A["segment_seconds"]


def banded(amount, bands, last=None):
    """Price an amount across volume bands [(size, rate), ...]."""
    left, cost = amount, 0.0
    for size, rate in bands:
        take = min(left, size)
        cost += take * rate
        left -= take
        if left <= 0:
            return cost
    return cost + left * (last if last is not None else bands[-1][1])


def cloudfront_transfer(gb):
    return banded(gb, [(tb * 1000, rate) for tb, rate in CF_TIERS], CF_LAST)


def cloudfront_marginal(tb_already):
    edge = 0
    for tb, rate in CF_TIERS:
        edge += tb
        if tb_already < edge:
            return rate
    return CF_LAST


def plan_that_fits(tb, requests):
    for name, price, tb_allow, req_allow in CF_PLANS:
        if tb <= tb_allow and requests <= req_allow * 1e6:
            return name, price
    return "custom pricing", None


def ivs_output(hours, kind):
    return banded(hours, list(zip(IVS_BANDS, IVS_OUT[kind])))


LADDER_KBPS = sum(k for _, k, _ in LADDER) + AUDIO_KBPS
OUTPUT_GB_PER_HOUR = LADDER_KBPS * 3600 / 8 / 1e6
SOURCE_GB_PER_HOUR = SOURCE_MBPS * 3600 / 8 / 1000
AUDIO_GB_PER_HOUR = AUDIO_KBPS * 3600 / 8 / 1e6
NORM_BASIC = sum(m for *_, m in LADDER) + MC_AUDIO_BASIC
NORM_PRO = sum(m for *_, m in LADDER) + MC_AUDIO_PRO


def encode_cost(video_hours, audio_hours, professional):
    bands = MC_PRO if professional else MC_BASIC
    per_video = NORM_PRO if professional else NORM_BASIC
    per_audio = MC_AUDIO_PRO if professional else MC_AUDIO_BASIC
    return banded(video_hours * 60 * per_video + audio_hours * 60 * per_audio, bands)


TIERS = {  # members: video library h, audio library h, new video h/month, new audio h/month, live (sessions, hours, viewers)
    1_000: (50, 20, 10, 5, (4, 0.5, 40)),
    10_000: (200, 80, 30, 15, (8, 0.5, 200)),
    100_000: (1_000, 300, 100, 50, (20, 0.75, 1_000)),
    1_000_000: (5_000, 1_500, 400, 200, (60, 1.0, 5_000)),
}


def tier(mau):
    lib_v, lib_a, new_v, new_a, (live_n, live_h, live_viewers) = TIERS[mau]
    dau = mau * A["dau_share"]
    streams = dau * A["streams_per_dau"]
    v, a = streams * A["video_share"], streams * (1 - A["video_share"])
    vmin, amin = v * A["video_minutes"], a * A["audio_minutes"]
    gb_month = (vmin * GB_PER_VIDEO_MIN + amin * GB_PER_AUDIO_MIN) * A["days"]
    req_month = (vmin * REQ_PER_VIDEO_MIN + amin * REQ_PER_AUDIO_MIN + streams * A["manifests_per_stream"]) * A["days"]
    peak_starts = streams * A["peak_hour_share"]
    vc = peak_starts * A["video_share"] * A["video_minutes"] / 60 * A["burst"]
    ac = peak_starts * (1 - A["video_share"]) * A["audio_minutes"] / 60 * A["burst"]
    api_avg = dau * A["api_per_dau"] / 86400
    api_peak = api_avg * A["api_peak"]
    needed = max(1, math.ceil(api_peak / A["rps_per_task"]))
    transfer = cloudfront_transfer(gb_month)
    requests = max(req_month - CF_FREE_REQUESTS, 0) / 10_000 * CF_HTTPS_PER_10K
    plan, plan_price = plan_that_fits(gb_month / 1000, req_month)
    out_gb = lib_v * OUTPUT_GB_PER_HOUR + lib_a * AUDIO_GB_PER_HOUR
    src_gb = lib_v * SOURCE_GB_PER_HOUR + lib_a * AUDIO_SOURCE_GB_PER_HOUR
    live_hours = live_n * live_h
    viewer_hours = live_hours * live_viewers
    video_minutes_month = vmin * A["days"]
    all_minutes_month = (vmin + amin) * A["days"]
    stored_minutes = (lib_v + lib_a) * 60
    s3_usd = out_gb * S3_STANDARD + src_gb * S3_GLACIER_IR
    encode = encode_cost(new_v, new_a, False)
    credit_gb = CF_PLAN_S3_CREDIT_GB.get(plan.split(" ")[0], 0)
    plan_total = None if plan_price is None else plan_price + max(out_gb - credit_gb, 0) * S3_STANDARD + src_gb * S3_GLACIER_IR + encode
    banner_kb = BANNER_KBPS * BANNER_SECONDS / 8
    img_gb = dau * IMAGE_MB_PER_ACTIVE_DAY / 1000 * A["days"]
    img_req = dau * IMAGE_REQUESTS_PER_ACTIVE_DAY * A["days"]
    img_usd = (cloudfront_transfer(gb_month + img_gb) - transfer) + (
        max(req_month + img_req - CF_FREE_REQUESTS, 0) - max(req_month - CF_FREE_REQUESTS, 0)) / 10_000 * CF_HTTPS_PER_10K
    return {
        "images_gb_per_month": img_gb, "images_requests_per_month": img_req, "images_payg_usd": img_usd,
        "images_share_of_data": img_gb / gb_month, "images_share_of_requests": img_req / req_month,
        "plan_with_images": plan_that_fits((gb_month + img_gb) / 1000, req_month + img_req)[0],
        "aws_payg_total_usd": transfer + requests + s3_usd + encode, "aws_plan_total_usd": plan_total,
        "payg_usd_per_delivered_minute": (transfer + requests) / all_minutes_month,
        "plan_usd_per_delivered_minute": None if plan_price is None else plan_price / all_minutes_month,
        "banner_loop_kb": banner_kb, "banner_tb_per_month_worst_case": dau * banner_kb / 1e9 * A["days"],
        "db_connections_from_api": max(2, needed + 1) * API_WORKERS_PER_TASK,
        "share_of_gbps_quota": (vc * A["video_mbps"] + ac * A["audio_mbps"]) / 1000 / CF_QUOTA_GBPS,
        "share_of_rps_quota": (vc * 2 / A["segment_seconds"] + ac / A["segment_seconds"]) / CF_QUOTA_RPS,
        "members": mau, "active_per_day": dau, "streams_per_day": streams,
        "video_streams_per_day": v, "audio_streams_per_day": a,
        "video_minutes_per_day": vmin, "audio_minutes_per_day": amin,
        "minutes_delivered_per_month": all_minutes_month,
        "tb_per_month": gb_month / 1000, "cdn_requests_per_month": req_month,
        "peak_hour_starts": peak_starts, "concurrent_at_peak": vc + ac,
        "peak_gbps": (vc * A["video_mbps"] + ac * A["audio_mbps"]) / 1000,
        "cdn_rps_at_peak": vc * 2 / A["segment_seconds"] + ac / A["segment_seconds"],
        "api_rps_average": api_avg, "api_rps_peak": api_peak,
        "api_tasks_needed": needed, "api_tasks_to_run": max(2, needed + 1),
        "authorize_rps_peak": peak_starts / 3600 * A["burst"],
        "heartbeat_rps_peak": (vc + ac) / A["heartbeat_seconds"],
        "cloudfront_transfer_usd": transfer, "cloudfront_requests_usd": requests,
        "cloudfront_payg_usd": transfer + requests,
        "cloudfront_plan": plan, "cloudfront_plan_usd": plan_price,
        "library_video_hours": lib_v, "library_audio_hours": lib_a,
        "s3_renditions_gb": out_gb, "s3_masters_gb": src_gb,
        "s3_renditions_usd": out_gb * S3_STANDARD, "s3_masters_usd": src_gb * S3_GLACIER_IR,
        "new_video_hours": new_v, "new_audio_hours": new_a,
        "encode_basic_usd": encode_cost(new_v, new_a, False), "encode_pro_usd": encode_cost(new_v, new_a, True),
        "library_encode_basic_usd": encode_cost(lib_v, lib_a, False), "library_encode_pro_usd": encode_cost(lib_v, lib_a, True),
        "live_sessions": live_n, "live_hours": live_hours, "live_viewers": live_viewers, "live_viewer_hours": viewer_hours,
        "ivs_usd": live_hours * IVS_INPUT_STANDARD + ivs_output(viewer_hours, "hd"),
        "cloudflare_stream_usd": all_minutes_month / 1000 * STREAM_DELIVERED_PER_1000 + stored_minutes / 1000 * STREAM_STORED_PER_1000,
        "mux_usd": max(video_minutes_month - MUX_FREE_MINUTES, 0) * MUX_PER_MINUTE + lib_v * 60 * MUX_STORED_PER_MINUTE,
    }


def big_hour(starts, video_share, video_minutes, audio_minutes, video_mbps, burst, browse_calls=5, personal_calls=3):
    v, a = starts * video_share, starts * (1 - video_share)
    vc, ac = v * video_minutes / 60, a * audio_minutes / 60
    gb = v * video_minutes * video_mbps * 60 / 8 / 1000 + a * audio_minutes * GB_PER_AUDIO_MIN
    req = v * video_minutes * REQ_PER_VIDEO_MIN + a * audio_minutes * REQ_PER_AUDIO_MIN + starts * A["manifests_per_stream"]
    rps_avg = vc * 2 / A["segment_seconds"] + ac / A["segment_seconds"]
    gbps_avg = (vc * video_mbps + ac * A["audio_mbps"]) / 1000
    conc_peak = (vc + ac) * burst
    api_all = starts * (browse_calls + personal_calls) / 3600 * burst
    api_personal = starts * personal_calls / 3600 * burst
    img_req = starts * IMAGES_PER_STREAM_START
    return {
        "images_requests": img_req, "images_rps_average": img_req / 3600, "images_rps_peak": img_req / 3600 * burst,
        "images_gb": img_req * IMAGE_KB / 1e6, "images_share_of_requests": img_req / req,
        "cdn_rps_peak_with_images": rps_avg * burst + img_req / 3600 * burst,

        "starts": starts, "concurrent_average": vc + ac, "concurrent_peak": conc_peak,
        "gbps_average": gbps_avg, "gbps_peak": gbps_avg * burst,
        "cdn_rps_average": rps_avg, "cdn_rps_peak": rps_avg * burst,
        "tb": gb / 1000, "cdn_requests": req, "mb_per_stream": gb * 1000 / starts,
        "authorize_rps_average": starts / 3600, "authorize_rps_peak": starts / 3600 * burst,
        "heartbeat_rps_30s": conc_peak / 30, "heartbeat_rps_60s": conc_peak / 60,
        "api_rps_peak_uncached": api_all, "api_rps_peak_catalog_cached": api_personal,
        "api_tasks_uncached": math.ceil(api_all / A["rps_per_task"]) + 1,
        "api_tasks_catalog_cached": math.ceil(api_personal / A["rps_per_task"]) + 1,
        "playback_tasks_30s": math.ceil(conc_peak / 30 / PLAYBACK_RPS_PER_TASK), "playback_tasks_60s": math.ceil(conc_peak / 60 / PLAYBACK_RPS_PER_TASK),
        "api_tasks_if_heartbeats_hit_api": math.ceil(conc_peak / 30 / A["rps_per_task"]),
        "db_connections_uncached": (math.ceil(api_all / A["rps_per_task"]) + 1) * API_WORKERS_PER_TASK,
        "gbps_peak_if_waves_flatten_to_1_5x": gbps_avg * 1.5,
        "usd_per_stream_at_006": gb * 0.06 / starts,
        "origin_rps_at_95": rps_avg * burst * 0.05, "origin_rps_at_98": rps_avg * burst * 0.02, "origin_rps_at_99": rps_avg * burst * 0.01,
        "share_of_gbps_quota": gbps_avg * burst / CF_QUOTA_GBPS, "share_of_rps_quota": rps_avg * burst / CF_QUOTA_RPS,
        "transfer_usd_by_rate": {str(rate): gb * rate for rate in (0.085, 0.080, 0.060, 0.040, 0.030)},
        "requests_usd": req / 10_000 * CF_HTTPS_PER_10K,
    }


def live_hour(viewers, mbps, hours=1.0):
    viewer_hours = viewers * hours
    return {
        "viewers": viewers, "gbps": viewers * mbps / 1000, "tb": viewers * hours * 3600 * mbps / 8 / 1e6,
        "cdn_rps": viewers * 2 / A["segment_seconds"], "heartbeat_rps_30s": viewers / 30, "heartbeat_rps_60s": viewers / 60,
        "playback_tasks_30s": math.ceil(viewers / 30 / PLAYBACK_RPS_PER_TASK), "playback_tasks_60s": math.ceil(viewers / 60 / PLAYBACK_RPS_PER_TASK),
        "poll_rps_every_10s": viewers / 10,
        "chat_usd_2000_messages": 2000 / 1000 * IVS_CHAT_SENT_PER_1000 + 2000 * viewers / 1000 * IVS_CHAT_DELIVERED_PER_1000,
        "share_of_gbps_quota": viewers * mbps / 1000 / CF_QUOTA_GBPS, "times_ivs_quota": viewers / IVS_QUOTA_VIEWS,
        "ivs_usd": {k: hours * IVS_INPUT_STANDARD + ivs_output(viewer_hours, k) for k in IVS_OUT},
        "cloudfront_usd_if_only_traffic": cloudfront_transfer(viewers * hours * 3600 * mbps / 8 / 1000),
    }


def build():
    return {
        "assumptions": A,
        "images": {"kb_per_image": IMAGE_KB, "images_per_stream_start": IMAGES_PER_STREAM_START,
                   "mb_per_active_day": IMAGE_MB_PER_ACTIVE_DAY, "requests_per_active_day": IMAGE_REQUESTS_PER_ACTIVE_DAY},
        "fargate": {"task_hour_usd": TASK_HOUR_USD, "task_month_usd": TASK_HOUR_USD * 730,
                    "usd_27_tasks_two_hours": 27 * 2 * TASK_HOUR_USD, "usd_41_tasks_two_hours": 41 * 2 * TASK_HOUR_USD},
        "per_minute": {"gb_per_video_minute": GB_PER_VIDEO_MIN, "gb_per_audio_minute": GB_PER_AUDIO_MIN,
                       "mb_per_audio_hour": AUDIO_GB_PER_HOUR * 1000, "gb_per_video_hour": GB_PER_VIDEO_MIN * 60,
                       "cdn_usd_per_video_hour_at_0085": GB_PER_VIDEO_MIN * 60 * 0.085,
                       "cdn_usd_per_audio_hour_at_0085": AUDIO_GB_PER_HOUR * 0.085,
                       "video_to_audio_ratio": GB_PER_VIDEO_MIN / GB_PER_AUDIO_MIN},
        "ladder": {"kbps_total": LADDER_KBPS, "output_gb_per_hour": OUTPUT_GB_PER_HOUR, "source_gb_per_hour": SOURCE_GB_PER_HOUR,
                   "audio_gb_per_hour": AUDIO_GB_PER_HOUR, "normalized_basic": NORM_BASIC, "normalized_pro": NORM_PRO,
                   "encode_usd_per_video_hour_basic": 60 * NORM_BASIC * MC_BASIC[0][1],
                   "encode_usd_per_video_hour_pro": 60 * NORM_PRO * MC_PRO[0][1],
                   "encode_usd_per_audio_hour_basic": 60 * MC_AUDIO_BASIC * MC_BASIC[0][1],
                   "encode_usd_per_audio_hour_pro": 60 * MC_AUDIO_PRO * MC_PRO[0][1],
                   "encode_usd_per_audio_hour_pro_normalized": 60 * (MC_AUDIO_PRO + MC_AUDIO_NORMALIZATION_PRO) * MC_PRO[0][1],
                   "encode_usd_per_video_hour_pro_normalized": 60 * (NORM_PRO + MC_AUDIO_NORMALIZATION_PRO) * MC_PRO[0][1],
                   "segment_kb": {name: kbps * A["segment_seconds"] / 8 for name, kbps, _ in LADDER} | {"audio": AUDIO_KBPS * A["segment_seconds"] / 8}},
        "tiers": {str(m): tier(m) for m in TIERS},
        "members_for_100k_peak_hour": 100_000 / (A["dau_share"] * A["streams_per_dau"] * A["peak_hour_share"]),
        "big_hour": {
            "A_mixed": big_hour(100_000, A["video_share"], A["video_minutes"], A["audio_minutes"], A["video_mbps"], 2.0),
            "A_audio_only": big_hour(100_000, 0.0, 0, A["audio_minutes"], A["video_mbps"], 2.0),
            "B_video_spike": big_hour(100_000, 1.0, 15, 0, 3.0, 3.0),
            "B_capped_720p": big_hour(100_000, 1.0, 15, 0, 2.0, 3.0),
        },
        "live": {"C_100k_hd": live_hour(100_000, 2.0), "example_1000_hd": live_hour(1_000, 2.0), "example_200_hd_half_hour": live_hour(200, 2.0, 0.5)},
    }


def show(d, indent=0):
    for k, v in d.items():
        pad = " " * indent
        if isinstance(v, dict):
            print(f"{pad}{k}:")
            show(v, indent + 2)
        elif isinstance(v, float):
            print(f"{pad}{k:34s} {v:,.4f}" if abs(v) < 10 else f"{pad}{k:34s} {v:,.2f}")
        else:
            print(f"{pad}{k:34s} {v:,}" if isinstance(v, int) else f"{pad}{k:34s} {v}")


if __name__ == "__main__":
    result = build()
    if "--json" in sys.argv:
        json.dump(result, sys.stdout, indent=1)
    else:
        show(result)
