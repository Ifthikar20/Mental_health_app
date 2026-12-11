# 08. Nothing leaves as a file: the reader, and what "no downloads" takes

**Decided on 10 December 2026.** Nothing on the platform can be downloaded. Sessions are watched and heard inside the app. Worksheets, guides and books are read in a reader built into the app, the way a Kindle book stays inside Kindle. Talk about a session happens in Community, not under the session.

This file covers what that rule changes in the design, how the reader works, what the rule takes for video and audio, and how far each kind of protection really goes. Service behaviour was checked against the pages listed under Sources. Nothing here has been built or tested.

One limit shapes everything below. A member who can see a page can photograph it, and a member who can hear a session can record it. The design can remove every download, make sure no complete file ever reaches the device, and encrypt what does reach it. It cannot stop a screenshot on every device, and nothing stops a second phone pointed at the screen. Section 2 says where each line falls.

## 1. What changes

| Area | Before | Now |
|---|---|---|
| Program and session pages | A Discussion tab and a list of comments | Neither. Talk lives in Community, in the top navigation |
| Materials | A Download button on each worksheet, and a button that fetched them all | A Read button that opens the reader, or Listen for audio |
| Audio sessions | Each was also published as one `download.m4a` for offline listening | Segments only, like video. No single file exists |
| The `materials` bucket | The original PDF, handed out through a five-minute signed address | Pages and chapters the worker made for the reader. The original stays in `masters` |
| DRM on video | "Not in this design" | An open decision. Section 4 says what it involves |
| Offline use in a mobile app | Planned, by saving `download.m4a` in the app | Not planned. If it is wanted later, section 6 describes the only form that fits the rule |

File `01` has been edited to match.

## 2. Four levels of "cannot be downloaded"

| Level | What it means | What it stops | What it does not stop |
|---|---|---|---|
| 1. No download control | No button, link or menu item saves anything | Nearly everyone. Most people never look further | Anyone who opens the browser's developer tools |
| 2. No complete file reaches the device | Video and audio arrive as six-second segments. Documents arrive a page or a chapter at a time. The original never leaves `masters` | "Save as", copying one address, a right click on a video | A script that collects the pieces. For unencrypted video a free tool does this in one command, given the member's own cookies |
| 3. What arrives is encrypted, and the key stays inside the device's protected player (DRM) | Video and audio only | Those free tools. A saved segment is useless without a licence | Recording the screen, on devices that allow it |
| 4. The screen itself | The picture a member is allowed to see | Depends on the device, below | A camera pointed at the screen |

The design reaches level 2 for everything today. Level 3 is the DRM decision in section 4.

What each kind of device allows at level 4:

- **A website** cannot block a screenshot or a screen recording. A video protection vendor's own glossary says capture on desktop web can be deterred, with a watermark, and not prevented.
- **An Android app** can. A window flag named `FLAG_SECURE` makes screenshots come out blank and keeps the window off displays that are not secure. Google's page adds a caveat: on Android 11 and earlier it holds on about 70% of devices.
- **An iPhone app** cannot block a screenshot. An Apple engineer said so on Apple's developer forum in July 2026, and pointed to an interface (`sceneCaptureState`) that tells an app when the screen is being recorded or mirrored. The app can hide the page while that lasts.

## 3. The reader

### What a member can do

Open a worksheet, a guide or a book from any Read button. Turn pages, jump by chapter, search, change the text size, bookmark a page, highlight a sentence, and come back to the same place on another device. There is no download and no print. Screen 11 in the Figma file shows it.

### Two kinds of document

| Kind | Examples | Stored as | Why |
|---|---|---|---|
| Fixed pages | A worksheet, an illustrated guide, any PDF | One image per page in two widths, and each page's text as a separate small file | The layout is the content. Page images cannot be turned back into the PDF by renaming a file |
| Flowing text | A book, uploaded as EPUB | One cleaned HTML fragment per chapter, and a list of the chapters | The text has to reflow when the text size or the window changes, and a screen reader has to be able to read it |

### From upload to page

1. The creator uploads a PDF or an EPUB the same way as any other file: a presigned upload into `uploads` (file `01`, section 3).
2. GuardDuty scans it. The worker waits for the verdict before it opens the file.
3. The worker converts it. A PDF becomes page images and page text. An EPUB is unpacked, stripped of scripts and anything that loads from elsewhere, and split into chapters.
4. The results go to `materials`. The original goes to `masters` and is deleted from `uploads`.
5. A person reviews it. Only then can members open it.

