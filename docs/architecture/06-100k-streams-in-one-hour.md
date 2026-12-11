# 06. 100,000 streams in one hour

## The answer

1. **It is mostly a delivery-network event.** The video and audio come from CloudFront and S3, which are built for far more than this. In the normal mix of video and audio, 100,000 streams in an hour peaks near 39 Gbps, about a quarter of CloudFront's default limit for one distribution.
2. **Your servers see three small things per stream:** one authorization, a progress report every 30 seconds, and the page requests around it. At the busiest minutes that is 56 authorizations, about 1,000 progress reports and 170 to 440 page requests a second.
3. **The design that carries it is the 100,000-member design in file `04` with four things in place:** a playback service that never touches the database, the catalog cached at the edge, Origin Shield, and capacity added before the hour instead of during it.
4. **For that hour you run 8 to 19 API tasks and 6 to 8 playback tasks.** The database does no per-stream work.
5. **Two harder versions need a call to AWS first.** If all 100,000 arrive in a rush for one new video, the peak can reach 225 Gbps, above the default limit. If they all watch one live session, that is nearly seven times the default limit for Amazon IVS. Both limits can be raised, but not on the day.
6. **The delivery cost of the hour is between about $350 and $750** for the normal mix, depending on your monthly volume. That is roughly half a cent per stream.

## What "100,000 streams in one hour" can mean

The phrase covers four different hours. The design has to hold for the one you actually get.

| | A. Normal mix | A2. All audio | B. Release-day rush | C. One live session |
|---|---:|---:|---:|---:|
| What happens | 100,000 plays across the hour, 70% video and 30% audio, 9 to 10 minutes each | The same count, all audio, such as a bedtime release | A notification sends 100,000 members to one new video. 15 minutes each, mostly on Wi-Fi at high quality, arriving close together | 100,000 members watch one live session for the whole hour |
| Playing at once, average | 15,500 | 16,667 | 25,000 | 100,000 |
| Playing at once, busiest minutes | 31,000 | 33,333 | 75,000 | 100,000 |
| Delivery rate, average | 19 Gbps | 1.6 Gbps | 75 Gbps | 200 Gbps |
| Delivery rate, busiest minutes | 39 Gbps | 3.2 Gbps | 225 Gbps | 200 Gbps |
| Requests a second at the delivery network, busiest | 8,667 | 5,556 | 25,000 | 33,333 |
| Data delivered in the hour | 8.7 TB | 0.72 TB | 33.8 TB | 90 TB |
| Average per stream | 87 MB | 7.2 MB | 338 MB | 900 MB |

Reading A assumes the busiest minutes run at twice the hour's average. Reading B assumes three times, and an average of 3 Mbps. Reading C assumes 2 Mbps at 720p.

**How large is this?** Under the model in `00-README.md`, a normal busiest hour reaches 100,000 streams at about 2.1 million monthly members. It is twice the busiest hour at a million members and 21 times the busiest hour at 100,000.

## Where the load lands, for reading A

| Part | Load in the busiest minutes | What that means |
|---|---|---|
| CloudFront | 39 Gbps and 8,667 requests a second | 26% and under 4% of the default limits. Nothing to change |
| Images | About 1,850 more requests a second at CloudFront, if each play follows a screen of about 33 thumbnails | Under 1% of the default request limit, and 125 GB in the hour. Thumbnails are public and cached, so they never reach your servers |
| S3 | 87 to 433 reads a second, if CloudFront serves 99% to 95% of requests from cache | Far below the 5,500 a second that S3 offers per prefix |
| Authorizations | 56 a second | One signature and two Redis calls each |
| Progress reports | 1,033 a second at 30-second intervals, 517 at 60-second intervals | One Redis write each |
| Page and catalog requests | 444 a second if nothing is cached at the edge, 167 if the catalog is | 19 API tasks, or 8 |
| Redis | A little over 1,000 small writes a second | Well within one node |
| Database | Session records and position batches written by workers | No work per stream or per progress report |

