# Design

The designs live in Figma: [GoodSolace web designs](https://www.figma.com/design/SO7l8VNGYAUqqKLxbvcmyc/GoodSolace-web-designs). They cover the website first, at desktop width (1440). "GoodSolace" is a working name and may change.

`figma-ledger.json` in this folder lists the node id of every screen, board, component and style, and [`LINKS.md`](../LINKS.md) turns those into links. [`references.md`](references.md) records which parts of the designs read as generated, what was changed because of it, and the outside references that were looked at.

## What is in the file

**Page "Screens".** Eleven screens, each drawn once and shown in two themes. The Dark row is on top and the Light row is below it.

| Screen | What it is for |
|---|---|
| 01 Onboarding | The first visit, before the home screen |
| 02 Home | The featured program behind glass, a short list for tonight, and an index of programs in large type. Then it ends |
| 03 Program | One program: a trailer at the top, then its sessions, materials and creator |
| 04 Watch | The player, with audio-only, captions and the session list |
| 05 Creators | A list of creators, with what each one helps with |
| 06 Creator page | One creator: who they are, then programs, sessions, materials and live reminders |
| 07 Community | Spaces and posts. The only place members talk |
| 08 Check-in | The daily check-in |
| 09 Live session | A live session with moderated questions |
| 10 Write a post | Posting to a space |
| 11 Reader | A worksheet or a book, read inside the app |

**Page "Components".** The colour, spacing and radius variables, the text styles, the components the screens are made of, and the old stand-in footage board.

**Page "How it works".** A map of the design that points at every video and image and says where it comes from. It is not part of the product.

| Board | What it shows |
|---|---|
| 00 Start here | What the page is for, the three kinds of marker, and how to play the banner |
| 01 Banner in motion | The Home banner as a frame of its own, in dark and in light. These are the frames to play |
| 02 The glass, layer by layer | The same banner four times, with one more layer switched on each time |
| 03 Home | A half-size copy of Home with a numbered marker on the banner loop, the banner still, tonight's list and the program index |
| 04 Watch | A half-size copy of Watch with the steps that follow pressing Play: permission, playlist, segments, progress, audio only, captions |
| 05 From upload to screen | The flow from a creator's browser to a member's player, with the same step numbers as file `01` |
| 06 100,000 streams in one hour | The three readings of that hour as bars against the limits AWS applies by default |
| 07 Links | Links into this repository |

Markers are amber for a video or audio stream, teal for an image, and white for a call to your own servers.

## Two themes from one set of screens

Colours are variables in a collection named `Color` with two modes, Dark and Light. Fills and strokes on the screens are bound to those variables. The Light row is the same set of frames with the mode switched, so nothing is drawn twice: change a variable and both rows follow.

| Collection | Holds |
|---|---|
| `Primitives` | Raw colour values, including the two glass tints |
| `Color` | Named roles (background, text, border, accent) with a Dark and a Light value |
| `Space` | The spacing scale |
| `Radius` | Corner radii |

Type is Instrument Sans for the interface, Sofia Sans Extra Condensed, bold and in capitals, for titles, covers and figures, and Literata for long reading in the reader.

## What changed on 10 and 11 December, in order

1. **The modern direction.** True black and clean white, condensed capital titles, a trailer-first Program page. Described under "The modern direction" below.
2. **Talk lives in Community.**
3. **Nothing is downloadable, and a reader is built in.**
4. **Floating tabs and a Creator page header with no hard edge.**
5. **Covers are designed, not photographed.** Flat colour covers in place of gradient footage. It followed an audit of what read as generated, which is in [`references.md`](references.md).
6. **The quiet direction, on 11 December.** The request was "unique, modern and fairly simple". The colour covers went, and so did the cards. This is the current state, and the next section describes it.

Each step has a saved version in Figma's history. "Versions to restore", at the end, lists them.

## The quiet direction

One idea: the interface is lists and large type, in black, white, grey and one amber accent, and the Home screen ends.

- **Home ends.** One banner, a short list headed "Also tonight", an index of programs, and the line "That is everything for tonight." A product that teaches people to scroll less should not be an endless feed. Home is 2,012 pixels tall, down from 2,766.
- **Also tonight** is set like a timetable. Each row starts with one large condensed figure: a time ("7:00 PM"), a length ("2 MIN") or a verb ("READ"). Then a title, one line of detail and one button.
- **Programs are an index in large type.** Each name is a line in the condensed capitals at 72. Programs the member has started are in the primary text colour, with where they are in amber ("Session 3 of 7 with Maya Okafor"). The rest are dimmer. The type is the picture, so nothing waits for artwork.
- **Sessions are rows everywhere.** A condensed number, a title, a length. The colour blocks are gone from Program and Watch.
- **Creators is a list.** A small avatar, the name and credential, what the creator helps with, followers, and Follow. Ten rows fit where two rows of cards did.
- **The Creator page** lists programs in the same large type and the latest sessions as rows.
- **Program has no side column.** The creator is named under the title, and the list of what you will learn is gone.
- **One neutral tone** stands wherever film or a photograph will go: the player, the trailer and avatar discs use `ink/800` in both themes, as a video surface would. The banners sit on `color/bg/subtle`, so they follow the theme.
- **One disc.** The only drawn shape is a pale disc behind the banner glass and in the trailer. It takes its colour from `color/bg/inverse` at 12% in the banners.

The lists and index lines are plain frames, not components yet. Make them components before the next screens are added.

What is still a placeholder: the player, the trailer and the banner are neutral frames where film will play.

## Talk lives in Community

The Discussion tab is gone from Program and Watch, and so is the list of comments under a session. Community, in the top navigation, is the one place members talk. It already had a space for each program a member follows, so a conversation about a session happens in that program's space. A member reaches it from Community, not from the session.

## Nothing is downloadable

Every Download button is now Read, or Listen for audio. The buttons that fetched every material at once are gone. Read opens the reader. The Creator page lists a book among its materials, to show that a creator's own book is read in the same place.

What the rule takes behind the screen, and where it stops, is in [`docs/architecture/08-no-downloads-and-the-reader.md`](../docs/architecture/08-no-downloads-and-the-reader.md).

## The reader

Screen 11. It takes the whole window, with no site navigation, so nothing competes with the page.

- **The page.** A two-page spread at desktop width, each column 520 pixels wide, set in Literata at 19 on 31. A chapter opens with its number and its title in the condensed capitals.
- **Controls float.** Back to the program at the top left. The book's title and author in the middle. Contents, text settings ("Aa"), search and bookmark at the top right. Previous and next at the edges. Progress at the foot, as the share read and the time left in the chapter.
- **A highlight** is shown in the accent colour, underlined.
- **Two quiet lines at the foot.** "Read here only. This book cannot be downloaded or printed." on the left, and the member mark, "Open on Sam K.'s account", on the right. File `08` explains the mark.
- **One new variable.** `color/text/reading` is `mist/200` (`#D4D4DA`) in Dark and `ink/800` in Light. Pure white on true black is tiring over a long page, and this is softer while staying well above the contrast a reader needs.
- **Three new text styles.** `reader/body`, `reader/body-italic` and `reader/chapter`.

The book in the design is invented: "A quieter evening", by the invented creator Maya Okafor. The words on the page were written for the design.

## Floating tabs

The `Tab` component is a pill. The current tab has a glass fill and no underline. A row of tabs is a floating bar: a glass fill, a background blur and no dividing line under it. This is the same on Program, Watch and the Creator page.

## The Creator page header

- **No hard edge.** The banner is 640 tall and fades into the page colour over its last 220 pixels. There is no line under it.
- **Who they are.** A card on the right says who the creator works with, how long they have practised, when their license was last checked, and what they offer here. It is the answer to "who is this" before a member presses Follow.
- **Tabs float** at the foot of the banner.
- **One sentence** ("12.4K followers. Live on Thursdays.") stands where four small pills stood.

### How it should behave on scroll

These are notes for the build. Nothing here is built, and the Figma screen shows the resting state only.

| Scroll position | Top navigation | Banner | Tabs |
|---|---|---|---|
| At the top | No background. It sits on the banner | Full height. The name is large and the card is visible | A floating bar at the foot of the banner |
| The first 240 pixels | Unchanged | The picture behind the glass moves at half the page's speed. The card fades out. The name shrinks toward 60% of its size | Ride up with the page |
| Once the tabs reach the navigation | Turns solid in the page colour, with no line under it | Out of view | Stick 12 pixels under the navigation. A small avatar and the name appear at their left, and Follow at their right |
| Scrolling back up | The same in reverse | | |

Rules for whoever builds it:

- Tie the movement to the scroll position, not to a timer, so it stops when the member stops.
- Animate only `transform` and `opacity`. They do not make the page lay itself out again.
- The tab bar's own blur is the only live blur on the page.
- Members who ask their device for less motion get the two end states with no movement between them.

A sketch, untested:

```css
.creator-tabs { position: sticky; top: calc(var(--nav-height) + 12px); z-index: 2; }
.top-nav::before { content: ""; position: absolute; inset: 0; background: var(--color-bg-page); opacity: 0; }

@supports (animation-timeline: scroll()) {
  .creator-card    { animation: fade-out linear both; animation-timeline: scroll(root); animation-range: 0px 240px; }
  .creator-name    { animation: shrink linear both;   animation-timeline: scroll(root); animation-range: 0px 240px; transform-origin: left bottom; }
  .banner-loop     { animation: drift linear both;    animation-timeline: scroll(root); animation-range: 0px 640px; }
  .top-nav::before { animation: appear linear both;   animation-timeline: scroll(root); animation-range: 520px 640px; }
}
@keyframes fade-out { to { opacity: 0; } }
@keyframes shrink   { to { transform: scale(0.6); } }
@keyframes drift    { to { transform: translateY(160px); } }
@keyframes appear   { to { opacity: 1; } }

@media (prefers-reduced-motion: reduce) {
  .creator-card, .creator-name, .banner-loop { animation: none; }
}
```

CSS scroll-driven animations (`animation-timeline`) shipped in Chrome and Edge 115 and in Safari 26, and Firefox turned them on by default in version 159 on 27 October 2026. That is recent. A member on an older browser gets the sticky tabs, and a class set by an `IntersectionObserver` switches the navigation between its two states with no movement in between.

## Covers are designed, not photographed (10 December, since replaced)

This section describes the step before the quiet direction. It is kept as a record, and its Figma version can be restored. On 11 December the ten cover styles and the ten avatar tones were all set to one neutral tone and the cards that carried them were removed.

The first designs used soft gradient scenes wherever the product would later show footage. They read as generated, and there is no real footage yet to put in their place. So covers no longer pretend to be photographs.

- **Every program has one flat colour.** Ten paint styles, `cover/01 ember` to `cover/10 plum`.
- **A session card** shows that colour and one large figure in the condensed capitals: the session number ("03"), the length of a single short practice ("2 MIN"), or the day of a live session ("SAT").
- **A program poster** shows the colour and the title, in the same capitals. The serif italic is gone, so the designs have one display voice.
- **Session rows** on Program and Watch carry the session number in the colour block.
- **The player frame, the trailer and the banner** take the program's colour too.
- **An avatar** takes the colour of its creator's main program. The paint styles `tone/01` to `tone/10` hold the same ten values.

| Program | Cover |
|---|---|
| Sleep and winding down (Maya Okafor) | `cover/03 aubergine`, `#3A2A55` |
| Steady under pressure (Dr. Lena Park) | `cover/02 deep water`, `#123C4A` |
| The quiet hour (Tomas Reyes) | `cover/06 night`, `#1B2547` |
| Scrolling less (Aisha Bello) | `cover/09 sea glass`, `#1F6B63` |
| Soft mornings (Hana Mori) | `cover/05 dawn`, `#B56A4A` |
| Boundaries at work (Daniel Osei) | `cover/07 clay`, `#A8552E` |
| The worry loop (Maya Okafor) | `cover/10 plum`, `#5B2440` |
| Steady mornings (Maya Okafor) | `cover/01 ember`, `#8A3B24` |

`cover/04 moss` (`#2E4630`) and `cover/08 slate` (`#5D6670`) are used only on avatars so far.

Also changed in the same pass: clusters of small tags became one tag and a plain sentence, and each creator card gained a line saying what that creator helps with.

In the product a cover is a few lines of CSS and no image request. A creator who uploads artwork gets an image in its place, through the image route in file `01`, section 10.

What this does not solve: the player, the trailer and the banner are where film will play, and in the designs they are flat frames. The first real photographs and footage of real creators will do more for these screens than any further design change.

## The modern direction

Earlier on 10 December the designs moved toward the look of current streaming products. The reference was a program page on Mindvalley that you shared: a trailer playing at the top, a very large condensed title, one clear action, a line of counts, and tabs. Those are patterns that many services use, and the designs take the patterns. They do not take that page's typeface, colours, wording, layout measurements or imagery.

| What changed | Before | Now |
|---|---|---|
| Dark theme | Navy backgrounds and navy-tinted greys | True black, with neutral greys for surfaces and borders |
| Light theme | Blue-tinted whites and greys | Clean white, with neutral greys |
| Primary button | Amber pill | A white pill on dark and a black pill on light. Amber stays as the accent for tags and progress |
| Large titles | Instrument Serif, italic | Sofia Sans Extra Condensed, bold, capitals |
| Glass | A purple tint | A neutral smoked tint |
| Program page | Title over a glass banner | A trailer first: a large rounded video with pause, sound and full-screen controls, then the title, the creator and the synopsis beside one primary action, then tabs |

The trailer in the designs is a neutral frame with one pale disc. It stands in for a real trailer, which would be filmed.

A trailer that plays by itself is not free to deliver. Section 9 of [`docs/architecture/01-media-pipeline.md`](../docs/architecture/01-media-pipeline.md) has the arithmetic and the rules that keep it small.

## The glass banner

The banners on Home and the Creator page play a video behind frosted glass. Bottom layer first:

| Layer | What it is |
|---|---|
| `Background video` | The moving picture. In Figma it is a neutral tone, `color/bg/subtle`, and in the product it is a short muted loop |
| `Moving light` | One pale disc that drifts and fades behind the glass, in `color/bg/inverse` at 12%. It exists only in Figma, to stand in for motion in the footage |
| `Glass` | A tint over everything behind it, with a background blur of 36 and a little grain. The tint is the variable `color/bg/glass-pane`: `#08080A` at 50% in Dark, `#FAFAFB` at 70% in Light |
| `Sheen` | A faint diagonal highlight, as light would fall across a pane |
| `scrim` | A darkening behind the text. It is still in the file and switched off, because a flat field does not need it. Switch it on again when real footage goes in |
| `fade into page` | The foot of the banner fades into the page colour, so there is no edge |
| `Top nav` and the content | Navigation, title, description, buttons |
| `Pause background` | A small button that stops the motion. It is always there |

In the product the blur is baked into the loop when it is encoded, so the browser only has to draw a tint over a small video. Section 9 of [`docs/architecture/01-media-pipeline.md`](../docs/architecture/01-media-pipeline.md) has the file size, the rules for when the loop may play, and what it costs to deliver. A sketch of the markup and styles:

```html
<header class="banner">
  <video class="banner-loop" muted loop playsinline preload="none" poster="/i/…/480.webp"></video>
  <div class="banner-glass"></div>
  <div class="banner-content">…</div>
  <button class="banner-pause" type="button">Pause background</button>
</header>
```

```css
.banner        { position: relative; overflow: hidden; }
.banner-loop   { position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover; }
.banner-glass  { position: absolute; inset: 0; background: var(--color-bg-glass-pane); }
.banner-content, .banner-pause { position: relative; }

/* Members who ask for less motion get the still and nothing else */
@media (prefers-reduced-motion: reduce) {
  .banner-loop { display: none; }
}
```

The script that goes with it sets the video's source and calls `play()` only after the page is usable, and pauses it when the tab is hidden, when the banner leaves the screen, and when the member presses the button.

## How the banner moves in Figma

The glass banners on Home and the Creator page, in both themes, are animated with Figma Motion keyframes on a ten-second timeline:

- The disc in `Moving light` travels a few hundred pixels and returns, while its opacity falls and rises.
- `Background video` still scales from 1.12 to 1.2 and slides 56 pixels and back. On a flat field that shows nothing. The keyframes are kept for the day footage goes in.
- The first and last keyframes match, so the motion can loop.
- The Program trailer has its own motion on the same timeline length: the disc rises a little.

To watch it, open the frame named `01 Banner in motion` on the "How it works" page, switch to Figma Motion, and press Play on the timeline or tap the spacebar. The canvas, and any screenshot of it, shows the resting frame. A timeline belongs to a top-level frame, so each screen that has a banner has its own, and so do boards 02 and 03.

What was checked and what was not:

- The keyframes were read back from the file after they were first written, and every timeline reported ten seconds. They were not read back again after the cover change, which removed layers and left the remaining tracks alone.
- Figma rendered a ten-second MP4 of the dark banner from the earlier keyframes without an error.
- Nobody has watched a render or the timeline. The environment that built the file could not download from Figma's file host, and Figma's scripting interface there does not export animated frames. Treat the motion as unreviewed until you have pressed Play.

## Stand-in footage

`footage/gen.py` draws ten slow, quiet scenes with numpy and Pillow, and the first designs used them wherever the product would show footage. Since the cover change the designs no longer use them. The generator and the stills stay here as a record, and the board that shows them is still on the Components page.

To draw them again: `python3 design/footage/gen.py`. It writes its output beside itself.

There are no pictures of real people anywhere in the designs.

## Versions to restore

Figma keeps each of these in the file's version history, under these names:

| Version | What it holds |
|---|---|
| How it works page, moving banners | The navy look, before the modern direction |
| Modern direction: true black, condensed titles, trailer-first Program | The modern direction, with gradient footage, the Discussion tab and Download buttons |
| Community only, built-in reader, floating tabs | Today's structural changes, still with gradient footage. Restore this one to get the footage look back |
| Designed covers in place of footage | The cover system, before the session rows and the How it works page followed |
| Designed covers, session figures, How it works brought in line | The colour covers, complete |
| Before the quiet direction (colour covers) | The same, saved on 11 December as a restore point |
| Quiet direction: lists, large type, a Home that ends | The current state, and the one to review |

## Sources

Checked on 10 December 2026, for the note on scroll behaviour.

- [web.dev: new to the web platform in October 2026](https://web.dev/blog/web-platform-10-2026) (scroll-driven animations in every major browser, with version numbers)
- [InfoQ: Firefox 159 enables CSS scroll-driven animations](https://infoq.com/news/2026/12/firefox-159-scroll-animations) (the date)
- [WebKit: a guide to scroll-driven animations with just CSS](https://www.webkit.org/blog/17101/a-guide-to-scroll-driven-animations-with-just-css/)
