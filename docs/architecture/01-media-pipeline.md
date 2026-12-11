# 01. The media pipeline

How a video, an audio session or an image gets from a creator's upload to a member's screen. This part of the design is the same at every size. The size files (`02` to `05`) only change how much of it you run.

The prices, limits and service behaviours this design depends on were checked against the pages listed under Sources. Where I could not check something, the text says so, and the list near the end collects those points.

## 1. The path in one picture

```
CREATOR'S BROWSER
   |  1. POST /api/uploads            2. sends the file in parts, straight to S3
   v                                              |
+-----------+                                     v
| API       |                           +-------------------+
| (Django)  |                           | S3: uploads       |  raw files, untrusted
+-----------+                           +-------------------+
   ^     ^                                        |  3. "object created" event
   |     |                                        v
   |     |    5. status updates         +-------------------+   originals   +-------------------+
   |     +----------------------------- | Worker (Celery)   | ------------> | S3: masters       |
   |                                    | probe, scan,      |               +-------------------+
   |                                    | submit, publish   |   images, reader pages
   |                                    +-------------------+ ------------------------+
   |                                              |  4. encoding job                  |
   |                                              v                                   v
   |                                    +-------------------+   renditions  +-------------------+
   |                                    | MediaConvert      | ------------> | S3: media         |
   |                                    +-------------------+               +-------------------+
   |                                                                                  ^
   |                                                                                  |  only CloudFront may read
   |                                                                        +-------------------+
   |                                                                        | CloudFront        |
   |                                                                        | + Origin Shield   |
   |                                                                        +-------------------+
   |  6. POST /api/playback/authorize  (returns signed cookies)                       ^
   |                                                                                  |  7. playlists, segments, images
MEMBER'S PLAYER ----------------------------------------------------------------------+
   |  8. POST /api/playback/heartbeat, every 30 seconds
```

Three things to notice:

- The file a creator uploads never passes through the API, and neither does anything a member watches. The API hands out permission and keeps records.
- Members never receive a creator's original file. They receive renditions that MediaConvert produced from it, or images and reader pages that the worker produced from it.
- Nothing is offered as a download. That was decided on 10 December 2026, and file `08` covers what it takes.
- Steps 6 and 8 are the only requests a playing stream makes to your servers.

## 2. The S3 buckets

Use one bucket per trust level and lifetime. Each bucket then has one kind of reader, its policy stays short, and a mistake in one cannot expose another.

| Bucket | Holds | Written by | Read by | Storage and lifecycle |
|---|---|---|---|---|
| `uploads` | Raw files exactly as creators send them. Treat as untrusted | Creators' browsers, through presigned URLs | The worker | Standard. Unfinished multipart uploads are aborted after 2 days. Files are deleted 14 days after upload |
| `masters` | The approved original of every session and image | The worker | The worker, when something is encoded again | Versioning on. Moved to Glacier Instant Retrieval after 30 days |
| `media` | Encoded renditions, playlists, images, caption files, banner loops | MediaConvert and the worker | CloudFront only | Standard. A path is never overwritten once written |
| `materials` | Worksheets, guides and books, as the pages and chapters the reader shows (file `08`). Never the original document | The worker, after a scan | CloudFront only | Standard |
| `static` | The built web app | The deploy pipeline | CloudFront only | Standard. Old builds expire after 90 days |
| `live-recordings` | Recordings that Amazon IVS writes during live sessions | Amazon IVS | The worker | Standard. Deleted 30 days after the replay is published |
| `logs` | CloudFront and S3 access logs | AWS log delivery | Whoever analyses them, through Athena | Standard. Expire after 90 days unless policy needs longer |

Settings for every bucket:

- Block Public Access on, all four switches. Nothing in this design needs a public bucket.
- Access control lists off (the "bucket owner enforced" setting), so permissions live only in policies.
- Default encryption on. S3's own keys are enough for `media`, since members receive that content anyway. Use a KMS key for `masters` and `materials` if you want each read tied to a key and logged.
- A policy line that refuses any request not made over TLS.
- For `media`, `materials` and `static`: a policy that allows reads only from your CloudFront distribution (origin access control). A direct S3 link then returns "access denied".

Glacier Instant Retrieval suits the originals because they are large, kept for years and read only when you encode again. It costs $0.004 a GB-month against $0.023 for Standard, bills a minimum of 90 days, treats small objects as 128 KB, and charges $0.03 a GB to read. Encoding one hour-long original again therefore costs about 16 cents in retrieval. Those terms are why it is the wrong class for segments and images.

