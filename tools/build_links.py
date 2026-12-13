#!/usr/bin/env python3
"""Build LINKS.md: every link the project has, in one place.

It reads two things and writes one:

    design/figma-ledger.json   node ids of every screen and board in the Figma file
    docs/**/*.md, design/*.md  every external source the documents cite
    LINKS.md                   the result

Run it from anywhere after editing the documents or the ledger:

    python3 tools/build_links.py

Nothing is listed from memory. An external link appears here only if a document
in docs/ or design/ cites it, and the documents only cite pages that were opened
and read.
"""
import collections
import glob
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPO_URL = "https://github.com/Ifthikar20/Mental_health_app"

# (heading, substrings of the URL that put a link under it), first match wins
TOPICS = [
    ("Keeping content inside the app: the reader, DRM and screen capture",
     ["readium", "edrlab", "thorium-web", "nutrient.io", "pixelmelt", "androidauthority", "heise.de",
      "developer.android.com", "apple.com/forums", "apple.com/streaming/fps", "speke", "encryption-",
      "implementing-digital-rights", "wiki/Widevine", "forasoft", "mux.com/blog/protect", "mux.com/docs/guides/protect",
      "cloudflare.com/stream/viewing", "vdocipher", "private-content-signed-urls"]),
    ("Design references on Dribbble", ["dribbble.com"]),
    ("Browser features the designs rely on", ["web.dev", "webkit.org", "infoq.com/news/2026/12"]),
    ("How real streaming services are built",
     ["netflix.com", "apnic.net", "wiki/Open_Connect", "streaminglearningcenter", "mux.com/blog", "classmethod.jp",
      "systemdesign.one", "analyticsindiamag", "thenewstack.io", "arpitbhayani", "solutions/", "awslabs/video-on-demand",
      "primevideotech", "infoq.com/news/2023/05", "thestack.technology", "fastly.com", "storyblok.com"]),
    ("Amazon CloudFront: delivery, signed access, plans, limits",
     ["cloudfront", "CloudFront", "PricingPlanManager", "cf_region", "repost.aws"]),
    ("Amazon S3 and upload scanning", ["/s3/", "AmazonS3", "amazon-s3", "guardduty"]),
    ("AWS Elemental MediaConvert: encoding", ["mediaconvert"]),
    ("Amazon IVS: live sessions", ["/ivs"]),
    ("Application hosting on AWS: load balancer, containers, database, sign-in, testing policy",
     ["elasticloadbalancing", "load-balancer-capacity", "AmazonECS", "fargate", "/rds/", "cognito", "ec2/testing"]),
    ("Django", ["djangoproject", "channels.readthedocs"]),
    ("Who runs what: evidence for the framework choice",
     ["instagram-engineering", "qconsf", "adminlte", "sentry.io", "infoq.com", "shopify.engineering", "packtpub"]),
    ("Security, member safety and privacy law", ["owasp.org", "samhsa.gov", "ftc.gov", "atg.wa.gov"]),
    ("Managed video services, for comparison", ["cloudflare.com", "mux.com"]),
    ("Apple: HLS, audio loudness, iPhone video", ["apple.com"]),
]
OTHER = "Other"

DOCS = [
    ("docs/system-design.md", "The application: architecture, load balancing, scaling, Django, security, failure modes, build order"),
    ("docs/architecture/00-README.md", "Streaming at scale: index, traffic model, cost tables, how sure each number is"),
    ("docs/architecture/01-media-pipeline.md", "Upload to playback: buckets, encoding, audio, signed access, live, the banner loop, images"),
    ("docs/architecture/02-scale-1k-members.md", "What to run at 1,000 monthly members"),
    ("docs/architecture/03-scale-10k-members.md", "What to run at 10,000"),
    ("docs/architecture/04-scale-100k-members.md", "What to run at 100,000"),
    ("docs/architecture/05-scale-1m-members.md", "What to run at 1,000,000"),
    ("docs/architecture/06-100k-streams-in-one-hour.md", "100,000 streams in one hour: design, limits, runbook"),
    ("docs/architecture/07-real-world-references.md", "How real streaming services are built, and what each means here"),
    ("docs/architecture/08-no-downloads-and-the-reader.md", "Nothing leaves as a file: the built-in reader, the DRM decision, and where protection stops"),
    ("docs/architecture/traffic_model.py", "The calculator behind every figure"),
    ("design/README.md", "How the Figma file is organised: the layout, the colour system, the reader, the Creator page header and its scroll notes, the glass banner"),
    ("design/references.md", "Which parts of the designs read as generated, what was changed, and the Dribbble shots that were looked at"),
    ("design/figma-ledger.json", "Node ids for every screen, board, component and style"),
    ("design/footage/", "Stand-in footage: the generator and the ten stills used in the designs"),
    ("tools/contrast_check.py", "Checks every colour pair in the designs for contrast, and the banner disc's path against the text"),
]