One number shows why the playback service is separate. If progress reports went through ordinary API tasks, planned at 25 requests a second each, they alone would need 42 tasks and 210 database connections. Through a small service that only writes to Redis, planned at 200 a second per task, they need 6.

## The design

```
                  MEMBERS: 100,000 press play within the hour
                                    |
        +---------------------------+----------------------------+
        |                           |                            |
  playlists, segments      authorize, heartbeat           pages, catalog
        |                           |                            |
        v                           v                            v
+--------------------+    +--------------------+     +------------------------+
| CloudFront: media  |    | CloudFront: app    |     | CloudFront: app        |
| checks signed      |    | passes through     |     | keeps the catalog      |
| cookies at the     |    |                    |     | for 60 seconds         |
| edge, 39 Gbps      |    +--------------------+     +------------------------+
+--------------------+              |                            |
        |                           v                            v
        v                 +--------------------+     +------------------------+
+--------------------+    | Playback service   |     | API service            |
| Origin Shield      |    | 6 to 8 tasks       |     | 8 to 19 tasks          |
+--------------------+    | no database        |     | through RDS Proxy      |
        |                 +--------------------+     +------------------------+
        v                           |                            |
+--------------------+              v                            v
| S3: media          |    +--------------------+     +------------------------+
| under 450 reads    |    | Redis              |     | PostgreSQL             |
| a second           |    | entitlements,      |---->| primary and replica    |
+--------------------+    | positions          |     +------------------------+
                          +--------------------+
                           workers copy positions to PostgreSQL in batches
```

Six rules make it hold:

1. **Everything is encoded in advance and never changes.** A new session is about 900 files. Once the first viewers have pulled them through Origin Shield, CloudFront answers from its own copies and S3 is nearly idle.
2. **Origin Shield sits between the edge and S3,** so hundreds of edge locations ask one regional cache, not S3 directly.
3. **Authorization touches no database.** The access token is checked locally. Entitlement comes from Redis, cached for a few minutes. The signing key is already in memory. An authorization is a few milliseconds of CPU.
4. **Progress reports go to Redis, and the server sets the interval.** Each reply tells the player when to report next, so the interval can go from 30 to 60 seconds in the middle of an event.
5. **The catalog is cached at the edge.** The program and session pages are the same for everyone. Only progress and follow state are personal.
6. **Capacity is added before the hour, and arrivals are spread out.** A new task needs a minute or two to start. A rush arrives in seconds.

## What to change at each size

**If you are at 100,000 members** (file `04`), this hour is 21 times your normal peak:

- Scale the API from 3 tasks to 19, or to 8 once the catalog is cached at the edge. Scale the playback service from 2 tasks to 8.
- Check the database connection budget. Nineteen API tasks hold 95 connections. RDS Proxy pools them.
- Turn on Origin Shield if it is not on yet.
- Send the notification in waves.

**If you are at a million members** (file `05`), this hour is about twice a normal busy evening. Double the task counts in that file for the evening: about 40 API tasks and 8 playback tasks.

## Reading B: the release-day rush

Everything in reading A applies. The differences:

| | Reading B |
|---|---:|
| Delivery rate, busiest minutes | 225 Gbps |
| Share of CloudFront's default data-rate limit | 150% |
| Requests a second at the delivery network | 25,000 (10% of the default limit) |
| Authorizations a second | 83 |
| Progress reports a second | 2,500 at 30-second intervals, 1,250 at 60 |
| Playback tasks | 13, or 7 at the longer interval |
| Page requests a second | 667 uncached, 250 with the catalog cached |
| API tasks | 28, or 11 |

The 225 Gbps is the problem, and there are three ways to deal with it. Use them in this order:

1. **Send the notification in waves.** If spreading arrivals brings the busiest minutes down from three times the hour's average to one and a half times, the peak falls to about 113 Gbps. This costs nothing.
2. **Limit the top rendition to 720p for the event.** The average falls from 3 Mbps to about 2 Mbps. With waves the peak is then 75 Gbps.
3. **Ask AWS to raise the limit.** It is adjustable. Do this as well if the event matters, since the first two depend on member behaviour.

