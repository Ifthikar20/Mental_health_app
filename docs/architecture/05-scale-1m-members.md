# 05. At 1,000,000 monthly members

The architecture is the same as at 100,000. What changes is that the delivery contract is now worth more than any engineering task, the hot paths get their own services and data stores, and operations become a discipline with rehearsals.

## The load

| | Value |
|---|---:|
| Active members per day | 200,000 |
| Streams per day | 240,000 (168,000 video, 72,000 audio) |
| Streams started in the busiest hour | 48,000 |
| Watching or listening at once, busiest minutes | about 14,880 |
| Delivery rate at that moment | 18.6 Gbps |
| Requests per second at the delivery network | 4,160 |
| Data delivered per month | 628 TB |
| Minutes delivered per month | 67 million |
| Requests to the delivery network per month | 1.14 billion |
| API requests per second at peak | 463 |
| Playback authorizations per second at peak | 27 |
| Progress reports per second at peak | 496 (about 4.5 million a day) |

How a normal busy evening sits against the limits:

| Limit | Default | Busiest moment at this size | Share used |
|---|---:|---:|---:|
| CloudFront data rate per distribution | 150 Gbps | 18.6 Gbps | 12% |
| CloudFront requests per second per distribution | 250,000 | 4,160 | under 2% |
| S3 reads per second per prefix | 5,500 | about 208, if 95% of requests are served from cache | 4% |
| Amazon IVS concurrent live views per region | 15,000 | 5,000 in one assumed session | 33% |

A normal evening is comfortable. The limits matter for events, which file `06` covers.

## What the media path costs

| Line | Monthly |
|---|---:|
| CloudFront, pay-as-you-go list: data | $27,802 |
| CloudFront, pay-as-you-go list: requests | $1,135 |
| CloudFront, pay-as-you-go list: images (9 TB and 240 million requests, file `01` section 10) | $510 |
| S3, renditions (21.4 TB) | $493 |
| S3, originals (27.8 TB, Glacier Instant Retrieval) | $111 |
| MediaConvert, 400 hours of new video and 200 of audio, Basic tier | $1,187 |
| Amazon IVS, 60 live sessions of one hour with 5,000 viewers | $17,880 |

### The delivery contract

At list prices delivery averages 4.6 cents a gigabyte. AWS's published Premium plan ladder ends at 600 TB and 6 billion requests a month for $10,000, which works out to under 1.7 cents a gigabyte. At 628 TB you are just past the top of that ladder, where AWS asks you to contact sales for custom pricing.

The gap between list and that published reference is roughly $19,000 a month. No engineering project at this size returns as much as that conversation. Prepare for it:

- Twelve months of terabytes, requests and peak gigabits per second, from your own logs.
- The split by region, since rates differ outside North America and Europe.
- Your event calendar, with expected peaks.
- A second quote. At this volume other delivery networks will bid for the traffic.

AWS also offers a Savings Bundle on pay-as-you-go, worth up to 30% in exchange for a one-year spend commitment.

### A second delivery network

Large streaming services often split traffic across two networks, for resilience and for negotiating strength. I would not do it yet. It adds a traffic-steering layer, a second set of signed-access rules, and data transfer charges from AWS to the other network. Revisit it if a delivery outage ever costs you an evening.

### Delivering fewer bytes: do the arithmetic first

The measures from file `04` still come first: limit the rendition to the screen, make audio easy, tune the ladder. A second, more efficient video codec is the next idea people reach for, and at this size it roughly breaks even:

- Video is about 612 TB of the 628 TB delivered each month.
- Assume 60% of streams play on devices that can use HEVC, and that HEVC needs 30% fewer bytes for the same quality. Both figures are assumptions to test. The saving is then about 110 TB a month, worth about $3,300 at the marginal rate of 3 cents a gigabyte.
- A second ladder in HEVC for 400 new hours a month is about 336,000 normalized minutes on MediaConvert's Professional tier, also about $3,300.

So it pays only once delivery volume grows well past this, or if your negotiated rate stays high. Leave it for now.

## What to run