### How the media bucket is laid out

```
v/{asset_id}/{rev}/main.m3u8               a video session: the playlist the player opens
v/{asset_id}/{rev}/main.mpd                the same segments described for DASH players
v/{asset_id}/{rev}/main_1080p.m3u8         one playlist per rendition
v/{asset_id}/{rev}/main_1080p....cmfv      that rendition's video segments
v/{asset_id}/{rev}/main_720p...            and the same for 720p, 540p, 360p and 234p
v/{asset_id}/{rev}/main_audio.m3u8         the audio rendition's playlist. "Audio only" plays this
v/{asset_id}/{rev}/main_audio....cmfa      the audio segments
v/{asset_id}/{rev}/captions/en.vtt         captions, when the session has them

a/{asset_id}/{rev}/main.m3u8               an audio-only session, packaged the same way
a/{asset_id}/{rev}/main_audio...

b/{program_id}/{rev}/loop.mp4              the banner loop behind the glass
i/{image_id}/{rev}/{width}.webp            images: thumbnails, posters, avatars (section 10)
```

- **This listing is illustrative.** MediaConvert names its own output files: the base name from the job's destination (`main` here) plus each output's name modifier (`_1080p`, `_audio`). AWS documents `.cmfv` as the extension for video segments in this output group. Read the real names from the "job complete" event, which lists them, and never build them by hand.
- `asset_id` is a random identifier. It is not guessable, and because it sits at the front of the key, requests spread across S3's internal partitions without any planning.
- `rev` is a number that goes up each time something is encoded again. A new encode writes to a new path, and the database then points at it. Nothing is ever overwritten.
- Because paths never change, every file can be cached for a year. Set that in CloudFront (a cache policy with a one-year lifetime and a response header of `Cache-Control: public, max-age=31536000, immutable`), so it does not depend on metadata that the encoder may not write.

S3 serves at least 3,500 writes and 5,500 reads a second for each key prefix and grows beyond that on its own. Behind CloudFront it only ever sees the requests that miss the cache, so this limit is far away at every size in these notes.

## 3. Uploading

1. The creator's browser calls `POST /api/uploads` with the file's name, size and type. The API checks that the caller is an approved creator, that the type is on the allow-list and that the size is under the limit (for example 10 GB for video, 500 MB for audio, 25 MB for a PDF or an image). It creates a `media_asset` row with status `uploading`, starts a multipart upload, and returns presigned addresses for the parts.
2. The browser sends the parts straight to S3, a few at a time, retrying any that fail. It then calls `POST /api/uploads/{id}/complete`, and the API tells S3 to assemble the file.
3. S3 emits an "object created" event. Turn on EventBridge notifications for the bucket and route the event to an SQS queue that a Celery worker reads.
4. The worker inspects the file with `ffprobe` and rejects anything that is not the media it claims to be. Documents, such as PDFs and books, are also scanned for malware before the worker opens them. GuardDuty Malware Protection for S3 does this for newly uploaded objects in a bucket you select. With tagging turned on, it writes the verdict as an object tag named `GuardDutyMalwareScanStatus` (for example `NO_THREATS_FOUND`). It also sends the verdict to EventBridge, so the worker can wait for the verdict before copying a file anywhere.
5. For video and audio, the worker submits a MediaConvert job (section 4). MediaConvert reports the result as a "MediaConvert Job State Change" event with status `COMPLETE` or `ERROR`, which reaches the worker through the same EventBridge and SQS route. On `COMPLETE` the worker records the renditions from the file paths in the event, makes the thumbnail (section 10), copies the original to `masters`, deletes it from `uploads`, and sets the status to `in review`.
6. A person reviews the session. Only then does the status become `published`.

Why this shape: presigned addresses expire within the hour and are tied to that one upload, the uploads bucket is never connected to CloudFront, and encoding rewrites every media file, so no video, audio or image a creator sends reaches a member unchanged. Documents are scanned and then converted into pages for the reader (file `08`), so they do not reach a member as files either.

Celery on SQS is already in the 9 December design, so this needs no new moving parts. AWS Step Functions becomes worth adding when the workflow grows more steps, such as translated captions.

## 4. Encoding

Each video becomes a ladder of renditions. The player picks one and changes as the connection changes.

