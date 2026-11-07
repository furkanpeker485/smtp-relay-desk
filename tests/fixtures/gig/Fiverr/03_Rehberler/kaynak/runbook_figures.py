"""The runbook's diagrams, filled with the client's own values and placed in the page (Python 3 standard library only).

A runbook line like  ![How your mail travels](kaynak/runbook-figures/mail-flow.svg)  becomes a figure: the SVG with
{{smtp host}}, {{public IP}}, {{first domain}} and the rest filled from the finished runbook itself, and the alt text
as its caption. Relay Desk calls inline(); by hand, runbook-pdf.sh runs this file before pandoc:

    python3 runbook_figures.py runbook.md runbook.figures.md
"""
import html
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent / "runbook-figures"
FIGURE = re.compile(r"^!\[([^\]]*)\]\((?:[^)\s]*/)?runbook-figures/([a-z0-9-]+)\.svg\)[ \t]*$", re.M)
SLOT = re.compile(r"\{\{([^{}]+)\}\}")


def values(md: str) -> dict:
    """What the diagrams need, read from the finished runbook (absent → the slot stays, and left() names it)."""
    v = {}

    def grab(key, pattern):
        m = re.search(pattern, md, re.M)
        if m:
            v[key] = m.group(1).strip()

    grab("company", r"^# SMTP Relay Runbook — (.+)$")
    grab("smtp host", r"Server `([^`<>]+)`")
    grab("public IP", r"^\| Server \| `[^`]+` \(`([^`<>]+)`\)")
    grab("user", r"ssh -L 5000:127\.0\.0\.1:5000 ([^@\s<>]+)@")
    grab("admin e-mail", r"(?:Log in with|Login:) `([^`<>]+)`")
    grab("VPN IP", r"listens only on `([^`<>:]+):443`")
    grab("VPN CIDR", r"^\| Admin panel \| `([^`<>]+)` \|")
    if "smtp host" in v and "." in v["smtp host"]:
        v["relay domain"] = v["smtp host"].split(".", 1)[1]
    head = md.find("| Domain | Username |")
    if head >= 0:
        for line in md[head:].splitlines()[2:]:
            m = re.match(r"\| ([a-z0-9.-]+\.[a-z]{2,}) \|", line)
            if not m:
                break
            v.setdefault("first domain", m.group(1))
    return v


def svg(name: str, vals: dict) -> tuple:
    """(the filled SVG, [slots left empty])."""
    style = (HERE / "_style.svg.part").read_text(encoding="utf-8")
    text = (HERE / f"{name}.svg").read_text(encoding="utf-8").replace("<!--STYLE-->", style)
    left = sorted({s for s in SLOT.findall(text) if not vals.get(s)})
    text = SLOT.sub(lambda m: html.escape(vals[m.group(1)]) if vals.get(m.group(1)) else f"&lt;{m.group(1)}&gt;", text)
    return "".join(line.strip() for line in text.splitlines()), left  # one line: Markdown keeps it a raw HTML block


def inline(md: str) -> tuple:
    """(the runbook with each diagram in place, [slots left empty, as <name>])."""
    vals, left = values(md), set()

    def put(m):
        body, missing = svg(m.group(2), vals)
        left.update(f"<{s}>" for s in missing)
        return f'<figure class="rb-fig">{body}<figcaption>{html.escape(m.group(1))}</figcaption></figure>'
    return FIGURE.sub(put, md), sorted(left)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("usage: runbook_figures.py <runbook.md> <out.md>")
    out, missing = inline(Path(sys.argv[1]).read_text(encoding="utf-8"))
    Path(sys.argv[2]).write_text(out, encoding="utf-8")
    if missing:
        print("Diagrams still show: " + ", ".join(missing) + " (fill them in the runbook)", file=sys.stderr)
