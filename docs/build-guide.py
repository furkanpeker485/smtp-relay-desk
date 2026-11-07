"""docs/guide.md → docs/Relay-Desk-Guide.pdf (Chrome, Chromium or Edge). Remake the pictures first with docs/screens.py."""
import html
import sys
from pathlib import Path

import markdown

DOCS = Path(__file__).resolve().parent
sys.path.insert(0, str(DOCS.parent))
from relay_desk import system  # noqa: E402

md = (DOCS / "guide.md").read_text(encoding="utf-8")
body = markdown.markdown(md, extensions=["tables", "fenced_code"])
page = DOCS / "guide.html"
page.write_text(f"<!doctype html><html lang='en'><head><meta charset='utf-8'><title>Relay Desk guide</title>"
                f"<style>{(DOCS / 'guide.css').read_text(encoding='utf-8')}</style></head><body>{body}</body></html>",
                encoding="utf-8")
try:
    ok, out = system.html_to_pdf(page, DOCS / "Relay-Desk-Guide.pdf")
finally:
    page.unlink(missing_ok=True)
print("✓ docs/Relay-Desk-Guide.pdf" if ok else f"✗ {out}")
sys.exit(0 if ok else 1)
