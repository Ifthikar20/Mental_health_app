# 02. At 1,000 monthly members

The launch size. Traffic is not a problem yet. The aim is to spend almost nothing, keep the work small, and avoid choices that would force a rebuild later.

## The load

| | Value |
|---|---:|
| Active members per day | 200 |
| Streams per day | 240 (168 video, 72 audio) |
| Streams started in the busiest hour | 48 |
| Watching or listening at once, busiest minutes | about 15 |
| Delivery rate at that moment | 0.02 Gbps |
| Data delivered per month | 0.63 TB |
| Minutes delivered per month | about 67,000 |
| Requests to the delivery network per month | 1.1 million |
| API requests per second at peak | 0.5 |
| Progress reports per second at peak | 0.5 |

Fifteen people watching at once need about 19 Mbps between them. Nothing here needs tuning.

## Video and audio: use a managed service, or build the pipeline?

| Option | Monthly cost at this size | What you build |
|---|---:|---|
| Mux | about $7 | An upload form and a player embed |
| Cloudflare Stream | about $88 | The same |
| The AWS pipeline in file `01` | about $40 | Upload flow, encoding workflow, playlists, signed cookies, player, statistics |

The AWS figure is $0 for CloudFront (0.63 TB and 1.1 million requests both sit inside its permanent free allowance of 1 TB and 10 million requests a month), $6 for S3, and $34 for encoding 10 hours of new video and 5 of audio. Images add nothing at this size: about 9 GB and 240,000 requests a month, inside the same free allowance.

**Recommendation.** Stay with the 9 December advice and launch on a managed service. The money is small either way. The time is not: the pipeline in file `01` is two to three weeks of work that does nothing for your first thousand members. Two rules keep the door open:

1. Keep every original upload in your own `masters` bucket, even while a managed service does the encoding. Moving later then means encoding again, not chasing creators for files.
2. Put playback behind your own API call (`/api/playback/authorize`) from the start, even if all it does today is return the managed service's playback address. The apps then never need to know which provider is behind it.

The two-to-three-week estimate is my judgment for one experienced developer, not a measured figure.

If you build the AWS pipeline now anyway, for instance because audio-only streaming and downloads matter at launch, everything in file `01` applies unchanged. It has no fixed monthly cost, so running it small is not wasteful.

## What to run

```
Members
   |
   v
CloudFront (app)  ----->  S3: static (the web app)
   |
   v
Load balancer
   |
   v
API service: 2 small tasks  -- jobs -->  SQS queue  -->  Worker service: 1 task
   |                                                          |
   +-----------------------------+----------------------------+
                                 |
                   +-------------+-------------+
                   v                           v
        PostgreSQL (small, Multi-AZ)     Redis (one small node)

Video and audio: the managed service, or CloudFront (media) + S3 as in file 01
Live sessions:   Amazon IVS
```

| Part | At this size | Why |
|---|---|---|
| API | 2 tasks, the minimum | One task could carry the load. The second is there so a failed task or a deploy does not take the site down |
| Workers | 1 task | Email, moderation checks, and the encoding workflow if you run your own |
| Database | One small PostgreSQL instance, Multi-AZ, with point-in-time recovery | Matches the launch stage in the 9 December design |
| Cache | One small Redis node | Sessions, rate limits, playback positions |
| Realtime service | Not built | The app checks for new posts every 30 to 60 seconds |
| RDS Proxy, read replicas, search service | Not yet | Two API tasks hold about 10 database connections |
| Regions | One | With automated backups |

## S3 at this size

If you run the pipeline: about 215 GB of renditions for a library of 50 hours of video and 20 of audio, and about 280 GB of originals. That is $5 and $1 a month. Create all the buckets in file `01` on day one with their lifecycle rules, because adding rules later means auditing what is already there.

If you use a managed service: you still need `masters`, `materials`, `static` and `logs`, and you still need `media` behind CloudFront for the images and banner loops in file `01`, which a video service does not serve for you.

## Audio at this size

Seventy-two audio streams a day is about 16 GB of delivery a month. Two points matter more than the traffic:

- Managed services bill by the minute, so check how each one prices an audio-only session. Mux lists separate, lower audio-only rates. On your own pipeline audio is close to free. If audio is a large share of what members use, that is a reason to move sooner.
- Decide now that every video session will also be offered as audio. On your own pipeline it needs nothing extra, because audio-only playback uses the audio rendition that every session already has. On a managed service, check how it exposes an audio-only rendition before you promise the feature.

## Live sessions

Four sessions a month of 30 minutes with 40 viewers costs about $10 on Amazon IVS. The default limit of 15,000 concurrent views is far away.

## What breaks first

Not capacity. In order of likelihood:

1. **A release goes wrong.** Use rolling deploys with automatic rollback, as in the earlier design.
2. **An access bug.** A member sees something that belongs to another member. The cross-member tests in the earlier design matter more than anything in this file.
3. **Review becomes the queue.** Every session waits for a person. Decide who reviews and how fast.
4. **A surprise bill, not a surprise load.** One link shared widely can push delivery past the free allowance. That costs money, not uptime. Set a budget alert at $50.

## Move to the next file when

- Data delivered passes 1 TB a month, or the managed video bill passes about $300 a month.
- The database's CPU stays above half for an hour at a time.
- The 95th-percentile API response time drifts past 300 ms.

## Leave for later

Origin Shield, read replicas, a search service, a second region, a separate playback service, DRM, and a second audio bitrate. Each solves a problem this size does not have.

## Sources

Checked on 10 December 2026. Prices: see `00-README.md`.

- [CloudFront pay-as-you-go pricing](https://aws.amazon.com/cloudfront/pricing/pay-as-you-go) (the permanent free allowance)
- [Cloudflare Stream pricing](https://developers.cloudflare.com/stream/pricing)
- [Mux pricing](https://mux.com/pricing)
- [Amazon IVS pricing](https://aws.amazon.com/ivs/pricing/)