| Part | At this size | Change from 100,000 members |
|---|---|---|
| API | About 20 tasks, autoscaled between 12 and 40 | From 3 to 4 |
| Playback service | 4 tasks, autoscaled | From 2. It handles 27 authorizations and about 500 progress reports a second at peak |
| Workers | Autoscaled per queue on backlog | |
| Database | A large primary, several read replicas, RDS Proxy, the biggest tables partitioned by month | Partitioning and more replicas |
| Redis | Separate clusters: cache, realtime fan-out, playback positions | One cluster becomes three |
| Search | A dedicated search service | New |
| Playback events | Player events go to a stream, then S3, queried with Athena | New. Statistics no longer touch PostgreSQL |
| Media | As before, plus a copy of the `media` and `masters` buckets in a second region | The copies are new |
| Regions | One active, one warm standby | Standby is new |

This is the "large" stage of the 9 December design, with the media parts filled in.

### The database and playback

Twenty API tasks with five workers each hold 100 database connections before the worker and realtime services are counted, as the earlier design noted. Playback adds none, because the playback service talks only to Redis.

What playback does add is rows:

- `playback_session` gains about 240,000 rows a day, more than 87 million a year. Partition it by month and drop or archive old partitions.
- `playback_progress` holds one row per member and session, updated in batches. It stays bounded.
- Individual progress reports, about 4.5 million a day, live only in Redis.

Creator statistics should read from the event store in S3, not from these tables.

### A second region for media

Playback is the product, so the media path gets more protection than the rest:

- Replicate `masters` to a second region. These files are the one thing that cannot be recreated.
- Replicate `media` as well, about 21 TB, and configure CloudFront with both buckets as an origin group. If the first bucket stops answering, CloudFront fetches from the second.
- Popular sessions keep playing from CloudFront's caches even while an origin is down. The copy protects the long tail.

Rehearse the failover twice a year. A standby that nobody has switched to usually fails the first time it is needed.

## Live sessions

Sixty one-hour sessions a month with 5,000 viewers each is 300,000 viewer-hours, about $17,880 at up to 720p. That makes live the second largest media cost.

- At up to 1080p the same schedule costs about $35,640. Keep 720p as the ceiling unless a session needs more.
- Listeners who receive only audio are billed at a tenth of the 720p rate. Offer audio-only for guided practices.
- One session of 5,000 is inside the default limit of 15,000 concurrent views. Two popular sessions at once, or one announced to everyone, is not. Have the limit raised well above your largest plausible audience.

## Operations

- **An on-call rotation,** with a written response for "members cannot play video".
- **A load test each quarter** that includes the big hour in file `06`, run against a copy of production and aimed at your own services. AWS does not permit load tests against a CloudFront origin that has Origin Shield enabled, which the media distribution does. File `06` has the details.
- **A failover rehearsal twice a year:** database, then media origin.
- **A monthly cost review** with one number at the top, cost per delivered hour, and the ten most expensive sessions below it.
- **Player health on the main dashboard:** time to first frame, share of streams that stall, and failures by device and app version.

## What breaks first

From the earlier design: realtime fan-out, very busy spaces, and cost. This set adds:

1. **The delivery contract lapses or was never made,** and list prices apply to 628 TB.
2. **The live limit.** A session outgrows 15,000 concurrent views because nobody asked for more.
3. **A standby that was never exercised.**
4. **Statistics queries on the primary database.** Move them to the event store before they become an incident.

## Sources

Checked on 10 December 2026. Prices: see `00-README.md`.

- [CloudFront pay-as-you-go pricing](https://aws.amazon.com/cloudfront/pricing/pay-as-you-go) (tiers, Savings Bundle, custom pricing, charges for traffic to other networks)
- [CloudFront Premium plan usage levels](https://docs.aws.amazon.com/PricingPlanManager/latest/UserGuide/plans.html) (the ladder up to 600 TB, and custom pricing above it)
- [CloudFront endpoints and quotas](https://docs.aws.amazon.com/general/latest/gr/cf_region.html)
- [Using CloudFront Origin Shield in a multi-CDN deployment](https://aws.amazon.com/blogs/networking-and-content-delivery/using-cloudfront-origin-shield-to-protect-your-origin-in-a-multi-cdn-deployment)
- [Amazon S3 performance guidelines](https://docs.aws.amazon.com/AmazonS3/latest/userguide/optimizing-performance.html)
- [AWS Elemental MediaConvert pricing](https://aws.amazon.com/mediaconvert/pricing) (HEVC multipliers)
- [Amazon IVS pricing](https://aws.amazon.com/ivs/pricing/) and [quotas](https://docs.aws.amazon.com/ivs/latest/LowLatencyUserGuide/service-quotas.html)