The layout in `materials`, as an illustration:

```
m/{doc_id}/{rev}/manifest.json            title, author, chapters or page count, sizes
m/{doc_id}/{rev}/p/{n}/{width}.webp       page n as an image, for fixed pages
m/{doc_id}/{rev}/t/{n}.json               the text of page n, for search and screen readers
m/{doc_id}/{rev}/c/{n}.html               chapter n, for flowing text
```

No address in this bucket returns a whole document.

### How pages reach the reader

| Call | When | What the server does |
|---|---|---|
| `POST /api/reader/open` | A member presses Read | Checks that the member may read it. Returns the manifest, the member's place, bookmarks and highlights |
| `POST /api/reader/pages` | As the member reads, a few pages ahead | Returns signed addresses for at most six pages or one chapter, each valid for two minutes. Counts the pages this member has asked for |
| `POST /api/reader/position` | On a page turn, batched, and on closing | One Redis write, as for playback |
| `GET /api/reader/search` | A member searches the book | Searches the stored text on the server and returns places, not text |

- **Why signed addresses here and cookies for video.** A CloudFront signed URL made with the ready-made ("canned") policy names exactly one file and an expiry. AWS's table says such a policy cannot be reused for several files. That is a nuisance for video, which is hundreds of files, and it is what the reader wants: the page holds permission for the six pages it is showing and for nothing else.
- **The count.** The six-page window, and a ceiling of 40 pages a minute and 400 an hour for one member, are my starting figures. A fast reader never meets them. A script that wants the whole library does, and it shows up in the logs when it does.
- **What the count does not do.** A member can still save every page of one book they are allowed to read, by screenshot or by asking for pages at a human pace. The count stops one account from copying everything in an afternoon. It does not make one book impossible to copy.
- **Caching.** Pages never change once written, so CloudFront can keep them for a year, as it does for media. It checks an address's expiry at the time of each request.

### In the browser

- The reader draws chapters as ordinary text in the page, in its own typography. Fixed pages are images, with the page's text laid invisibly over each one so that selection, search and screen readers work.
- There is no download or print control. The print stylesheet hides the book. Selecting text works, because highlighting needs it. Copying can be capped at a number of characters per book, which is how publishing protection expresses it: Readium LCP, the open standard, counts a copy allowance in characters and a print allowance in pages.
- These are speed bumps. Developer tools can read anything the page shows.
- **Do not scramble the text.** Amazon's reader for the web goes further: according to a detailed write-up from October 2025, it sends each letter as a numbered shape, changes the numbering on every request, and serves five pages at a time. The same write-up describes rebuilding a whole book anyway, by matching the shapes. Text sent as shapes is also not text to a screen reader. On a platform for wellbeing I would keep real text and accept that a determined member can copy a book they paid to read.

### The member mark

The reader shows a quiet line with the member's name at the foot of the screen ("Open on Sam K.'s account"). It is there to discourage sharing screenshots, and it is honest about why. A document viewer vendor's guide recommends the same thing for the same reason. Stamping the name into each page image would be stronger and would mean making images per member, which defeats caching. That is not in this design.

### Build it or adopt one

Readium is the open-source reading toolkit behind many library and bookshop apps. Its web toolkit works the way this section does: the browser never receives the EPUB. A publication server turns the EPUB into a web publication on request, and the reader fetches a manifest and then one resource at a time. EDRLab, its main contributor, also publishes Thorium Web, an open-source reader built on that toolkit with React and Next.js.

Three things from EDRLab's own page matter here:

- As of late 2025 it reads flowing and fixed-layout EPUB. PDF was listed as planned. So worksheets need the page-image path above either way.
- It will not support Readium's own DRM in the browser. The page's reason is that encryption secrets cannot survive being exposed there.
- EDRLab was building a separate protection for web reading, with a first version expected in early 2026 and tied to licensing fees. I did not find its current status.

My suggestion: try Thorium Web for books before writing a reader, and write the fixed-page viewer yourself, since it is the smaller job.

### Records

