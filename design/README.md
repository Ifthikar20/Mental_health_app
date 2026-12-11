# Design

The designs live in Figma: [GoodSolace web designs](https://www.figma.com/design/SO7l8VNGYAUqqKLxbvcmyc/GoodSolace-web-designs). They cover the website first, at desktop width (1440). "GoodSolace" is a working name and may change.

`figma-ledger.json` in this folder lists the node id of every screen, board, component and style, and [`LINKS.md`](../LINKS.md) turns those into links.

## What is in the file

**Page "Screens".** Ten screens, each drawn once and shown in two themes. The Dark row is on top and the Light row is below it.

| Screen | What it is for |
|---|---|
| 01 Onboarding | The first visit, before the home screen |
| 02 Home | The featured program behind glass, then rows of sessions and programs |
| 03 Program | One program: a trailer at the top, then its sessions, materials and creator |
| 04 Watch | The player, with audio-only, captions and the session list |
| 05 Creators | Browse creators and follow them |
| 06 Creator page | One creator: banner, programs, live reminders |
| 07 Community | Spaces and posts |
| 08 Check-in | The daily check-in |
| 09 Live session | A live session with moderated questions |
| 10 Write a post | Posting to a space |

**Page "Components".** The colour, spacing and radius variables, the text styles, the components the screens are made of, and the stand-in footage board.

**Page "How it works".** A map of the design that points at every video and image and says where it comes from. It is not part of the product.

| Board | What it shows |
|---|---|
| 00 Start here | What the page is for, the three kinds of marker, and how to play the banner |
| 01 Banner in motion | The Home banner as a frame of its own, in dark and in light. These are the frames to play |
| 02 The glass, layer by layer | The same banner four times, with one more layer switched on each time |
| 03 Home | A half-size copy of Home with a numbered marker on the banner loop, the banner still, the thumbnails, the posters, the avatars and the progress row |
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

Type is Instrument Sans for the interface and Sofia Sans Extra Condensed, bold and in capitals, for the large titles. Instrument Serif survives only as lettering on some program posters.

## The modern direction

On 10 December the designs moved toward the look of current streaming products. The reference was a program page on Mindvalley that you shared: a trailer playing at the top, a very large condensed title, one clear action, a line of counts, and tabs. Those are patterns that many services use, and the designs take the patterns. They do not take that page's typeface, colours, wording, layout measurements or imagery.

| What changed | Before | Now |
|---|---|---|
| Dark theme | Navy backgrounds and navy-tinted greys | True black, with neutral greys for surfaces and borders |
| Light theme | Blue-tinted whites and greys | Clean white, with neutral greys |
| Primary button | Amber pill | A white pill on dark and a black pill on light. Amber stays as the accent for tags, progress and the active tab |
| Large titles | Instrument Serif, italic | Sofia Sans Extra Condensed, bold, capitals |
| Glass | A purple tint | A neutral smoked tint, so the footage gives the colour |
| Program page | Title over a glass banner | A trailer first: a large rounded video with pause, sound and full-screen controls, then the title, the creator, the tags and the synopsis beside one primary action, then tabs |

Because colours are variables and the titles share two text styles, most of this was a change to a handful of values, and every screen followed. The Program page was rebuilt by hand in both themes.

The trailer in the designs is drawn with shapes (a sky, a sun, three ridges, mist), so it stays sharp at any size and can move. It stands in for a real trailer, which would be filmed.

A trailer that plays by itself is not free to deliver. Section 9 of [`docs/architecture/01-media-pipeline.md`](../docs/architecture/01-media-pipeline.md) has the arithmetic and the rules that keep it small.

To return to the earlier look, restore the Figma version named "How it works page, moving banners".

## The glass banner

The banners on Home and the Creator page play a video behind frosted glass. The Program page had one too, and now opens with a clear trailer (see "The modern direction" below). The viewer can tell something is moving and cannot make out what. Bottom layer first:

| Layer | What it is |
|---|---|
| `Background video` | The moving picture. In Figma it is an image fill that drifts and slowly grows, and in the product it is a short muted loop |
| `Moving light` | Three large blurred shapes that drift and fade behind the glass. They exist only in Figma, to stand in for motion in the footage |
| `Glass` | A tint over everything behind it, with a background blur of 72 and a little grain. The tint is the variable `color/bg/glass-pane`: `#08080A` at 50% in Dark, `#FAFAFB` at 70% in Light |
| `Sheen` | A faint diagonal highlight, as light would fall across a pane |
| `Glass edge` | A one-pixel border |
| `scrim` | A soft darkening behind the text. Dark theme only |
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

- `Background video` scales from 1.12 to 1.2 and back, and slides 56 pixels to the left and back. The scale keeps its edges out of view while it slides.
- Each shape in `Moving light` travels a few hundred pixels and returns, while its opacity falls and rises.
- The first and last keyframes match, so the motion can loop.
- The Program trailer has its own motion on the same timeline length: the sun rises a little, the three ridges slide at different speeds, and the mist drifts.

To watch it, open the frame named `01 Banner in motion` on the "How it works" page, switch to Figma Motion, and press Play on the timeline or tap the spacebar. The canvas, and any screenshot of it, shows the resting frame. A timeline belongs to a top-level frame, so each screen that has a banner has its own, and so do boards 02 and 03.

What was checked and what was not:

- The keyframes were read back from the file after they were written, and every timeline reports ten seconds.
- Figma rendered a ten-second MP4 of the dark banner from those keyframes without an error.
- Nobody has watched that render or the timeline yet. The environment that built the file could not download from Figma's file host, and Figma's scripting interface there does not export animated frames. Treat the motion as unreviewed until you have pressed Play.

## Stand-in footage

The pictures in the designs are not photographs. `footage/gen.py` draws ten slow, quiet scenes with numpy and Pillow, and the designs use them wherever the product will later show licensed or commissioned footage. There are no people in them.

| File | Used for in the designs |
|---|---|
| `still-01-ember-dusk.jpg` | Home banner, session and program cards |
| `still-02-deep-water.jpg` | Session and program cards |
| `still-03-violet-hour.jpg` | Cards |
| `still-04-moss-light.jpg` | Cards |
| `still-05-dawn.jpg` | Cards |
| `still-06-night-field.jpg` | Cards |
| `still-07-clay-sun.jpg` | Cards |
| `still-08-fog.jpg` | Cards |
| `still-09-sea-glass.jpg` | Cards |
| `still-10-plum.jpg` | Creator banner, cards |

To draw them again: `python3 design/footage/gen.py`. It writes its output beside itself.

Creator avatars are solid tones for the same reason: the designs contain no pictures of real people.
