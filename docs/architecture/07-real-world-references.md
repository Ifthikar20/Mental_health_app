# 07. How real streaming services are built

Seven published accounts, chosen because each one tests a decision in this design. For each: what they did, and what it means here.

Everything below comes from the linked pages, read on 10 December 2026. Some accounts are first-hand, written by the company. Others are second-hand: a conference talk written up by someone who attended. Each section says which.

## What they have in common

1. **Two separate jobs.** One system decides who may watch and where from. Another does nothing but send bytes. Netflix splits it this way at the largest scale there is, and this design splits it the same way: the API decides, CloudFront sends.
2. **Encode once, ahead of time.** Nobody encodes when a viewer presses play. Every service prepares a set of qualities in advance and lets the player choose.
3. **Rent delivery until building is cheaper.** Netflix built its own delivery network. A learning platform the size of Mindvalley rents one.
4. **Big moments are planned, not scaled into.** The teams that carry record audiences add capacity before the event and rehearse it.
5. **Fail on purpose, in a chosen order.** When load is too high, they switch off the least important features first and keep the video.
6. **Keep the system as simple as the team.** A team inside Amazon's own video service went from many small pieces back to one.

## 1. Netflix Open Connect: its own delivery network

*First-hand: Netflix's Open Connect site, its newsroom, and an article its engineers wrote for APNIC.*

Netflix delivers all of its video through a network it built itself. It places its own servers inside internet providers' networks and at the exchange points where networks meet, and gives them to qualifying providers at no charge. The servers hold copies of the catalog and send video over ordinary HTTP. Netflix's newsroom put its peak traffic at tens of terabits a second in 2016.

The useful part is how playback starts. When a member presses play, services running in the cloud check the account, work out which of those servers are best placed for that member, and hand the device a list of addresses. The device then fetches video from those servers directly. The cloud side never touches the video, and the servers never make a decision.

**What it means here.** This design has the same two halves. `/api/playback/authorize` is the deciding half, and CloudFront is the sending half (file `01`, section 6). The difference is ownership. Netflix built a network because its traffic is a visible share of what an internet provider carries. Wikipedia's summary of the programme says a provider needs at least 5 Gbps of peak Netflix traffic before Netflix will place servers inside it. The largest hour in file `06` peaks at 225 Gbps across the whole world. Renting is the right answer at every size in these notes.

## 2. Netflix per-title encoding: one ladder does not fit every video

*First-hand post from 2015, read here through two write-ups of it and Mux's account of building the same thing.*

Netflix used to encode every title with the same list of resolutions and bitrates. In 2015 it described a better way: analyse each title, and give it a ladder that fits. A cartoon or a slow scene reaches the same quality at a lower bitrate than an action film needs, so a fixed ladder wastes data on easy content and starves hard content. Mux later built an automatic version for its customers and, by its own note on that post, paused it in 2021.

**What it means here.** The ladder in file `01` is the fixed kind. The sessions on this platform, a calm speaker or a slow scene, are the easy content that gains most from a fitted ladder. It is not a launch task. Quality-defined bitrate, which the pipeline already uses, captures part of the gain, because it stops spending bits once a frame looks good. When delivery becomes the main cost (file `04`), test whether the 720p and 1080p ceilings can come down for most sessions before buying anything more elaborate.

## 3. Hotstar and JioHotstar: live cricket for tens of millions at once

*Second-hand: a report of Hotstar's AWS re:Invent 2019 talk, two summaries of the same talk, a 2026 article on JioHotstar in The New Stack, and a write-up of JioCinema's design.*

In July 2019 Hotstar streamed a cricket semi-final to 25.3 million people at the same moment, a record at the time. The talk about it makes four points that matter to any platform with spikes:

- **Autoscaling was too slow.** The audience grew faster than new servers could start, so capacity was added before the match from an estimate, not during it from a metric.
- **They rehearsed.** The team built its own load generator and ran practice days against production-sized traffic before every large match.
- **They had a "panic mode".** Under overload the servers told the apps so, the apps waited longer between retries, and features such as recommendations were switched off so that playback survived.
- **They limited requests** so that unwanted traffic could not use up capacity.

The write-up of JioCinema's design adds a fifth: video, API responses and images each go through their own delivery stack, so a problem with one cannot take down another.

**What it means here.** File `06` is the same plan at about one two-hundred-and-fiftieth of the audience. Capacity goes up 15 minutes before the hour. There is a load test two weeks ahead. The "If it starts to go wrong" list is this design's panic mode, and the heartbeat reply that tells a player how long to wait is the same idea as their retry signal. Media and the app already have separate CloudFront distributions.

Two things worth taking from them that this design does not yet have:

1. **A general "slow down" signal.** Today only the heartbeat reply carries a wait time. Any API reply could carry one, with the apps backing off further each time they see it.
2. **A third distribution for images** once the audience is large. Images share the media distribution with video today. Splitting them means a mistake in image caching cannot touch playback.

## 4. AWS's own worked example: Video on Demand on AWS

*First-hand: AWS's solution pages and the code on GitHub.*

AWS publishes a complete, deployable pipeline for on-demand video. A source bucket receives the upload. AWS Step Functions runs three workflows in turn: ingest, processing and publishing. MediaConvert encodes to HLS and DASH. A second bucket holds the output and CloudFront delivers it. DynamoDB keeps a record of each file's progress, queues and notifications report the result, and the source file moves to Glacier under a lifecycle rule. A smaller "Foundation" version does the same with one function that submits the job. The code's notes recommend quality-defined bitrate for on-demand content.

**What it means here.** The pipeline in file `01` is the same shape: upload bucket, encode, output bucket, CloudFront, originals to cold storage. The differences are choices, not corrections. The worker that the application already runs takes the place of Step Functions, PostgreSQL takes the place of DynamoDB, and this design adds review by a person before anything is published. The repository is worth reading before writing the worker, because it contains working job settings and event handling for exactly these services.

## 5. Prime Video's monitoring service: from many pieces back to one

*First-hand post from 2023, read here through InfoQ's summary, with Adrian Cockcroft's commentary for balance.*

A team at Prime Video built a tool that inspects live streams for faults. The first version was made of many small serverless functions coordinated by Step Functions, passing video frames to each other through S3. It ran into scaling limits at a small fraction of the planned load, and the coordination and storage calls made it expensive. The team moved all the steps into one process running on containers. Their post reports a cost reduction of about 90% and no more scaling limit.

It was one service inside Prime Video, not the whole of Prime Video. Commentary at the time pointed out that the rest of the product is still made of many services, and that the lesson is about fitting the design to the job.

**What it means here.** It supports two decisions: one codebase split into modules (`docs/system-design.md`, section 6), and running the encoding workflow in the existing worker until it grows enough steps to need an orchestrator (file `01`, section 3).

## 6. Mindvalley: the product in the reference you shared

*Second-hand, and thin. Two vendor case studies. Mindvalley does not publish an engineering blog that I could find.*

Fastly, a delivery network, lists Mindvalley as a customer and says it uses Fastly's edge platform to deliver video and images and to protect its infrastructure. Storyblok, a content management vendor, has a case study about Mindvalley's pre-login pages. How Mindvalley encodes video, and what its apps are built with, is not something I found a reliable public account of.

**What it means here.** A learning platform with more than a million enrolments on a single program still rents its delivery network. And its marketing pages are managed separately from the product, which is the same split as the `static` bucket and the application in this design.

## 7. A primer worth reading first: howvideo.works

*First-hand: Mux's announcement of the site.*

Mux started howvideo.works in 2019 to explain how online video works: the concepts, the steps from capture to playback, and the decisions a team faces when it adds video to an application. It is the best single place to learn the vocabulary used in file `01` before building the player.