Tables: `document` (id, creator, kind, status, page or chapter count, current revision), `document_part` (document, revision, number, kind, path), `reading_position` (member, document, place), `reading_mark` (member, document, place, kind, note).

What a member reads says something about their health, as what they watch does. Reading positions, bookmarks and highlights are readable by that member only, and creators see totals.

## 4. Video and audio

**What file `01` already does.** Signed cookies stop anyone without a membership and stop a shared link from working. With the single audio file gone, nothing a player receives is a complete session.

**What it does not do.** A signed-in member's cookies open every segment of a session, and the segments are not encrypted. A free tool can fetch them and join them. That is level 2 in the table above.

**What level 3 takes.** MediaConvert encrypts the segments with keys from a DRM provider and players fetch a licence from the same provider.

- The job stays one CMAF output group. AWS's table shows that group carrying FairPlay, Widevine and PlayReady together.
- MediaConvert talks to the provider through an interface called SPEKE, and the provider has to support it. AWS lists the providers that do, Axinom, BuyDRM, castLabs and EZDRM among them.
- DRM is a Professional tier feature. Encoding goes from $3.33 to $5.32 for an hour of video and from 18 to 28 cents for an hour of audio, once per session.
- The provider charges for licences. I did not collect those prices.
- Apple approves FairPlay credentials only for a team that provides a streaming service to consumers. The account holder has to ask, and Apple will not accept the request from a third party on your behalf.
- The players have to ask for a licence before they play.

**What level 3 buys.** A saved segment is useless, so the free tools stop working. How well the key itself is kept depends on the device. Widevine, the system in Chrome and Android, has levels: at the top level decryption and video processing happen inside a protected part of the device, and at the bottom level they happen in ordinary software. Desktop Chrome, Edge and Firefox get the bottom level. Apple devices use FairPlay.

**On a managed service.** The 9 December design starts on a managed video service, so the same question arises there.

| Service | What its own pages say |
|---|---|
| Mux | DRM is an add-on, generally available since November 2025: $100 a month and $0.003 per licence at the time of that announcement. Mux handles Widevine and PlayReady. FairPlay still needs your own request to Apple |
| Cloudflare Stream | Signed tokens with expiry, country and address rules. An MP4 download works only if downloads are enabled on the video and the token allows it. The security page does not mention DRM |

**My recommendation.** Launch at level 2 with the member mark, and keep downloads switched off on whichever service you use. Send Apple the FairPlay request early, because it is the slow step and costs nothing to hold. Turn DRM on when a creator's contract asks for it or when you find sessions being passed around. The reason to wait is not the money. It is one more supplier and one more way for playback to fail in the first months.

## 5. Decisions that are yours

| Decision | Choices | What I would do |
|---|---|---|
| DRM on video and audio | At launch, later, or never | Later, with the Apple request sent now |
| How much text a member may copy from a book | Nothing, a short passage, or no limit | A short passage, a few hundred characters a book |
| The member mark | Visible, or none | Visible in the reader. Not on video at first |
| Screenshots in the mobile app | Block on Android and hide during recording on iPhone, or allow | Block and hide in the reader and the player. Allow elsewhere |
| Offline in the mobile app | Never, or later inside the app only | Decide after launch. Section 6 says what "inside the app only" means |

## 6. How others do it

**Kindle.** On 26 February 2025 Amazon removed "Download & transfer via USB", the option that let a customer download a bought book to a computer. Reporting at the time noted that those downloaded files were the ones tools could strip the protection from, and that Amazon gave no reason. Books still reach Kindle devices and apps, and the desktop app still keeps books on the computer in a protected form that only the app can open with a registered account. That is the Kindle model, and it is the only form of offline use that fits this rule: the app keeps an encrypted copy that nothing else can open.

**Kindle on the web.** Described in section 3: five pages per request, letters sent as shapes, and a write-up showing it rebuilt anyway. Two lessons. Serving a few pages at a time is what a very large reader does. Making text unreadable to machines raises the cost of copying and does not end it.

**Readium LCP.** The publishing industry's open protection for EPUB, PDF and audiobooks. A book is encrypted with a key that sits, itself encrypted, inside a small licence. The licence can carry a start and end date, a print allowance in pages and a copy allowance in characters. It protects a file that is handed to a reading app, so it suits a mobile app with offline reading and not a website. EDRLab certifies every implementer and charges a yearly fee.