| Rendition | Size | Video bitrate | Normalized minutes per minute | One 6-second segment |
|---|---|---:|---:|---:|
| 1080p | 1920 x 1080 | 4,500 kbps | 2 | 3.4 MB |
| 720p | 1280 x 720 | 2,500 kbps | 2 | 1.9 MB |
| 540p | 960 x 540 | 1,400 kbps | 1 | 1.1 MB |
| 360p | 640 x 360 | 700 kbps | 1 | 525 KB |
| 234p | 416 x 234 | 300 kbps | 1 | 225 KB |
| Audio | AAC-LC stereo, 48 kHz | 96 kbps | 0.4 | 72 KB |

This ladder is my starting point, not a standard. Most sessions here are a calm speaker or a slow scene, which compresses well, so test whether lower bitrates look the same.

Settings that matter:

- **Codec.** H.264 video and AAC audio, which every phone, browser and television plays.
- **Segments.** 6 seconds long, with a keyframe every 2 seconds, aligned across renditions so the player can switch between them cleanly. Apple recommends 6-second segments for HLS. In MediaConvert these are the output group's segment length (6) and fragment length (2).
- **Packaging.** MediaConvert's CMAF output group. It writes fragmented MP4 segments once and, by default, both an HLS playlist and a DASH manifest that point at them. AWS's own guidance is that one CMAF group replaces separate HLS and DASH groups, unless you must support players from before about 2013 or the few DASH players that insist on `.mp4` segments.
- **Separate audio.** Audio is its own output, not mixed into the video segments. Section 5 explains why that matters.
- **Rate control.** Quality-defined variable bitrate (QVBR), with the figures above as ceilings. A talking head then uses much less than the ceiling, which is why the model assumes an average of 1.8 Mbps delivered.
- **Frame rate.** Keep outputs at 30 frames a second or fewer. The billing multipliers in the table are AWS's figures for up to 30, and they rise above that.

What it costs and weighs:

| | Per hour of video | Per hour of audio-only content |
|---|---:|---:|
| Storage for all renditions, at the ceiling bitrates | 4.27 GB | 43 MB |
| Storage for the original (assumed: a 12 Mbps video upload, a 0.5 GB audio upload) | 5.4 GB | 0.5 GB |
| MediaConvert, Basic tier | $3.33 | $0.18 |
| MediaConvert, Professional tier | $5.32 | $0.28 |
| MediaConvert, Professional tier with audio normalization | $5.44 | $0.40 |

Encoding is paid once per session. A library of 1,000 hours of video and 300 hours of audio costs about $2,611 to encode on the Basic tier. MediaConvert bills at least 10 seconds for any output.

### Basic or Professional tier

AWS's pricing examples price each output by the features it uses. The Basic tier covers this ladder: H.264 in a single pass, AAC, HLS and CMAF packaging, quality-defined bitrate, and frame capture. AWS's pricing page lists these as Professional only: captions, DRM, more than one audio track, audio normalization, the color corrector, the deinterlacer, the noise reducer and accelerated transcoding. That leads to five decisions:

- **Captions.** HLS carries captions as a subtitle playlist that the top-level playlist points to, and that is where the iPhone's own player looks for them. Either run sessions that have captions on the Professional tier and let MediaConvert package them, or stay on Basic and have the worker write a second top-level playlist that adds the caption track. Captions are in the designs, so decide this early. Professional is the simpler choice and costs about $2 more per hour of video, once.
- **Loudness.** A quiet meditation should not be followed by a loud lesson. Either normalize in the worker before the job (ffmpeg's `loudnorm` filter rewrites the audio track and can copy the video untouched), or let MediaConvert do it on the Professional tier, where normalization is billed as an add-on: about 40 cents per hour of audio in total against 18 cents on Basic. Apple asks podcasters for about -16 LKFS with true peaks under -1 dBFS, which is a sensible target for spoken sessions too.
- **DRM.** An open decision since 10 December, when "nothing can be downloaded" became a rule. Signed cookies stop link sharing. They do not stop a signed-in member from saving the stream with a free tool, and DRM does. Nothing stops a member from recording the screen on every device, DRM included. File `08`, section 4, has what DRM involves, what it costs here and a recommendation on timing.
- **HDR uploads.** Recent iPhones record HDR video unless the owner turns it off. Converting HDR to standard range is done by MediaConvert's color corrector, a Professional feature that AWS says carries no extra charge within that tier. Detect HDR in the inspection step, then either send those jobs to the Professional tier or ask the creator to export in standard range.
- **Interlaced uploads.** Rare, from older cameras. The deinterlacer is also Professional. Treat these the same way as HDR.

## 5. Audio

There are three kinds of audio in the product, and each streams a little differently.

**The sound of a video session.** Because audio is a separate output, the player fetches video segments and audio segments side by side. When a member chooses "audio only" or locks the phone, the app loads the audio rendition's own playlist (`main_audio.m3u8` in the listing above) at the same position and stops fetching video. An HLS player accepts a single rendition's playlist as readily as the top-level one. There is no second encode and no second copy. Every video session is also an audio session at no extra cost.

**Audio-only sessions.** Guided practices and sleep audio are encoded to the same 96 kbps AAC output and packaged the same way, as segments. An earlier draft also had the worker join the audio into one file for downloading. That file is gone: one address that holds a whole session is the easiest thing in the product to save.

**Live audio.** Covered in section 8. Amazon IVS bills listeners who receive only audio at one tenth of its 720p rate.

How audio compares with video:

| | Video stream, average | Audio stream |
|---|---:|---:|
| Bitrate | 1.8 Mbps | 96 kbps |
| Data per hour | 810 MB | 43 MB |
| Data for a 10-minute session | 135 MB | 7.2 MB |
| CloudFront cost per hour at $0.085 a GB | 6.9 cents | 0.4 cents |
| Requests per minute of playback | 20 | 10 |

Choices specific to audio:

- **HLS for everything.** It starts quickly, a member can jump to minute 20 without fetching minutes 1 to 19, it follows the same access rule as video, and it leaves room for a second bitrate later. Nothing is published as a single audio file, however short.
- **One bitrate is enough to start.** 96 kbps stereo is small enough for nearly any connection. Add a 48 kbps output only if playback data shows members stalling.
- **Behaviour.** Audio keeps playing with the screen locked or the app in the background, shows controls on the lock screen, offers a sleep timer that fades out, and remembers the position. On the web that is the Media Session API. In Flutter, packages such as `just_audio` with `audio_service` provide it.
- **No downloads.** There is no offline listening. If the mobile app needs it one day, the only form that fits the rule is a copy the app keeps encrypted and nothing else can open. File `08`, section 6.

## 6. Delivery

Give media its own CloudFront distribution on its own hostname, separate from the distribution that serves the app. The two cache differently, are protected differently, are measured separately, and can sit on different pricing. The hostname must sit under the same registered domain as the app, for example `media.example.com` beside `app.example.com`. The reason is in the next part.

| Path | Origin | Who may fetch | Cached for |
|---|---|---|---|
| `/v/*` and `/a/*` | `media` bucket | Members holding signed cookies for that session | One year. Nothing from the request (cookies, headers, query strings) is part of the cache key |
| `/b/*` and `/i/*` | `media` bucket | Anyone | One year |
| `/m/*` | `materials` bucket | The reader, through signed URLs that each open one page or one chapter for two minutes (file `08`) | One year |

Other settings:

- HTTPS only, with HTTP/2 and HTTP/3 on.
- Compression on. CloudFront compresses HLS playlists and DASH manifests (it goes by the `Content-Type` header, so check on the first encode that playlists carry an HLS type). It does not compress segments, which are compressed already.
- Origin Shield enabled in the bucket's region, so the edge locations ask one regional cache instead of each asking S3.
- A response-headers policy that allows your app's origin to read media with credentials.
- Standard logs to the `logs` bucket.
- If your members are in North America and Europe, a price class limited to those regions keeps the per-gigabyte rate at the lowest tier.

### Who may watch: signed cookies

1. The player calls `POST /api/playback/authorize` with the session it wants and the member's access token.
2. The API verifies the token locally, checks that the member may watch (the answer is cached in Redis for a few minutes), and applies a per-member rate limit.
3. The API signs a short policy: "this holder may fetch `https://media.example.com/v/{asset_id}/*` until this time". The expiry is the session's length plus two hours. It returns the policy as three cookies, `CloudFront-Policy`, `CloudFront-Signature` and `CloudFront-Key-Pair-Id`, each marked `Secure` and `HttpOnly`, with `Domain` set to the shared parent domain and `Path` set to that session's folder. It also returns the playlist address and a playback session id.
4. The player requests the playlist and segments. CloudFront checks the signature at the edge and serves from its cache. A request without a valid signature is refused there and never reaches S3.

Details that save trouble later:

- **Why the shared domain.** A browser only accepts a cookie for the site that set it or for a parent domain of that site. The API cannot set a cookie for a media hostname on some other domain. With both under `example.com`, the API sets the cookies on `example.com`, limited by `Path` to one session's folder, and the browser sends them to `media.example.com`.
- **Why cookies and not signed URLs.** One HLS session is hundreds of files, and a player follows the plain addresses written in the playlist. A signed URL would have to be attached to every one of those requests. A signed cookie with a wildcard in its policy covers every file under a path, and AWS recommends cookies for exactly this case.
- **The key.** CloudFront accepts RSA 2048 or ECDSA 256 keys. Put the public key in a CloudFront key group. Keep the private key in Secrets Manager and load it into memory when a task starts, not on every request. Keep two keys in the group so you can rotate without an outage.
- **The hash.** CloudFront assumes a SHA-1 signature unless a fourth cookie, `CloudFront-Hash-Algorithm`, says `SHA256`. Sign with SHA-256 and send that cookie.
- **The mobile app.** Return the cookie values in the JSON reply as well, and have the app send them as a `Cookie` header on media requests.
- **The web player.** Safari plays HLS natively. On browsers that do not, use a player library such as hls.js, set to send credentials on its requests.

## 7. Playback records

| Call | When | What the server does |
|---|---|---|
| `POST /api/playback/authorize` | Once per stream | Section 6 |
| `POST /api/playback/heartbeat` | Every 30 seconds, and on pause, seek, end and when the tab is hidden | One Redis write: the member's position in that session. Replies with the number of seconds to wait before the next report |
| `GET /api/playback/resume` | When a session page opens | Reads the position from Redis, then PostgreSQL |

A worker copies changed positions from Redis to PostgreSQL once a minute in batches, and writes one row per finished stream for creator statistics. The database never sees individual heartbeats. The reply field lets the server stretch the interval from 30 to 60 seconds when it is busy, which halves this traffic without a release.

Tables: `media_asset` (id, creator, kind, status, duration, current revision), `media_rendition` (asset, revision, kind, height, bitrate, path), `image` (id, owner, kind, width, height, placeholder colour, revision), `playback_session` (id, member, asset, started, ended, seconds played, video or audio), `playback_progress` (member, asset, position, completed).

**Privacy.** On this platform, what a member watches says something about their health. Treat playback history like check-ins in the 9 December design: readable by that member only, shown to creators only as totals, never sent to advertising or analytics vendors with a session title attached. CloudFront logs hold session identifiers next to IP addresses, so restrict who can read the `logs` bucket.

## 8. Live sessions

Use Amazon IVS low-latency streaming on a Standard channel. The creator broadcasts from OBS or another encoder, or from the browser through the IVS Web Broadcast SDK. IVS encodes the stream into several qualities, and members receive it 3 to 5 seconds later through IVS's own delivery network and player. In the designs, member cameras and microphones stay off, so one-to-many streaming is the right fit. For an event that matters, broadcast from OBS. AWS's broadcast guide recommends a source outside the browser, such as OBS, when stability comes first.

- **Access.** Make the channel private. The API then signs a playback token for each member, a JSON Web Token signed with an ECDSA key whose public half you upload to IVS, and the player adds it to the playback address. This is the live equivalent of signed cookies. IVS allows three such keys at a time.
- **Replay.** IVS records the session into `live-recordings` as HLS, with a metadata file that lists what was recorded. Wait for the "Recording End" event before touching the files. The quickest replay is to serve that recording as it is. To give the replay the same ladder, loudness and captions as every other session, hand the recording's playlist to MediaConvert, which accepts a finished HLS recording as input and encodes from its best rendition. Check the first recording against MediaConvert's HLS input requirements.
- **Questions.** Members send questions through the API. A moderator approves them. The approved list is a small JSON file that CloudFront caches for five seconds, and the question "being answered now" is sent as timed metadata inside the stream, so it appears in step with the video. This needs no open connection per viewer, which matters at size (file `06`).
- **Open chat, if you want it.** IVS Chat bills $0.56 per 1,000 messages sent and $0.008 per 1,000 deliveries. Deliveries multiply by audience: 2,000 messages to 100,000 viewers is 200 million deliveries, about $1,601.

| Example | Cost at up to 720p |
|---|---:|
| 200 viewers for 30 minutes | $8 |
| 1,000 viewers for one hour | $74 |
| 100,000 viewers for one hour | $6,362 |

Input costs $2.00 an hour on a Standard channel. Delivery is billed per viewer-hour and costs twice as much at 1080p and a tenth as much for audio only. By default an account may have 15,000 concurrent live views in a region across all channels. Ask for more before any large event.

## 9. The banner video behind the glass

The banners play a muted loop behind frosted glass. Because the glass hides all detail, the loop can be very small.

- **The file.** 10 seconds, 426 x 240, about 200 kbps, no audio track: roughly 250 KB. Served from `/b/...` and cached for a year by CloudFront and the browser.
- **Bake the blur in.** Blur the loop when you encode it. In the browser the "glass" is then only a tinted layer over an already-blurred video, which is cheap to draw on any phone. Live `backdrop-filter: blur(36px)` is only needed where page content scrolls underneath the glass.
- **The still.** Each loop has a matching still image, served from `/i/...`. It is what the banner shows first, and all it ever shows for members who have asked for less motion.
- **Rules.** Show the still first and start the loop once the page is usable. Stop it when the tab is hidden, when the banner scrolls out of view, and when the member presses "Pause background", and remember that choice. Do not start it at all for members who have asked their device to reduce motion or save data.
- **Cost.** If every active member fetched the loop once a day with no caching at all, it would add 1.5 GB a month at 1,000 members and 1.5 TB at a million, against 628 TB of session traffic.

The Figma file's "How it works" page shows this banner layer by layer.

### The trailer on a program page

The Program page in the designs opens with a trailer that starts by itself, muted. Unlike the banner loop it is real video at real quality, so it is encoded like any session (section 4). Two things differ:

- **It is public.** A visitor who has not signed in must be able to watch it, so trailers are published under a path that needs no signed cookie, for example `/t/{program_id}/{rev}/`. Nothing that is not meant for everyone goes there.
- **It costs real data.** A 72-second trailer at the model's average of 1.8 Mbps is about 16 MB. If each active member opens two program pages a day and lets the trailer run for 30 seconds, that is about 8 TB a month at 100,000 members and 81 TB at a million, an eighth again on top of session traffic. Those two inputs are my assumptions and are not in `traffic_model.py`.

Rules that keep it in hand: cap an autoplaying trailer at the 540p rendition, start it only when it is on screen, stop it when it ends instead of looping, and show the still without playing for members on a data-saving connection or with reduced motion switched on. The cap matters most: 540p has a ceiling of 1.4 Mbps against 4.5 Mbps for 1080p, so a capped trailer should use well under the 1.8 Mbps assumed above.

## 10. Images

Images follow the same rule as video. The creator's file is never served. The worker makes fixed versions from it, and CloudFront serves those from paths that never change.

Since 10 December the designs draw session and program covers in the browser, from the program's colour and a large figure, so a card needs no image unless its creator uploads artwork. Avatars, banner stills and uploaded artwork still take the route below. The counts and costs in this section assume an image on every card, which makes them an upper bound.

| Image | Shape | Widths made | Comes from |
|---|---|---|---|
| Session thumbnail | 16:9 | 320, 640, 1280 | A frame the worker takes from the video with ffmpeg, or an image the creator uploads |
| Program poster | 2:3 | 240, 480, 960 | The creator's upload |
| Creator avatar | 1:1 | 96, 192, 384 | The creator's upload |
| Banner still | Matches the banner | 480, already blurred | A frame of the banner loop |
| Link preview | 1200 x 630 JPEG | One | The program poster, cropped. Used when someone shares a link |

How they are made:

1. An image upload takes the same route as any other file: a presigned upload into `uploads`, then the worker.
2. The worker opens the file with an image library that enforces a pixel limit (a small file can claim to be enormous once decoded), applies the camera's rotation, and removes all metadata. Phone photos carry the place they were taken, and a creator's home should not travel with their avatar.
3. It writes each width as WebP under `i/{image_id}/{rev}/{width}.webp`, stores the original in `masters`, and saves the image's size and one placeholder colour in the `image` table.
4. SVG uploads are refused, since an SVG can carry script. Animated images are reduced to their first frame.

MediaConvert's frame capture, which the Basic tier includes, is another way to take the thumbnail frame. I use ffmpeg in the worker because AWS's pricing page does not say how frame-capture outputs are billed.

How they are delivered:

- `/i/*` is public and cached for a year, like `/b/*`. Public means anyone who has the address can fetch the image, so only artwork that is meant to be seen goes there. A picture inside a private space or a worksheet belongs under a signed path.
- The page lists the widths in `srcset` and lets the browser choose. It gives every image its width and height so the layout does not jump, loads images below the first screen lazily, and paints the placeholder colour until the image arrives. The solid tones behind the avatars in the designs are that placeholder.
- A new upload gets a new `image_id` or `rev`, so nothing is ever purged from the cache.

What images add to the bill, from `traffic_model.py`. The assumption is mine: an active member loads 40 images a day at an average of 37.5 KB, which is 1.5 MB a day.

| | 1,000 | 10,000 | 100,000 | 1,000,000 |
|---|---:|---:|---:|---:|
| Image data per month | 9 GB | 90 GB | 900 GB | 9 TB |
| Image requests per month | 240,000 | 2.4 million | 24 million | 240 million |
| Added CloudFront cost, pay-as-you-go | $0 | $10 | $78 | $510 |

Images are about 1.4% of the data that sessions are, but about 21% of the requests. They barely move a pay-as-you-go bill. On a flat-rate plan they count toward the request allowance, and at every size in these notes the plan that fits the sessions still fits with images added. Storage is too small to matter: 40,000 sessions with three widths each and a 2 MB original come to about 85 GB, under two dollars a month.

## 11. What can go wrong, and the control for each

| Risk | Control |
|---|---|
| A member shares a playback link | Signed cookies cover one session and expire within hours. Limit authorizations per member, and watch for one account authorizing from many networks |
| A member saves a session or a book | No download exists and no complete file reaches the device. Beyond that it is the DRM decision and its limits, in file `08` |
| Someone finds the bucket address | Block Public Access, and a bucket policy that admits only CloudFront |
| A harmful file is uploaded | Type and size limits, a bucket that is never served, inspection and scanning, and encoding that rewrites every media file and image |
| An image gives away where it was taken | The worker removes metadata from every image before it is served |
| The signing key leaks | Secrets Manager with narrow permissions, two keys in the key group, a rehearsed rotation |
| A bot pulls video to run up the bill | Every media request needs a signature. A rate rule on the authorize endpoint. Budget alerts on CloudFront spend |
| Viewing history leaks | Section 7 |

## 12. What to measure

From the player: time from pressing play to the first frame, the share of sessions that stall, average rendition played, and failures by device. From CloudFront: cache hit ratio, error rates, and gigabytes by session. From the pipeline: time from upload to "in review", failed jobs, and encoding spend. Put one number in front of the team every week: cost per delivered hour.

## What I could not check

- **The exact file names MediaConvert writes.** AWS's page on output names shows the top-level playlist and manifest for a CMAF group and nothing more. The listing in section 2 is illustrative for that reason.
- **Whether this exact job is billed as Basic.** The pricing page lists features per tier and does not include a job like this one as a worked example. The first invoice will show it.
- **The audio segment extension.** `.cmfa` is the CMAF standard's extension for audio and I expect MediaConvert to use it. AWS's documentation, as far as I read it, only names `.cmfv`.
- **How frame-capture outputs are billed.** Not stated on the pricing page.
- **S3 storage prices on AWS's own page.** Its price tables did not load for me. The figures used here match several independent write-ups of the AWS price list, the most recent dated November 2026.
- **Routine settings.** Lifecycle rules, Block Public Access, origin access control, cache and response-header policies, HTTP/3, price classes, S3's EventBridge notifications and IVS timed metadata are long-standing features. I described them from knowledge of the services and did not re-read their pages for this pass.
- **Anything that depends on your traffic.** Average bitrate, image weight and cache hit ratio are assumptions until you measure them.

## Sources

Checked on 10 December 2026.

**Storage**

- [Amazon S3 pricing](https://aws.amazon.com/s3/pricing/) (storage classes, minimum durations and sizes)
- [Amazon S3 performance guidelines](https://docs.aws.amazon.com/AmazonS3/latest/userguide/optimizing-performance.html)
- [Amazon S3 request rate announcement](https://aws.amazon.com/about-aws/whats-new/2018/07/amazon-s3-announces-increased-request-rate-performance)
- [GuardDuty Malware Protection for S3](https://docs.aws.amazon.com/guardduty/latest/ug/gdu-malware-protection-s3.html) and [its object tags](https://docs.aws.amazon.com/guardduty/latest/ug/monitor-enable-s3-object-tagging-malware-protection.html)

**Encoding**

- [AWS Elemental MediaConvert pricing](https://aws.amazon.com/mediaconvert/pricing) (tiers, multipliers, what each tier includes, the 10-second minimum)
- [MediaConvert: choosing your streaming output groups](https://docs.aws.amazon.com/mediaconvert/latest/ug/choosing-your-streaming-output-groups.html) (CMAF in place of separate HLS and DASH groups, `.cmfv`)
- [MediaConvert: output file names and paths](https://docs.aws.amazon.com/mediaconvert/latest/ug/output-file-names-and-paths.html)
- [MediaConvert: setting the fragment length](https://docs.aws.amazon.com/mediaconvert/latest/ug/setting-the-fragment-length.html)
- [MediaConvert: list of EventBridge events](https://docs.aws.amazon.com/mediaconvert/latest/ug/mediaconvert_event_list.html) and [the COMPLETE event](https://docs.aws.amazon.com/mediaconvert/latest/ug/ev_status_complete.html)
- [MediaConvert: color space conversion](https://docs.aws.amazon.com/en_us/mediaconvert/latest/ug/converting-the-color-space.html) and [HDR to SDR tone mapping](https://aws.amazon.com/about-aws/whats-new/2020/03/hdr-to-sdr-tone-mapping-now-available-with-aws-elemental-mediaconvert)
- [MediaConvert: HLS input requirements](https://docs.aws.amazon.com/en_us/mediaconvert/latest/ug/using-hls-inputs.html)
- [Apple: HLS authoring specification](https://developer.apple.com/library/archive/documentation/General/Reference/HLSAuthoringSpec/) and [WWDC 2019 session on HLS](https://developer.apple.com/videos/play/wwdc2019/502/?time=342) (6-second segments)
- [Apple Podcasts: audio requirements](https://podcasters.apple.com/support/audio-requirements) (loudness)

**Delivery**

- [CloudFront: serve private content with signed URLs and signed cookies](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/PrivateContent.html)
- [CloudFront: decide between signed URLs and signed cookies](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/private-content-choosing-signed-urls-cookies.html)
- [CloudFront: set signed cookies using a custom policy](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/private-content-setting-signed-cookie-custom-policy.html) (cookie names, attributes, hash algorithm)
- [CloudFront: restrict access to files](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/private-content-overview.html) (origin access control, key types)
- [CloudFront: serve compressed files](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/ServingCompressedFiles.html)
- [CloudFront: Origin Shield](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/origin-shield.html)
- [CloudFront for media: configuration best practices](https://docs.aws.amazon.com/whitepapers/latest/amazon-cloudfront-media/cloudfront-configuration-best-practices.html)

**Live**

- [Amazon IVS pricing](https://aws.amazon.com/ivs/pricing/), [features](https://aws.amazon.com/ivs/features/) and [low-latency quotas](https://docs.aws.amazon.com/ivs/latest/LowLatencyUserGuide/service-quotas.html)
- [Amazon IVS: private channels](https://docs.aws.amazon.com/ivs/latest/LowLatencyUserGuide/private-channels-workflow.html), [playback keys](https://docs.aws.amazon.com/ivs/latest/LowLatencyUserGuide/private-channels-create-key.html) and [playback tokens](https://docs.aws.amazon.com/ivs/latest/userguide/private-channels-generate-tokens.html)
- [Amazon IVS: auto-record to S3](https://docs.aws.amazon.com/ivs/latest/LowLatencyUserGuide/record-to-s3.html)
- [Amazon IVS: Web Broadcast SDK, low-latency streaming](https://docs.aws.amazon.com/ivs/latest/LowLatencyUserGuide/broadcast-web.html) and [the same SDK's real-time guide](https://docs.aws.amazon.com/ivs/latest/RealTimeUserGuide/broadcast-web.html) (the advice to prefer a source outside the browser)

**Devices and players**

- [Apple: change video recording settings on iPhone](https://support.apple.com/guide/iphone/change-video-recording-settings-iphc1827d32f/14.0/ios) (HDR video)
- [Apple: delivering WebVTT subtitles and captions in HLS](https://developer.apple.com/documentation/http-live-streaming/delivering-subtitles-and-captions.md)