## What this changes in the design

Nothing structural. The published accounts line up with the choices already made. Three additions come out of the reading:

| Addition | From | When |
|---|---|---|
| A "slow down" signal on any API reply, which the apps obey by waiting longer | Hotstar's panic mode | With the first release of the apps. It is cheap to add early and awkward to add later |
| A separate CloudFront distribution for images | JioCinema's separate stacks | Around 100,000 members |
| A ladder fitted to the content, starting with lower ceilings for calm sessions | Netflix per-title encoding | When delivery is the largest line on the bill |

## Sources

Read on 10 December 2026.

**Netflix**

- [Open Connect overview (PDF)](https://openconnect.netflix.com/Open-Connect-Overview.pdf) and [Open Connect appliances](https://openconnect.netflix.com/en/appliances/)
- [Netflix content distribution through Open Connect, APNIC blog](https://blog.apnic.net/2018/06/20/netflix-content-distribution-through-open-connect/) (how playback starts)
- [How Netflix works with ISPs around the globe](https://about.netflix.com/en/news/how-netflix-works-with-isps-around-the-globe-to-deliver-a-great-viewing-experience) (peak traffic)
- [Open Connect, Wikipedia](https://en.wikipedia.org/wiki/Open_Connect) (the 5 Gbps requirement)
- [How Netflix pioneered per-title video encoding optimization](https://streaminglearningcenter.com/articles/how-netflix-pioneered-per-title-video-encoding-optimization.html) and [Mux: instant per-title encoding](https://www.mux.com/blog/instant-per-title-encoding)

**Hotstar, JioHotstar and JioCinema**

- [How Hotstar dealt with 25 million concurrent viewers, a report of the re:Invent 2019 session](https://dev.classmethod.jp/articles/reinvent-2019-cmy302/)
- [How Disney+ Hotstar scaled to 25 million concurrent users](https://newsletter.systemdesign.one/p/hotstar-scaling) (rate limits, panic mode)
- [How Disney+ Hotstar achieved its live streaming feat](https://analyticsindiamag.com/how-disney-hotstar-achieved-its-impressive-live-streaming-feat/) (pre-warming, load generators in several regions)
- [Engineering lessons from live-streaming sports to 32 million people, The New Stack](https://thenewstack.io/live-streaming-engineering-lessons/)
- [Inside JioCinema's IPL live streaming infrastructure](https://arpitbhayani.me/videos/jiocinema-ipl-streaming-architecture-20m-concurrency/) (separate delivery stacks)

**AWS**

- [Guidance for Video on Demand on AWS](https://docs.aws.amazon.com/solutions/video-on-demand-on-aws/), [the solution page](https://aws.amazon.com/solutions/implementations/video-on-demand-on-aws/) and [the source code](https://github.com/awslabs/video-on-demand-on-aws)
- [Video on Demand on AWS Foundation](https://docs.aws.amazon.com/solutions/latest/video-on-demand-on-aws-foundation/solution-overview.html)

**Prime Video**

- [Scaling up the Prime Video audio/video monitoring service and reducing costs by 90%](https://www.primevideotech.com/video-streaming/scaling-up-the-prime-video-audio-video-monitoring-service-and-reducing-costs-by-90)
- [InfoQ: Prime Video switched from serverless to EC2 and ECS to save costs](https://infoq.com/news/2023/05/prime-ec2-ecs-saves-costs)
- [Adrian Cockcroft on the Prime Video monolith debate, The Stack](https://thestack.technology/prime-video-monolith-architecture-debate-bad-takes-adrian-cockcroft)

**Mindvalley**

- [Fastly customer story: Mindvalley](https://www.fastly.com/it/customers/mindvalley)
- [Storyblok case study: Mindvalley](https://new-www.storyblok.com/cs/mindvalley)

**Learning**

- [Mux: introducing HowVideo.works](https://www.mux.com/blog/introducing-how-video-works)
