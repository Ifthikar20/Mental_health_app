# Mental_health_app

A mental health and wellness platform: programs of video and audio sessions made by creators, learning materials, a moderated community, daily check-ins and live sessions. Members find a creator they trust and follow them.

The designs use the working name **GoodSolace**. The name is not final.

## Status: setup only

As of 10 December 2026 there is **no application code** in this repository. Nothing has been built, deployed or load tested. What is here is the groundwork: the design, the architecture, the numbers behind it, and every link collected along the way. Building starts from this.

## What is here

| Path | What it is |
|---|---|
| [`docs/system-design.md`](docs/system-design.md) | The application: one Django codebase on AWS, how load balancing and scaling work, the security design, how it is likely to break, and a build order. Written 9 December 2026 |
| [`docs/architecture/`](docs/architecture/00-README.md) | Streaming at scale. How video, audio and images are stored, encoded and delivered, one file per audience size (1,000, 10,000, 100,000 and 1,000,000 members), and a design for 100,000 streams in one hour. Start with `00-README.md` |
| [`docs/architecture/08-no-downloads-and-the-reader.md`](docs/architecture/08-no-downloads-and-the-reader.md) | What "nothing can be downloaded" takes: the reader built into the app, the DRM decision, and how far each protection really goes |
| [`docs/architecture/traffic_model.py`](docs/architecture/traffic_model.py) | The calculator behind every figure in those files |
| [`design/`](design/README.md) | How the Figma file is organised, the layout, the colour system, the reader, the Creator page header and how it should behave on scroll, and how the glass banner is built |
| [`design/references.md`](design/references.md) | Which parts of the designs read as generated and what was changed, with the Dribbble shots that were looked at |
| [`LINKS.md`](LINKS.md) | Every link in one place: the Figma file and each screen in it, the documents here, and every external source the documents cite |
| [`tools/build_links.py`](tools/build_links.py) | Rebuilds `LINKS.md` from the documents and the Figma ledger |
| [`tools/contrast_check.py`](tools/contrast_check.py) | Checks the colours in the designs for contrast, and the path of the banner's moving disc against the text on it |

## The design in eight lines

1. **One Django application**, split into modules, running as containers on AWS behind CloudFront and a load balancer. PostgreSQL for data, Redis for caching and playback positions, a queue feeding background workers.
2. **Media never passes through the application servers.** S3 stores it and CloudFront delivers it. The API only decides who may watch and records progress.
3. **Start on a managed video service, and move to your own pipeline around 10,000 members.** The pipeline is S3, MediaConvert, CloudFront with signed cookies, and Amazon IVS for live sessions.
4. **Audio is close to free to deliver**, so every video session is also offered as audio.
5. **What a member watches is health information.** Playback history, check-ins and journals are readable by that member only.
6. **Two themes, one set of screens, one colour per program.** The designs are drawn once and shown in dark and light through colour variables. A program's name and its numbers wear its colour, and amber marks where the member is.
7. **Nothing can be downloaded.** Sessions play in the app, and worksheets and books open in a reader built into it. No download exists and no complete file reaches the device. A screenshot cannot be stopped everywhere, and the documents say so.
8. **Talk lives in Community.** Program and session pages carry no comments.

Each line is argued in the documents above, with its sources.

## How far to trust the numbers

- Prices and service limits were read from the providers' own pages on 10 December 2026. The sources are listed at the end of each document and collected in `LINKS.md`.
- Traffic, capacity and cost figures are calculated by `traffic_model.py` from those prices and from assumptions about how members behave. The assumptions are mine. Replace them with measurements as soon as there are any.
- `docs/architecture/00-README.md` has a table, "How sure each number is", that sorts every kind of statement by where it comes from, and a list of what could not be established.

## Using the calculator

```
python3 docs/architecture/traffic_model.py            # a readable report
python3 docs/architecture/traffic_model.py --json     # the same numbers as JSON
```

It needs Python 3.9 or later and nothing else. Change the assumptions at the top of the file and run it again to get your own tables.

## Checking the colours

```
python3 tools/contrast_check.py          # a summary, and any pair below its bar
python3 tools/contrast_check.py --all    # every pair
```

It holds the colour values as they stood in the Figma file on 13 December 2026. If a variable changes there, change it in the script and run it again.

## Discussed, and not yet written down here

- **The name.** Options and a trademark check were discussed. Nothing is decided.
- **Where content comes from.** How sessions are sourced, reviewed and licensed, and how a licence is checked before a session is published. This needs its own document before the first creator is signed.
- **The mobile app.** The designs cover the website. The mobile screens come later.

## What comes next

The build order is in section 10 of `docs/system-design.md`. Phase 0 there is foundations: infrastructure as code, a build pipeline with security checks, staging and production environments, sign-in, health checks, logging and alerts. No feature comes before that. Section 11 of the same document lists the decisions that are still open and are yours to make.
