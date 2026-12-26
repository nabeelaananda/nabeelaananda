"""Draw the project cards and put them in README.md. Settings live in projects.json."""
import json
import os
import re
import urllib.request
from html import escape
from pathlib import Path

from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont

USER = "nabeelaananda"
ROOT = Path(__file__).resolve().parent.parent
FONTS = Path(__file__).resolve().parent / "fonts"
BOLD = TTFont(FONTS / "manrope-latin-800-normal.woff2")
TEXT = TTFont(FONTS / "manrope-latin-500-normal.woff2")
MONO = TTFont(FONTS / "ibm-plex-mono-latin-400-normal.woff2")
INK, SOFT, BLUE = "#0b2239", "#2a5c91", "#a2d2ff"
W, H, LEFT, ROOM = 205, 232, 18, 172


def get(path):
    headers = {"Accept": "application/vnd.github+json"}
    if os.getenv("GITHUB_TOKEN"):
        headers["Authorization"] = f"Bearer {os.environ['GITHUB_TOKEN']}"
    request = urllib.request.Request(f"https://api.github.com{path}", headers=headers)
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)


def width(font, text, size):
    glyphs, cmap = font.getGlyphSet(), font.getBestCmap()
    return sum(glyphs[cmap[ord(c)]].width for c in text if ord(c) in cmap) * size / font["head"].unitsPerEm


def fit(font, text, size, room=ROOM):
    if width(font, text, size) <= room:
        return text
    while text and width(font, text + "...", size) > room:
        text = text[:-1]
    return text.rstrip(" -_") + "..."


def draw(font, text, x, y, size, fill, extra=""):
    glyphs, cmap, scale = font.getGlyphSet(), font.getBestCmap(), size / font["head"].unitsPerEm
    pen = SVGPathPen(glyphs, ntos=lambda v: f"{v:.1f}")
    for char in text:
        if ord(char) in cmap:
            glyph = glyphs[cmap[ord(char)]]
            glyph.draw(TransformPen(pen, (scale, 0, 0, -scale, x, y)))
            x += glyph.width * scale
    return f'<path fill="{fill}" d="{pen.getCommands()}" {extra}/>'


def wrap(text, size=12.5, limit=2):
    rows, row, words = [], "", text.split()
    while words:
        trial = f"{row} {words[0]}".strip()
        if width(TEXT, trial, size) <= ROOM or not row:
            row = trial
            words.pop(0)
        elif len(rows) == limit - 1:
            row = f"{row} {' '.join(words)}"
            break
        else:
            rows.append(row)
            row = ""
    return [fit(TEXT, r, size) for r in rows + [row] if r]


def bars(values):
    step, tallest = ROOM / len(values), max(abs(v) for v in values) or 1
    out = f'<path d="M{LEFT} 116H{LEFT + 169}" stroke="{INK}"/>'
    for i, value in enumerate(values):
        size = max(2, abs(value) / tallest * 51)
        top, fill = (116 - size, "#fff") if value > 0 else (116, INK)
        out += f'<rect x="{LEFT + 1 + i * step:.1f}" y="{top:.1f}" width="{step * .7:.1f}" height="{size:.1f}" fill="{fill}"/>'
    return out


def books(titles):
    out, x = f'<path d="M{LEFT} 162H187" stroke="{INK}" stroke-width="3"/>', LEFT + 6
    for i, title in enumerate(titles[:4]):
        size = min(11, 98 / width(BOLD, title, 1))
        high = max(84, width(BOLD, title, size) + 10)
        back, front = (INK, "#fff") if i % 2 else ("#fff", INK)
        out += f'<rect x="{x}" y="{160 - high:.1f}" width="34" height="{high:.1f}" fill="{back}"/>'
        out += draw(BOLD, title, 0, 0, size, front, f'transform="translate({x + 20.5} 154) rotate(-90)"')
        x += 38
    return out


def lines(rows):
    out, y = "", 78
    for row in rows[:5]:
        out += draw(MONO, fit(MONO, row, 12.5), LEFT, y, 12.5, SOFT if row.startswith(">") else INK)
        y += 20
    return out


