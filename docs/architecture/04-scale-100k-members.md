# 04. At 100,000 monthly members

The size where delivery becomes the largest line on the bill and a single popular release can outrun autoscaling. Most of the work here is about cost and about smoothing sudden arrivals. Raw capacity is still easy.

## The load

| | Value |
|---|---:|
| Active members per day | 20,000 |
| Streams per day | 24,000 (16,800 video, 7,200 audio) |
| Streams started in the busiest hour | 4,800 |
| Watching or listening at once, busiest minutes | about 1,488 |
| Delivery rate at that moment | 1.9 Gbps |
| Requests per second at the delivery network | 416 |
| Data delivered per month | 62.8 TB |
| Minutes delivered per month | 6.7 million |
| Requests to the delivery network per month | 114 million |
| API requests per second at peak | 46 |
| Playback authorizations per second at peak | 2.7 |
| Progress reports per second at peak | 50 |

At 1.9 Gbps the platform uses just over 1% of CloudFront's default limit of 150 Gbps for one distribution.

## What the media path costs

| Line | Monthly |
|---|---:|
| CloudFront, pay-as-you-go: data | $4,732 |
| CloudFront, pay-as-you-go: requests | $104 |
| CloudFront, pay-as-you-go: images (0.9 TB and 24 million requests, file `01` section 10) | $78 |
| S3, renditions (4.3 TB) | $99 |
| S3, originals (5.5 TB, Glacier Instant Retrieval) | $22 |
| MediaConvert, 100 hours of new video and 50 of audio, Basic tier | $342 |
| Amazon IVS, 20 live sessions of 45 minutes with 1,000 viewers | $1,080 |

Session delivery is 40 times the cost of storage. That ratio decides where effort goes: nothing you do to S3 storage classes will matter, and anything that removes delivered bytes will.

### Three ways to pay for delivery

| Option | Monthly | Per delivered minute | Notes |
|---|---:|---:|---|
| CloudFront pay-as-you-go, list | $4,837 | $0.00072 | No commitment. Every spike is billed |
| CloudFront Premium plan, level 2 | $1,450 | $0.00022 | Covers 75 TB and 750 million requests. Level 3 at $2,250 covers 125 TB. Includes origin load reduction, the plan's version of Origin Shield, and a credit against 5 TB of S3 storage |
| CloudFront custom pricing | ask AWS | | Available from a commitment of 10 TB a month for a year |

Images fit inside the same plan level: with them the month is 63.7 TB and about 138 million requests.

For comparison, the same session traffic at list prices is about $7,086 on Cloudflare Stream and about $3,693 on Mux at its 720p rate, counting video minutes only.

The same caution as in file `03` applies to plans: the plan documentation does not mention video, allowances are soft, and sustained use above an allowance can lead AWS to serve you from fewer or more distant locations. At $3,400 a month of difference it is worth a conversation with AWS now. Go in with three numbers from your own logs: terabytes per month, peak gigabits per second, and requests per month.

### Ways to deliver fewer bytes

1. **Do not send 1080p to a phone.** Have the player limit the rendition to the size of the video element. On a phone held upright the picture is small enough that 540p is hard to tell from 1080p.
2. **Make audio the easy choice.** A clear "audio only" control, and automatic audio when the screen locks. Each member who listens uses about 5% of the data of one who watches.
3. **Check the ladder against real sessions.** If a calm talking head looks the same at 1,800 kbps as at 2,500 kbps, lower the 720p ceiling.
4. **Give each banner loop the size it needs.** File `01`, section 9.

## What to run

| Part | At this size | Change from 10,000 members |
|---|---|---|
| API | 3 to 4 tasks, autoscaled | One more task |
| Playback service | 2 tasks | **New.** The authorize and heartbeat endpoints run as their own service from the same codebase, with their own task count |
| Workers | 2 to 4 tasks, queues split by urgency: moderation, media, notifications | Notifications get their own queue |
| Database | A larger PostgreSQL instance, Multi-AZ, behind RDS Proxy, with one read replica | The replica is new |
| Cache | A Redis primary with a replica | The replica is new |
| Realtime service | Built, for live sessions | New |
| Media | As before, plus Origin Shield | Origin Shield is new |
| Regions | One, with backups copied to a second | The copy is new |

This matches the growth stage in the 9 December design. The playback service and Origin Shield are the additions from this set.

### Why split out a playback service now

At 50 progress reports a second, one task carries it, so this is not about capacity today. It is about separation:

- A busy evening of viewing cannot slow the community feed, and a slow feed query cannot stop people pressing play.
- The playback service never opens a database connection. It reads entitlements from Redis and writes positions to Redis. It can therefore scale without touching the database connection budget, which is the limit on everything else.
- It is the part that has to grow fastest in a big hour (file `06`). Splitting it while traffic is calm is far easier than during an event.

### Cache the catalog at the edge

A program page, a session page and a creator page are the same for every member, apart from progress and follow state. Split each into two calls:

- **The shared part.** Returned with a header that lets CloudFront keep it for 60 seconds. A thousand members opening the same new session then cost the API one request a minute.
- **The personal part.** Progress, follows and entitlement. Small, never cached at the edge.

This is rule 3 of the earlier design ("cache what many members read") applied one level further out. It cuts the API's share of a release-day rush by more than half, as file `06` shows.

## The release-day rush

The designs show creators with 12,400, 22,000 and 31,000 followers. Follow the numbers for one release:

- A creator with 31,000 followers publishes, and everyone is notified at once.
- Suppose 20% press play within 10 minutes. That is 6,200 streams in 10 minutes, against 4,800 in a normal busiest hour.
- At 8 API calls per start, the API sees about 83 requests a second, nearly double the normal peak of 46. Three tasks plan for 75. Autoscaling needs a minute or two to add more.
- Delivery rises to somewhere between 7 and 10 Gbps for a while. CloudFront does not notice.

The fix costs nothing: **send the notification in waves.** Six waves five minutes apart spread the same 6,200 starts over half an hour, and the API sees about 28 requests a second. Add the edge-cached catalog and it falls further. You control the size of this spike, because you send the notification.

## S3 at this size

About 4.3 TB of renditions and 5.5 TB of originals. Leave the renditions in the Standard class. Cheaper classes bill a minimum object size of 128 KB and a minimum stay of 30 days or more, and an HLS library is millions of files, many of them under 128 KB. The saving would be a few tens of dollars against a delivery bill in the thousands.

Worth doing instead:

- Turn on S3 Storage Lens or an inventory report, and check monthly that `uploads` and `live-recordings` are being emptied.
- When a session is encoded again, delete the old revision's files after 30 days.

## Encoding at this size

A hundred hours of new video and fifty of audio a month is $342 on the Basic tier and $546 on Professional. Encoding the whole library again, for example after changing the ladder, is a one-time cost of about $2,611. Do that in batches over a few days, on a separate MediaConvert queue, so new uploads are not stuck behind it.

## Live sessions

Twenty sessions a month of 45 minutes with 1,000 viewers is 15,000 viewer-hours: about $1,080 at up to 720p. Two things to settle:

- **Resolution.** Delivering at up to 1080p doubles the delivery cost. A guided practice does not need it.
- **The limit.** The default is 15,000 concurrent live views in a region. A session announced to 100,000 members could pass it. Ask for a higher limit before the first big one, not on the day.

## What breaks first

From the earlier design: slow queries, database connections, notification rushes and the moderation queue. This set adds:

1. **The delivery bill.** It is now the largest infrastructure cost. Review it monthly, by session.
2. **A release-day rush.** Covered above.
3. **A bulk import behind the encoding queue.** A separate queue for re-encodes.
4. **Progress reports written straight to the database.** If any code path does this, it will show up now as write load. Redis first, batches after, as in file `01`.

## Move to the next file when

- Data delivered passes about 300 TB a month.
- More than about 5,000 people are watching at once at the busiest moment.
- You are planning an event meant to reach most of the membership in one evening. Read file `06` first.

## Sources

Checked on 10 December 2026. Prices: see `00-README.md`.

- [CloudFront pay-as-you-go pricing](https://aws.amazon.com/cloudfront/pricing/pay-as-you-go) (tiers, custom pricing commitment)
- [CloudFront Premium plan usage levels](https://docs.aws.amazon.com/PricingPlanManager/latest/UserGuide/plans.html)
- [CloudFront flat-rate pricing plans, developer guide](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/flat-rate-pricing-plan.html)
- [CloudFront: Origin Shield](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/origin-shield.html)
- [Amazon S3 pricing](https://aws.amazon.com/s3/pricing/) (minimum object sizes and durations)
- [AWS Elemental MediaConvert pricing](https://aws.amazon.com/mediaconvert/pricing)
- [Amazon IVS pricing](https://aws.amazon.com/ivs/pricing/) and [quotas](https://docs.aws.amazon.com/ivs/latest/LowLatencyUserGuide/service-quotas.html)
- [Cloudflare Stream pricing](https://developers.cloudflare.com/stream/pricing) and [Mux pricing](https://mux.com/pricing)