**PDF viewers.** A commercial viewer's guide says that opening a PDF in a browser sends its data to the browser, which makes it impossible to fully prevent a download. Its stronger mode has the server send the pages being viewed as images instead of the file, and it suggests a watermark with the user's details. Section 3 uses the same two ideas.

## What I could not check

- **DRM provider prices**, and how long Apple takes to approve a FairPlay request.
- **Whether simpler segment encryption is on MediaConvert's Basic tier.** The DRM pages I read cover the SPEKE route only.
- **Whether Amazon IVS live streams can carry DRM.** File `01` uses signed playback tokens for live sessions.
- **What each browser does when the screen is recorded during DRM playback.** Not tested.
- **The current state of EDRLab's protection for web reading.** Its page gave an expected date and no more.
- **Which library should turn PDF pages into images**, and its licence.
- **Player libraries.** That common web players can request DRM licences is from general knowledge. I did not re-read their pages for this file.
- **Everything that depends on building it.** The page window, the limits and the reader's speed are untested.

## Sources

Checked on 10 December 2026.

**Readers and documents**

- [EDRLab: Readium Web](https://www.edrlab.org/software/readium-web/) (publication server, formats, why no DRM in the browser, the planned web protection)
- [Thorium Web on GitHub](https://github.com/edrlab/thorium-web)
- [Readium LCP specification](https://readium.org/lcp-specs/releases/lcp/latest) (keys, the licence, print and copy allowances)
- [EDRLab: Readium LCP questions and answers](https://www.edrlab.org/?p=8870) (certification and the yearly fee)
- [Nutrient: prevent print or download](https://www.nutrient.io/guides/web/document-security/prevent-print-or-download.md) (a viewer vendor on what can and cannot be prevented)
- [CloudFront: use signed URLs](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/private-content-signed-urls.html) (canned and custom policies, when expiry is checked)

**Kindle**

- [Android Authority: Amazon ends Kindle USB transfers](https://androidauthority.com/p-3526576) (15 February 2025)
- [heise online: Amazon stops direct downloads of Kindle e-books](https://heise.de/-10281763)
- [PixelMelt: reversing Kindle's web obfuscation](https://blog.pixelmelt.dev/kindle-web-drm/) (15 October 2025. One person's account, not confirmed by Amazon)

**Screens**

- [Android: secure sensitive activities](https://developer.android.com/security/fraud-prevention/activities) (`FLAG_SECURE` and its limits)
- [Apple developer forum: screenshot protection on iOS](https://developer.apple.com/forums/thread/838583) (an Apple engineer's reply, July 2026)
- [VdoCipher: screen capture blocking](https://www.vdocipher.com/glossary/screen-capture-blocking/) (a vendor's summary by platform)

**DRM**

- [MediaConvert: content encryption and DRM](https://docs.aws.amazon.com/mediaconvert/latest/ug/implementing-digital-rights-management-drm.html), [MediaConvert: encryption requirements](https://docs.aws.amazon.com/mediaconvert/latest/ug/encryption-requirements.html) and [MediaConvert: which DRM systems each output group supports](https://docs.aws.amazon.com/mediaconvert/latest/ug/encryption-choosing-speke-version.html)
- [AWS: DRM platform providers that support SPEKE](https://docs.aws.amazon.com/speke/latest/documentation/customer-onboarding.html)
- [AWS Elemental MediaConvert pricing](https://aws.amazon.com/mediaconvert/pricing) (DRM is a Professional tier feature)
- [Apple: FairPlay Streaming](https://developer.apple.com/streaming/fps) (who may request credentials)
- [Wikipedia: Widevine](https://en.wikipedia.org/wiki/Widevine) and [Fora Soft: Widevine L1, L2 and L3](https://www.forasoft.com/learn/video-streaming/articles-streaming/widevine-l1-l2-l3) (security levels, and which browsers get which. Second-hand)
- [Mux: DRM is generally available](https://www.mux.com/blog/protect-your-video-content-with-drm-now-ga) (10 November 2025, price) and [Mux: protect videos with DRM](https://www.mux.com/docs/guides/protect-videos-with-drm) (FairPlay needs your own request)
- [Cloudflare Stream: secure your stream](https://developers.cloudflare.com/stream/viewing-videos/securing-your-stream)
