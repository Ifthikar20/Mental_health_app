# Streaming at scale: architecture notes

**Draft v3, 10 December 2026.** A companion to the [system design of 9 December](../system-design.md). That document covered the application: Django, load balancing, the database, security. This set covers the media: how video and audio are stored, encoded and delivered, what that takes at each size, and what happens when 100,000 streams start in one hour.

Prices and service limits were checked on the date above against the sources at the end of each file. Traffic figures are assumptions to design against, not forecasts. No load test was run and nothing was deployed, so every capacity figure here is the output of a model. The section "How sure each number is" sorts the statements in this set by where they come from, "What changed in v2" lists the corrections made in the second pass, and "What changed in v3" lists what followed from two decisions made later the same day: nothing can be downloaded, and talk lives only in Community.

## The files

| File | What it answers |
|---|---|
| `01-media-pipeline.md` | How a video, an audio session or an image gets from a creator's upload to a member's screen: the S3 buckets, encoding, audio streaming, CloudFront, signed access, live sessions, the banner video behind the glass, and images. This part is the same at every size |
| `02-scale-1k-members.md` | What to run at 1,000 monthly members |
| `03-scale-10k-members.md` | What to run at 10,000 |
| `04-scale-100k-members.md` | What to run at 100,000 |
| `05-scale-1m-members.md` | What to run at 1,000,000 |
| `06-100k-streams-in-one-hour.md` | The design that carries 100,000 streams in one hour, with the limits to raise and a runbook |
| `07-real-world-references.md` | How Netflix, Hotstar, Prime Video, Mindvalley and AWS's own reference design are built, and what each means for this design |
| `08-no-downloads-and-the-reader.md` | What "nothing can be downloaded" takes: the reader built into the app for worksheets and books, what the rule means for video and audio, the DRM decision, and how far each protection really goes |
| `traffic_model.py` | The calculator behind every number. Change the assumptions at the top and run it again |

Read `01` first, then the size file closest to where you are, then `06`. File `07` is the outside evidence for the choices made in the others. File `08` is the one to read before promising a creator that their work cannot be copied.

## The short version

1. **Media bytes never pass through your servers.** S3 stores them, CloudFront delivers them, and the API only decides who may watch and records progress. That one rule is why the same design works from a thousand members to a million.
2. **Delivery is the bill.** At 100,000 members the model gives about $4,837 a month for CloudFront at pay-as-you-go list prices, against $121 for S3 storage and $342 for encoding new content.
3. **Audio is close to free.** An hour of audio is 43 MB. An hour of video averages 810 MB, about 19 times as much. Offering an audio version of every session is the cheapest feature in the product.
4. **Your own servers stay small.** A million members need about 20 API tasks under these assumptions, the same figure as the 9 December design.
5. **100,000 streams in one hour is mostly a delivery-network event.** In the normal mix of video and audio it peaks near 39 Gbps, about a quarter of CloudFront's default limit for one distribution. Your side needs 8 to 19 API tasks for that hour and a small separate service for progress reports. A sudden all-video spike or a single live event of that size needs limits raised in advance. File `06` has the details.

## How this fits the earlier design

The 9 December design said to start on a managed video service such as Mux or Cloudflare Stream, and listed a custom video pipeline among the things to avoid in the first year. That advice still stands for launch.

This set describes the AWS pipeline you asked about (S3, MediaConvert, CloudFront, IVS), and each size file says whether it is worth running at that size. The comparison, as monthly list prices from the model:

| Monthly members | Cloudflare Stream | Mux | AWS pipeline, CloudFront pay-as-you-go | AWS pipeline, CloudFront flat-rate plan |
|---:|---:|---:|---:|---:|
| 1,000 | $88 | $7 | $40 | not needed, pay-as-you-go is free at this size |
| 10,000 | $754 | $312 | $577 | $307 (Business plan) |
| 100,000 | $7,086 | $3,693 | $5,300 | $1,814 (Premium plan, level 2) |
| 1,000,000 | $68,910 | $36,928 | $30,728 | custom pricing |

How to read that table:

- **Cloudflare Stream** bills $1 per 1,000 minutes delivered and $5 per 1,000 minutes stored. The figure counts audio minutes as well as video.
- **Mux** gives 100,000 delivery minutes a month free, then charges from $0.0008 a minute at 720p. The figure counts video minutes only and uses the 720p rate. Delivery at 1080p costs more, and audio-only minutes are billed at a lower rate that is not included here.
- **Images are not in this table.** You serve them yourself whichever column you choose. On CloudFront pay-as-you-go they add $0, $10, $78 and $510 a month at the four sizes.
- **AWS pipeline** adds CloudFront, S3 and MediaConvert on its Basic tier. It leaves out the player, the upload flow and the analytics that the managed services include, which you would build.
- **The flat-rate column deserves caution.** AWS describes its CloudFront plans as built for websites and applications, and the plan documentation does not mention video either way. Allowances are soft limits. Confirm with AWS that a video distribution belongs on a plan before you budget around it.

The pattern: at launch a managed service costs little and saves weeks of work. Around 10,000 members Mux and the AWS pipeline cost about the same. At 100,000, Mux's 720p list rate is still lower than CloudFront pay-as-you-go, and the AWS pipeline pulls ahead only with plan or negotiated pricing. At a million it is cheaper even at list prices. Whichever you choose, keep the original uploads in your own S3 bucket from the first day, so that changing provider later means encoding again and not collecting files again.

## The traffic model

Assumptions, to be replaced with measurements as soon as there is real traffic. The rows on daily activity, API requests, task capacity and progress reports match the 9 December design.

| Assumption | Value |
|---|---|
| Share of monthly members active on a given day | 20% |
| Streams started per active member per day | 1.2 |
| Share of streams that are video (the rest are audio only) | 70% |
| Average minutes watched per video stream | 9 |
| Average minutes listened per audio stream | 10 |
| Share of a day's streams that start in the busiest hour | 20% |
| Busiest minutes compared with the average of that hour | 2 times |
| Average delivered bitrate of a video stream, audio included | 1.8 Mbps |
| Bitrate of the audio-only rendition | 96 kbps |
| API requests per active member per day, with the busiest hour at 5 times the average | 40 |
| Planning capacity of one API task | 25 requests a second |
| How often a player reports progress | every 30 seconds |
| Images loaded per active member per day | 40, averaging 37.5 KB each |

What those assumptions give at each size:

| | 1,000 | 10,000 | 100,000 | 1,000,000 |
|---|---:|---:|---:|---:|
| Active per day | 200 | 2,000 | 20,000 | 200,000 |
| Streams per day | 240 | 2,400 | 24,000 | 240,000 |
| Streams started in the busiest hour | 48 | 480 | 4,800 | 48,000 |
| Watching or listening at once, busiest minutes | 15 | 149 | 1,488 | 14,880 |
| Delivery rate at that moment | 0.02 Gbps | 0.19 Gbps | 1.9 Gbps | 18.6 Gbps |
| Requests per second at the delivery network | 4 | 42 | 416 | 4,160 |
| Data delivered per month | 0.63 TB | 6.3 TB | 62.8 TB | 628 TB |
| Requests to the delivery network per month | 1.1 million | 11.4 million | 114 million | 1.14 billion |
| Minutes delivered per month | 67,000 | 670,000 | 6.7 million | 67 million |
| Image data per month | 9 GB | 90 GB | 900 GB | 9 TB |
| Image requests per month | 240,000 | 2.4 million | 24 million | 240 million |
| API requests per second at peak | 0.5 | 4.6 | 46 | 463 |
| API tasks to run | 2 | 2 | 3 | 20 |
| Playback authorizations per second at peak | 0.03 | 0.27 | 2.7 | 27 |
| Progress reports per second at peak | 0.5 | 5 | 50 | 496 |

And the monthly cost of the media path on AWS:

| | 1,000 | 10,000 | 100,000 | 1,000,000 |
|---|---:|---:|---:|---:|
| CloudFront, sessions, pay-as-you-go | $0 | $450 | $4,837 | $28,937 |
| CloudFront, images, pay-as-you-go | $0 | $10 | $78 | $510 |
| Smallest CloudFront flat-rate plan that covers the usage | none needed | Business, $200 | Premium level 2, $1,450 | above the top level, custom pricing |
| S3, renditions | $5 | $20 | $99 | $493 |
| S3, original uploads | $1 | $4 | $22 | $111 |
| MediaConvert, new content, Basic tier | $34 | $103 | $342 | $1,187 |
| The same on the Professional tier | $55 | $164 | $546 | $1,868 |
| Amazon IVS, live sessions | $10 | $66 | $1,080 | $17,880 |