S3 is not at risk even here. One new session is about 900 files, and after the first few thousand requests every one of them is in CloudFront's caches.

## Reading C: one live session

Amazon IVS encodes and delivers the stream, so your servers see even less than in reading A. What matters:

- **The limit.** 100,000 concurrent views is nearly seven times the default of 15,000. Ask AWS for the increase weeks ahead and get the answer in writing.
- **Arrivals.** If everyone joins in the five minutes before the start, that is 333 playback tokens a second. Open the room 15 minutes early and the rate falls to 111.
- **Questions.** Do not hold 100,000 open connections on your own tasks for this. Members submit questions through the API. The approved list is a small file that CloudFront keeps for five seconds, so 100,000 players checking every ten seconds make 10,000 requests a second at CloudFront and a handful at your API. The question being answered travels inside the stream as timed metadata.
- **Presence.** A live session needs no playback position. Report presence every 60 seconds at most: 1,667 a second, 9 playback tasks.
- **Cost.** About $6,362 for the hour at up to 720p, $12,722 at up to 1080p, or $638 if it is an audio-only session.

## Limits to check before the hour

| Limit | Default | Reading A | Reading B | Reading C | What to do |
|---|---:|---:|---:|---:|---|
| CloudFront data rate per distribution | 150 Gbps | 39 | 225 | not used | B: waves, a 720p ceiling, and a request to AWS |
| CloudFront requests a second per distribution | 250,000 | 8,667 | 25,000 | 10,000 | Nothing |
| Amazon IVS concurrent views per region | 15,000 | not used | not used | 100,000 | C: request an increase early |
| S3 reads a second per prefix | 5,500 | under 450 | under 1,250 | not used | Nothing |
| Load balancer capacity | Grows on its own, gradually | sharp rise | sharp rise | sharp rise at the start | Reserve capacity ahead with a load balancer capacity unit reservation |
| Fargate tasks and vCPUs | Per account | 27 tasks | 41 tasks | about 20 tasks | Check in Service Quotas |
| Database connections | Depends on the instance | 95 | 140 | few | RDS Proxy, and a task maximum set from the budget |
| Cognito sign-in and token calls | A per-second quota per account and region | low | low | low | Keep members signed in, spread token refreshes with a random delay, and raise the quota ahead if many must sign in at once |

Two notes on CloudFront:

- The two CloudFront limits in this table do not apply to distributions on a flat-rate plan, and the plan documentation does not say what applies instead. AWS itself points to pay-as-you-go for anyone who expects large, predictable spikes.
- Whichever pricing you use, tell your AWS account team about an event of reading B or C size.

## Runbook

**Two weeks before**

- Run a load test against a copy of production: the authorize, heartbeat and catalog calls at twice the expected rates. Do not aim it at media delivery. AWS does not permit load tests against a CloudFront origin that has Origin Shield enabled, which the media distribution does. For any other test through CloudFront, AWS asks that requests come from several regions and be spread across the addresses that DNS returns. If the test traffic comes from EC2, read the EC2 testing policy first.
- Request any limit increases.
- Confirm the database connection budget with the event task counts.

**The day before**

- Schedule the API and playback services to reach event size 15 minutes before the start.
- Reserve load balancer capacity for the window.
- Play the new session once from start to finish, so every file exists in at least one cache and you know it plays.

**Fifteen minutes before**

- Confirm that tasks are at event size and healthy.
- Set the heartbeat interval to 60 seconds.
- Send the first notification wave.

**During**

Watch five numbers: playback failures reported by players, CloudFront's error rate and cache hit ratio, the API's 95th-percentile response time, Redis CPU, and database connections.

**After**

- Scale down on a schedule an hour later, not at once.
- Release the load balancer reservation.
- Write down the real peaks next to the model's, and correct the assumptions in `traffic_model.py`.

## If it starts to go wrong

Shed load in this order. Each step is a setting, not a deploy.

1. Stretch the heartbeat interval to 60 seconds, then 120.
2. Serve the catalog from the edge copy even when it is stale.
3. Switch off extras: viewer counts, recommendations, feed refresh.
4. Lower the top rendition to 720p, then 540p.
5. Hold the remaining notification waves.