def figma(ledger, node=None):
    url = f"https://www.figma.com/design/{ledger['file']['key']}/GoodSolace-web-designs"
    return url + (f"?node-id={node.replace(':', '-')}" if node else "")


def figma_section(ledger):
    out = ["## Figma", "",
           f"- [{ledger['file']['name']}]({figma(ledger)}): the whole file",
           ]
    for name, node in ledger["pages"].items():
        out.append(f"- [Page: {name}]({figma(ledger, node)})")
    out += ["", "### Screens", "", "| Screen | Dark | Light |", "|---|---|---|"]
    dark, light = ledger["screens"]["Dark"], ledger["screens"]["Light"]
    for name in dark:
        out.append(f"| {name} | [open]({figma(ledger, dark[name])}) | [open]({figma(ledger, light[name])}) |")
    banners = ledger["glassBanners"]["frames"]
    out += ["", "### Glass banners (the video behind the glass)", "", "| Banner | Dark | Light |", "|---|---|---|"]
    for name in banners["Dark"]:
        out.append(f"| {name} | [open]({figma(ledger, banners['Dark'][name])}) | [open]({figma(ledger, banners['Light'][name])}) |")
    trailer = ledger.get("programTrailer")
    if trailer:
        out += ["", f"The Program page opens with a trailer in place of a glass banner: "
                    f"[dark]({figma(ledger, trailer['Dark'])}), [light]({figma(ledger, trailer['Light'])})."]
    how = ledger.get("howItWorks")
    if how:
        out += ["", "### How it works (the page that points at every video and image)", ""]
        out.append(f"- [Page: How it works]({figma(ledger, how['page'])})")
        for name, node in how.get("boards", {}).items():
            out.append(f"- [{name}]({figma(ledger, node)})")
    out += ["", "### Building blocks", "",
            f"- [Stand-in footage board]({figma(ledger, ledger['footage']['board'])}) and [the note beside it]({figma(ledger, ledger['footage']['note'])})"]
    for name in ("Player", "Top nav", "Title card", "Poster card", "Creator card", "Button", "Avatar"):
        if name in ledger["components"]:
            out.append(f"- [Component: {name}]({figma(ledger, ledger['components'][name])})")
    return out


def sources_section():
    found = collections.OrderedDict()
    paths = glob.glob(os.path.join(ROOT, "docs", "**", "*.md"), recursive=True) + glob.glob(os.path.join(ROOT, "design", "*.md"))
    for path in sorted(paths):
        rel = os.path.relpath(path, ROOT)
        for text, url in re.findall(r"\[([^\]]+)\]\((https?://[^)\s]+)\)", open(path, encoding="utf-8").read()):
            if "figma.com/" in url:  # the project's own file, listed under "Figma" above
                continue
            entry = found.setdefault(url, {"text": text, "files": []})
            if rel not in entry["files"]:
                entry["files"].append(rel)
    groups = collections.OrderedDict((heading, []) for heading, _ in TOPICS)
    groups[OTHER] = []
    for url, entry in found.items():
        heading = next((h for h, keys in TOPICS if any(k in url for k in keys)), OTHER)
        groups[heading].append((entry["text"], url, entry["files"]))
    out = ["## External sources", "",
           f"{len(found)} pages, each cited by at least one document in `docs/` or `design/`. "
           "The file names after each link say where it is used.", ""]
    for heading, items in groups.items():
        if not items:
            continue
        out += [f"### {heading}", ""]
        for text, url, files in sorted(items, key=lambda i: i[0].lower()):
            names = ", ".join(f"`{os.path.basename(f)}`" for f in files)
            out.append(f"- [{text}]({url}) ({names})")
        out.append("")
    return out, len(found)


def main():
    ledger = json.load(open(os.path.join(ROOT, "design", "figma-ledger.json"), encoding="utf-8"))
    sources, count = sources_section()
    lines = ["# Links", "",
             "Every link the project has, in one place. This file is generated by `tools/build_links.py`. "
             "Edit the documents or `design/figma-ledger.json` and run it again, and do not edit this file by hand.", "",
             "## Project", "",
             f"- [Repository]({REPO_URL})",
             f"- [Figma file]({figma(ledger)})", ""]
    lines += figma_section(ledger) + [""]
    lines += ["## Documents in this repository", ""]
    lines += [f"- [`{path}`]({path}): {what}" for path, what in DOCS]
    lines += [""] + sources
    with open(os.path.join(ROOT, "LINKS.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines).rstrip() + "\n")
    print(f"LINKS.md written: {count} external sources")


if __name__ == "__main__":
    main()
