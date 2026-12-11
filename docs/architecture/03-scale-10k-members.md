# 03. At 10,000 monthly members

The size where the video decision becomes real. Costs of the managed services and of your own pipeline cross here, and traffic is still gentle enough to build and make mistakes safely.

## The load

| | Value |
|---|---:|
| Active members per day | 2,000 |
| Streams per day | 2,400 (1,680 video, 720 audio) |
| Streams started in the busiest hour | 480 |
| Watching or listening at once, busiest minutes | about 149 |
| Delivery rate at that moment | 0.19 Gbps |
| Data delivered per month | 6.3 TB |
| Minutes delivered per month | about 670,000 |
| Requests to the delivery network per month | 11.4 million |
| API requests per second at peak | 4.6 |
| Playback authorizations per second at peak | 0.27 |
| Progress reports per second at peak | 5 |

## Video and audio: the decision

| Option | Monthly cost | Made up of |
|---|---:|---|
| Cloudflare Stream | $754 | 670,000 minutes delivered, 16,800 minutes stored |
| Mux | $312 | Video minutes at the 720p rate after the free 100,000, plus storage. Audio-only minutes are extra, at a lower rate |
| AWS pipeline, CloudFront pay-as-you-go | $577 | CloudFront $450, S3 $24, encoding $103 |
| AWS pipeline, CloudFront Business plan | $307 | Plan $200, S3 $4, encoding $103 |

Images are outside all four rows, because you serve them yourself whichever video option you pick. On CloudFront they add about $10 a month at pay-as-you-go prices (90 GB and 2.4 million requests) and nothing on the Business plan.

**Recommendation: build the pipeline in file `01` at this size.** The reasons, in order of weight:

1. **Privacy.** With a managed service, a record of which member watched which session sits with a third party. On a mental health platform that record is sensitive. Running delivery yourself keeps it in your own account.
2. **Audio.** Audio is 32% of the minutes members consume here and 2.5% of the bytes. On your own delivery network the 720 audio streams a day cost about $13 a month. Billed at $1 per 1,000 minutes, the same listening costs $216.
3. **Timing.** At 149 concurrent viewers a mistake affects few people. At 100,000 members the same mistake is an incident.
4. **Cost.** Roughly level now, and it moves in your favour from here if you get plan pricing.

If you would still rather not build it, staying on Mux is a reasonable choice at this size. Revisit when the bill passes about $1,500 a month.

### Moving from a managed service without a bad day

1. Build the pipeline beside the managed service. Nothing changes for members.
2. Encode the library again from your `masters` bucket. For 200 hours of video and 80 of audio that is about $680 once, on the Basic tier.
3. Have `/api/playback/authorize` return the new playlist for 5% of members. Compare time to first frame and the share of streams that stall.
4. Raise the share in steps to 100%. Keep the managed account for a month, then close it.

This only works if you followed the two rules in file `02`: originals in your own bucket, and playback behind your own API call.

## CloudFront: pay-as-you-go or a plan

| | Pay-as-you-go | Business plan |
|---|---|---|
| Price at this size | $450 a month | $200 a month |
| Covers | Whatever you use | 50 TB and 125 million requests a month |
| Includes | CloudFront only | CloudFront, a web application firewall, DNS, and a credit against 1 TB of S3 storage |
| A traffic spike | Billed per gigabyte | No extra charge. The first spike up to three times the allowance is absorbed. Sustained use above the allowance is reviewed over two to three months, and delivery may then be served from fewer or more distant locations until you upgrade |
| Limits | 150 Gbps and 250,000 requests a second per distribution by default | Those two limits do not apply to distributions on a plan |

The Pro plan at $15 also includes 50 TB, but only 10 million requests, and this size makes 11.4 million for sessions alone, 13.8 million with images. So Business is the plan that fits.

Three cautions before choosing a plan:

- AWS describes these plans as built for websites and applications, and the documentation does not mention video. Ask AWS to confirm that a video distribution is acceptable on a plan.
- A plan requires a web application firewall attached to the distribution, and does not support real-time logs. Neither is a problem for this design.
- Accounts still on the AWS Free Tier cannot subscribe to a plan.

A sensible order: run pay-as-you-go for the first month to measure real usage, then move the media distribution to a plan if AWS confirms it.

## What to run

| Part | At this size | Change from 1,000 members |
|---|---|---|
| API | 2 tasks, autoscaling up to 4 | Autoscaling added |
| Workers | 1 to 2 tasks, with a separate queue for media jobs | The media queue is new, so a bulk upload cannot delay moderation |
| Database | One small PostgreSQL instance, Multi-AZ | Same |
| RDS Proxy | Added | As planned in the earlier design's second phase |
| Cache | One small Redis node | Same |
| Media | CloudFront media distribution, the buckets, MediaConvert, signed cookies | New, if you were on a managed service |
| Logs | CloudFront logs to S3, queried with Athena | New. This is where "gigabytes by session" comes from |
| Realtime service | Still not built | |
| Regions | One | |

Origin Shield can wait. At 42 requests a second at the busiest moment, S3 is not under any load.

## S3 at this size

About 858 GB of renditions and 1,120 GB of originals: $20 and $4 a month. Check two things now that there is real content:

- The lifecycle rule on `uploads` is deleting old files. Rejected and abandoned uploads otherwise pile up unnoticed.
- Originals are moving to Glacier Instant Retrieval after 30 days.

## Encoding at this size

Thirty hours of new video and fifteen of audio a month costs $103 on the Basic tier, or $164 on Professional. MediaConvert's on-demand queue runs jobs side by side, so a creator uploading a whole program does not wait in a long line.

Expect a share of uploads to fail for ordinary reasons: a phone clip with a variable frame rate, HDR footage from a recent phone, a file with no audio track. Catch these in the inspection step and tell the creator what to fix, in plain words, before a job is submitted.

## Audio at this size

Listening is 7,200 minutes a day, about 156 GB a month. Make the audio-only switch visible in the player. Each member who listens instead of watching uses about 5% of the data.

## Live sessions

Eight sessions a month of 30 minutes with 200 viewers costs about $66 on Amazon IVS.

## What breaks first

1. **Releases and access bugs,** as at launch.
2. **The first surprise bill.** One popular session can double delivery for a week. Set budget alerts on CloudFront, and decide what you would do: nothing, or cap the top rendition at 720p for a while.
3. **Odd uploads.** See encoding, above.
4. **The review queue.** Thirty hours of new video a month is thirty hours of someone watching it.
5. **A first notification rush.** If a push brings 10% of active members back within two minutes at 10 requests each, that is about 17 requests a second. Two tasks carry it. The habit of sending in waves is still worth starting now.

## Move to the next file when

- Data delivered passes about 30 TB a month.
- More than about 500 people are watching at once at the busiest moment.
- Database connections or CPU become a weekly topic.

## Sources

Checked on 10 December 2026. Prices: see `00-README.md`.

- [CloudFront pricing and plans](https://aws.amazon.com/cloudfront/pricing/)
- [CloudFront flat-rate pricing plans, developer guide](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/flat-rate-pricing-plan.html) (allowances, behaviour above them, unsupported features, eligibility)
- [CloudFront endpoints and quotas](https://docs.aws.amazon.com/general/latest/gr/cf_region.html)
- [AWS Elemental MediaConvert pricing](https://aws.amazon.com/mediaconvert/pricing)
- [Cloudflare Stream pricing](https://developers.cloudflare.com/stream/pricing)
- [Mux pricing](https://mux.com/pricing)
- [Amazon IVS pricing](https://aws.amazon.com/ivs/pricing/)