One property makes all of this survivable. A member who is already watching holds valid cookies, and their segments come from CloudFront and S3. If the API slows down or stops, people who are watching keep watching. Only new plays are affected.

## What the hour costs

| | A. Normal mix | A2. All audio | B. Release-day rush |
|---|---:|---:|---:|
| Data, if your month is under 10 TB ($0.085 a GB) | $741 | $61 | $2,869 |
| Data, if your month is 50 to 150 TB ($0.060 a GB) | $523 | $43 | $2,025 |
| Data, if your month is 150 to 500 TB ($0.040 a GB) | $349 | $29 | $1,350 |
| Requests | $16 | $10 | $30 |
| Per stream, at $0.060 a GB | half a cent | 0.04 cents | 2 cents |

On a CloudFront flat-rate plan the hour adds no charge. The plan documentation says a first spike of up to three times the monthly allowance does not affect service that month. At 100,000 members on Premium level 2 (75 TB), a normal month of 62.8 TB plus reading A comes to 71.5 TB, inside the allowance. With reading B it comes to 96.5 TB, about 1.3 times the allowance.

The extra tasks cost very little. At Fargate's on-demand price, a task with 2 vCPUs and 4 GB of memory is about 10 cents an hour, so 27 tasks for two hours is about $5 and 41 tasks is about $8. The 2 vCPUs come from the 9 December design. The 4 GB is my assumption.

## What this file has not proved

- No load test was run. The 25 requests a second per API task comes from the 9 December design, and the 200 a second per playback task is my planning figure. Both need measuring.
- The cache hit ratios are assumptions. Measure yours from CloudFront's logs.
- The burst factors, two times for a normal hour and three times for a rush, are estimates. Your own notification data will replace them.
- Nothing here was tested against CloudFront, S3 or Amazon IVS. Their figures are AWS's published defaults and prices.
- Image traffic in the hour is carried over from the monthly model, about 33 images per play at 37.5 KB each. It is an assumption.
- AWS grants limit increases case by case. I do not know how long yours will take, which is the reason to ask early.

## Sources

Checked on 10 December 2026. Prices: see `00-README.md`.

- [CloudFront endpoints and quotas](https://docs.aws.amazon.com/general/latest/gr/cf_region.html) (150 Gbps and 250,000 requests a second per distribution)
- [CloudFront pricing: plans compared with pay-as-you-go](https://aws.amazon.com/cloudfront/pricing/)
- [CloudFront flat-rate pricing plans, developer guide](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/flat-rate-pricing-plan.html) (spikes and allowances)
- [CloudFront: Origin Shield](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/origin-shield.html)
- [CloudFront: load testing](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/load-testing.html) (what AWS recommends and what it does not allow)
- [Amazon EC2 testing policy](https://aws.amazon.com/ec2/testing/) (network stress tests)
- [AWS Fargate pricing](https://aws.amazon.com/fargate/pricing/)
- [AWS re:Post: CloudFront for high-traffic live streaming events](https://repost.aws/knowledge-center/cloudfront-livestream-traffic)
- [Amazon S3 performance guidelines](https://docs.aws.amazon.com/AmazonS3/latest/userguide/optimizing-performance.html)
- [Amazon IVS low-latency quotas](https://docs.aws.amazon.com/ivs/latest/LowLatencyUserGuide/service-quotas.html) and [pricing](https://aws.amazon.com/ivs/pricing/)
- [Application Load Balancer: capacity reservations](https://docs.aws.amazon.com/elasticloadbalancing/latest/application/capacity-unit-reservation.html)
- [Using load balancer capacity unit reservation for sharp increases in traffic](https://aws.amazon.com/blogs/networking-and-content-delivery/using-load-balancer-capacity-unit-reservation-to-prepare-for-sharp-increases-in-traffic/)
- [Quotas in Amazon Cognito](https://docs.aws.amazon.com/cognito/latest/developerguide/limits.html)
