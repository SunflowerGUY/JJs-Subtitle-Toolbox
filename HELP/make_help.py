"""
Builds the help file -- JJ's Subtitle Toolbox (5 Nov 2026).

help_source.html (the words) + images\\ (the pictures) -> "Subtitle Toolbox Help.html"
beside the app: one file, with the pictures inside it, so it can be copied on its own.
The version is read from the newest SUBTITLE TOOLBOX_v*-W.py.

    python make_help.py            (build.bat runs it too)
    python make_help.py --web      (the GitHub Pages copy, in ..\\docs)
    python make_help_shots.py      (first, to take the screenshots again)
"""
import base64
import glob
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
APP = os.path.dirname(HERE)
SOURCE = os.path.join(HERE, "help_source.html")
OUT = os.path.join(APP, "Subtitle Toolbox Help.html")
TYPES = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".gif": "image/gif", ".svg": "image/svg+xml"}


def version():
    # By number, so v0-12 comes after v0-9.
    scripts = sorted(glob.glob(os.path.join(APP, "SUBTITLE TOOLBOX_v*-W.py")),
                     key=lambda p: [int(n) for n in re.findall(r"\d+", os.path.basename(p))])
    if not scripts:
        return ""
    m = re.search(r'^APP_VERSION = "([^"]+)"', open(scripts[-1], encoding="utf-8").read(), re.M)
    return m.group(1).rsplit(".", 1)[0] if m else ""     # "0.3.W" -> "0.3"


def main():
    html = open(SOURCE, encoding="utf-8").read().replace("{{VERSION}}", version())
    missing = []

    def inline(m):
        path = os.path.join(HERE, m.group(2).replace("/", os.sep))
        kind = TYPES.get(os.path.splitext(path)[1].lower())
        if not kind or not os.path.isfile(path):
            missing.append(m.group(2))
            return m.group(0)
        data = base64.b64encode(open(path, "rb").read()).decode("ascii")
        return f'{m.group(1)}data:{kind};base64,{data}{m.group(3)}'

    html = re.sub(r'(<img[^>]*?\ssrc=")(images/[^"]+)(")', inline, html)
    with open(OUT + ".part", "w", encoding="utf-8", newline="\n") as fh:
        fh.write(html)
    os.replace(OUT + ".part", OUT)
    print(f"Help written: {OUT}  ({os.path.getsize(OUT) / 1e6:.1f} MB, version {version()})")
    if missing:
        print("  Pictures not found:", ", ".join(missing))
        sys.exit(1)


# ---- Web build for GitHub Pages (10 Dec 2026) --------------------------------------------
# python make_help.py --web   ->  ..\docs\index.html + ..\docs\images\ (pictures as separate files),
# with link-preview (Open Graph) tags and a Download link. The repository name below is an
# assumption: change REPO if the GitHub repository is called something else.
GITHUB_USER = "SunflowerGUY"
REPO = "JJs-Subtitle-Toolbox"
PAGES_URL = f"https://{GITHUB_USER.lower()}.github.io/{REPO}/"
RELEASES_URL = f"https://github.com/{GITHUB_USER}/{REPO}/releases/latest"
PREVIEW_IMAGE = "images/automatic.jpg"
DESCRIPTION = "Fix subtitles that are out of time with the film: measure the drift, correct it, and make an SRT from the film&#39;s own speech. Free, for Windows."


def main_web():
    import shutil
    html = open(SOURCE, encoding="utf-8").read().replace("{{VERSION}}", version())
    docs = os.path.join(APP, "docs")
    os.makedirs(os.path.join(docs, "images"), exist_ok=True)
    used = set(re.findall(r'<img[^>]*?\ssrc="images/([^"]+)"', html))
    missing = [n for n in used if not os.path.isfile(os.path.join(HERE, "images", n))]
    for n in used - set(missing):
        shutil.copy2(os.path.join(HERE, "images", n), os.path.join(docs, "images", n))
    title = re.search(r"<title>(.*?)</title>", html).group(1)
    tags = (f'<meta name="description" content="{DESCRIPTION}">\n'
            f'<meta property="og:type" content="website">\n'
            f'<meta property="og:title" content="{title}">\n'
            f'<meta property="og:description" content="{DESCRIPTION}">\n'
            f'<meta property="og:url" content="{PAGES_URL}">\n'
            f'<meta property="og:image" content="{PAGES_URL}{PREVIEW_IMAGE}">\n'
            f'<meta name="twitter:card" content="summary_large_image">\n')
    html = html.replace("</title>", "</title>\n" + tags, 1)
    html = html.replace("</style>", "nav a.dl { display: block; text-align: center; background: var(--blue); color: #fff;"
                        " padding: 8px; border-radius: 8px; font-weight: 600; margin: 0 6px 14px; }\n"
                        "nav a.dl:hover { text-decoration: none; filter: brightness(1.1); }\n</style>", 1)
    button = f'<a class="dl" href="{RELEASES_URL}">Download</a>'
    html, n = re.subn(r'(<div class="ver">[^<]*</div>)', lambda m: m.group(1) + "\n  " + button, html, count=1)
    if not n:
        print("  Could not place the Download link (no <div class=\"ver\"> found)")
    with open(os.path.join(docs, "index.html"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(html)
    open(os.path.join(docs, ".nojekyll"), "w").close()      # GitHub Pages: serve the files as they are
    print(f"Web help written: {os.path.join(docs, 'index.html')}  ({len(used) - len(missing)} pictures copied)")
    if missing:
        print("  Pictures not found:", ", ".join(missing))
        sys.exit(1)


if __name__ == "__main__":
    main_web() if "--web" in sys.argv else main()