Those rows assume a library of 50, 200, 1,000 and 5,000 hours of video (plus 20, 80, 300 and 1,500 hours of audio), with 10, 30, 100 and 400 new hours of video a month (plus 5, 15, 50 and 200 of audio). Live sessions are assumed at 4 a month with 40 viewers, 8 with 200, 20 with 1,000 and 60 with 5,000, lasting 30 to 60 minutes each.

Not costed here: the application servers, database, cache and staff. Prices are United States list prices and exclude tax, support plans and negotiated discounts. Viewers outside North America and Europe cost more per gigabyte.

## Prices and limits used

| Item | Value |
|---|---|
| CloudFront data transfer, United States | First 1 TB a month free, then $0.085 a GB for the next 9 TB, $0.080 for the next 40 TB, $0.060 for the next 100 TB, $0.040 for the next 350 TB, $0.030 for the next 524 TB |
| CloudFront HTTPS requests, United States | $0.0100 per 10,000, first 10 million a month free |
| CloudFront flat-rate plans | Free $0 (100 GB, 1 million requests). Pro $15 (50 TB, 10 million). Business $200 (50 TB, 125 million). Premium $1,000 (50 TB, 500 million), with higher levels at $1,450 (75 TB), $2,250 (125 TB), $3,500 (200 TB), $6,000 (350 TB) and $10,000 (600 TB, 6 billion requests) |
| CloudFront default limits per distribution | 150 Gbps of data transfer and 250,000 requests a second, both adjustable on request |
| S3 storage | Standard $0.023 a GB-month. Glacier Instant Retrieval $0.004 a GB-month, with a 90-day minimum and $0.03 a GB to read |
| S3 request rate | At least 3,500 writes and 5,500 reads a second per prefix. AWS's current user guide now gives 11,000 reads |
| MediaConvert, Basic tier | $0.0075 per normalized minute for the first 100,000 a month, then $0.0053 |
| MediaConvert, Professional tier | $0.0120 per normalized minute for the first 50,000 a month, then $0.0096 |
| MediaConvert audio normalization | A Professional add-on, billed as a further 0.17 normalized minutes per minute |
| AWS Fargate, Linux on x86, US East | $0.04048 per vCPU-hour and $0.004445 per GB-hour, billed by the second with a one-minute minimum |
| Amazon IVS live input, Standard channel | $2.00 an hour |
| Amazon IVS live output, North America | Per viewer-hour, first 10,000 hours a month: audio only $0.0072, up to 480p $0.036, up to 720p $0.072, up to 1080p $0.144. Rates fall in four further steps |
| Amazon IVS default limit | 15,000 concurrent views per region across all channels, adjustable on request |

## How sure each number is

| Kind of statement | Examples | Where it comes from |
|---|---|---|
| Read from the provider's own page on 10 December 2026 | CloudFront prices, plan prices and allowances, the 150 Gbps and 250,000 requests-a-second defaults. MediaConvert rates and what each tier includes. Amazon IVS rates and the 15,000-view default. Fargate rates. Cloudflare Stream and Mux prices. How signed cookies, GuardDuty scanning, MediaConvert events and IVS recording behave | The sources at the end of each file |
| Read from independent pages, because AWS's page did not load its price tables for me | S3 Standard at $0.023 and Glacier Instant Retrieval at $0.004 a GB-month, and $0.03 a GB to read from it | Several write-ups of the AWS price list, the latest dated November 2026. Confirm in the AWS pricing calculator |
| Calculated | Every traffic, capacity and cost figure in the tables | `traffic_model.py`, from the prices above and the assumptions below |
| My assumptions | The traffic model. The encoding ladder and the 1.8 Mbps average. Library and live-session sizes. Image counts and weights. 25 requests a second per API task and 200 per playback task. Cache hit ratios and burst factors. The two-to-three-week build estimate | Judgment. Replace each with a measurement as soon as you have one |
| Not established | Whether AWS accepts a video distribution on a CloudFront flat-rate plan. Whether those plans support signed cookies (the plan page names signed URLs only). The exact file names MediaConvert writes. How MediaConvert bills frame-capture outputs. How long AWS takes to raise a limit | Ask AWS, or read it off the first job and the first invoice |

## What changed in v2

The second pass checked each service claim against its source again. Corrections:

1. **Audio-only playback.** It now uses the audio rendition's own playlist. v1 had the worker write an extra playlist, which is not needed.
2. **File names in the media bucket.** The listing now follows MediaConvert's naming and is marked illustrative. v1 showed names that MediaConvert does not produce.
3. **The download file.** The worker now makes it from the encoded audio. v1 implied a second MediaConvert output, which would have doubled the encoding charge for audio sessions. The cost tables always assumed one output and are unchanged.
4. **Loudness on the Professional tier.** Normalization is a billed add-on, so an hour of audio costs about 40 cents there, not 28.
5. **Signed cookies.** Added the requirement that the media hostname share the app's registered domain, the cookie that selects SHA-256, and a more exact reason for preferring cookies to signed URLs.
6. **Replays.** Amazon IVS records as HLS, and MediaConvert accepts that as input.
7. **Load testing.** AWS does not permit load tests against a CloudFront origin that has Origin Shield enabled. The runbook now says so.
8. **Images.** New: section 10 of file `01`, a row in each cost table, and image requests in the big hour.
9. **Interlaced uploads** are listed beside HDR as a case that needs the Professional tier.
10. **Task cost.** "A few dollars" in file `06` is now a calculation from Fargate's published price.

## What changed in v3

Two decisions made later on 10 December, and what they changed here:

1. **Nothing can be downloaded.** File `08` is new. In file `01`, the single audio file for offline listening is gone (item 3 above no longer applies), the `materials` bucket holds reader pages in place of original documents, the `/m/*` path serves one page at a time to the reader, and DRM moved from "not in this design" to an open decision.
2. **Talk lives only in Community.** Program and session pages have no discussion tab and no comment list. This changes the build order in the system design, not the media pipeline.
3. **Covers are drawn, not photographed.** The designs now draw session and program covers in the browser from a colour and a large figure. The image counts and costs in file `01`, section 10, and in the tables above assume an image on every card, so they are an upper bound.

No price, traffic figure or capacity figure changed in v3, and `traffic_model.py` is unchanged.

## Terms

- **Stream.** One member pressing play on one video or audio session.
- **HLS.** The delivery format used here. The media is cut into short files called segments, and a small text file called a playlist lists them. The player fetches segments one after another over ordinary HTTPS.
- **Rendition.** One encoded version of a video at one resolution and bitrate. The set of renditions is the ladder. The player moves up and down the ladder as the connection changes.
- **Delivery network (CDN).** Servers close to the viewer that keep copies of files. CloudFront is the one used here. The origin is where it fetches a file the first time, in this case S3.
- **Cache hit ratio.** The share of requests the delivery network answers from its own copy without asking the origin.
- **Signed cookie.** A cookie carrying a signature made with a key only your API holds. CloudFront checks it at the edge and refuses requests without it.
- **Normalized minute.** MediaConvert's billing unit. One minute of standard-definition output counts as one, one minute of high-definition output counts as two, and one minute of audio-only output counts as 0.4.
- **Viewer-hour.** One viewer watching a live session for one hour. Amazon IVS bills live delivery in this unit.
- **Task.** One running copy of a container, as in the 9 December design.

## Sources

Checked on 10 December 2026.

**CloudFront**

- [Pay-as-you-go pricing](https://aws.amazon.com/cloudfront/pricing/pay-as-you-go)
- [Pricing overview and flat-rate plans](https://aws.amazon.com/cloudfront/pricing/)
- [Flat-rate pricing plans, developer guide](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/flat-rate-pricing-plan.html) (allowances, what happens above them, unsupported features)
- [Premium plan usage levels](https://docs.aws.amazon.com/PricingPlanManager/latest/UserGuide/plans.html)
- [Endpoints and quotas](https://docs.aws.amazon.com/general/latest/gr/cf_region.html)

**S3**

- [Pricing](https://aws.amazon.com/s3/pricing/)
- [Performance guidelines](https://docs.aws.amazon.com/AmazonS3/latest/userguide/optimizing-performance.html)

**Encoding and live**

- [AWS Elemental MediaConvert pricing](https://aws.amazon.com/mediaconvert/pricing)
- [Amazon IVS pricing](https://aws.amazon.com/ivs/pricing/)
- [AWS Fargate pricing](https://aws.amazon.com/fargate/pricing/)
- [Amazon IVS low-latency streaming quotas](https://docs.aws.amazon.com/ivs/latest/LowLatencyUserGuide/service-quotas.html)

**Managed video services**

- [Cloudflare Stream pricing](https://developers.cloudflare.com/stream/pricing)
- [Mux pricing](https://mux.com/pricing) and [how Mux pricing works](https://www.mux.com/docs/pricing/overview)