def nice_title(name):
    name = re.sub(r"-(python|py|app)$", "", name).replace("-", " ").replace("_", " ")
    capitals = {"ai", "api", "ats", "cv", "cli", "csv", "sql", "pdf", "ui", "ml", "llm", "nlp"}
    words = [w.upper() if w.lower() in capitals else w for w in name.split()]
    return " ".join([words[0][:1].upper() + words[0][1:]] + words[1:])


def nice_text(text):
    text = re.sub(r"my \w+ (python )?(learning )?project[.:!]?\s*", "", text or "", flags=re.I)
    return re.split(r"(?<=[.!?])\s", text.strip())[0].rstrip(".") or "New project"


def card(repo, settings, first, fetch):
    name = repo["name"]
    title = settings.get("title") or nice_title(name)
    text = settings.get("text") or nice_text(repo.get("description"))
    if settings.get("bars"):
        picture = bars(settings["bars"])
    elif settings.get("books"):
        picture = books(settings["books"])
    else:
        rows = settings.get("lines")
        if not rows:
            files = fetch(f"/repos/{USER}/{name}/contents/")
            rows = [f["name"] + ("/" if f["type"] == "dir" else "") for f in files if f["name"] != "README.md" and not f["name"].startswith(".")]
        picture = lines(rows)
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="{escape(title)}"><rect width="{W}" height="{H}" fill="{BLUE}"/>'
    if not first:
        svg += f'<path d="M.5 18V{H - 18}" stroke="#fff"/>'
    size = min(17, 17 * ROOM / width(BOLD, title, 17))
    svg += draw(BOLD, fit(BOLD, title, max(size, 13)), LEFT, 38, max(size, 13), INK) + picture
    for i, row in enumerate(wrap(text)):
        svg += draw(TEXT, row, LEFT, 192 + i * 17, 12.5, INK)
    (ROOT / "badges" / f"card-{name}.svg").write_text(svg + "</svg>", "utf-8")
    return f'<a href="{repo["html_url"]}"><img src="badges/card-{name}.svg" width="{W}" alt="{escape(title)}: {escape(text)}"></a>'


def build(fetch=get):
    config = json.loads((ROOT / "projects.json").read_text("utf-8"))
    pinned, hidden, cards = config["always_on_top"], set(config["never_show"]) | {USER}, config["cards"]
    repos = [r for r in fetch(f"/users/{USER}/repos?per_page=100&sort=created")
             if r["name"] not in hidden and r["size"] and not (r["fork"] or r["archived"] or r["private"])]
    if not repos:
        raise SystemExit("No projects found, README left as it is")
    repos.sort(key=lambda r: r["created_at"], reverse=True)
    repos.sort(key=lambda r: pinned.index(r["name"]) if r["name"] in pinned else len(pinned))
    (ROOT / "badges").mkdir(exist_ok=True)
    for old in (ROOT / "badges").glob("card-*.svg"):
        old.unlink()
    top, rest = repos[:4], repos[4:]
    block = "".join(card(r, cards.get(r["name"], {}), i == 0, fetch) for i, r in enumerate(top)) + "\n"
    if rest:
        rows = []
        for repo in rest:
            settings = cards.get(repo["name"], {})
            title = settings.get("title") or nice_title(repo["name"])
            text = settings.get("text") or nice_text(repo.get("description"))
            rows.append(f'- [**{title}**]({repo["html_url"]}): {text[:1].lower() + text[1:]}')
        block += "\n<details>\n<summary>More projects</summary>\n\n" + "\n".join(rows) + "\n\n</details>\n"
    readme = ROOT / "README.md"
    new, count = re.subn(r"(<!-- projects:start -->\n).*?(<!-- projects:end -->)", lambda m: f"{m[1]}\n{block}\n{m[2]}", readme.read_text("utf-8"), flags=re.S)
    if count != 1:
        raise SystemExit("Project markers not found in README.md")
    readme.write_text(new, "utf-8")


if __name__ == "__main__":
    build()
