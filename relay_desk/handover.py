"""Step 4, Hand over: the runbook, warm-up plan and delivery note filled from the order and the server's own report,
PDFs made with Chrome and the runbook's own stylesheet, and one zip to upload."""
import re
import textwrap
import zipfile
from datetime import datetime, timedelta, timezone

from . import config, messages

TIER_RANK = {"basic": 1, "standard": 2, "premium": 3}
TAG_RANK = {"Basic": 1, "Standard": 2, "Premium": 3}


def _strip_comment(text: str) -> str:
    return re.sub(r"\A<!--.*?-->\s*", "", text, flags=re.S)


def _keep_sections(text: str, tier: str) -> str:
    """Keep each '## n. Title [Tier]' section the package includes; drop the tags."""
    rank = TIER_RANK.get(tier, 1)
    parts = re.split(r"(?m)^(?=## )", text)
    out = []
    for part in parts:
        m = re.match(r"## [^\n]*\[(Basic|Standard|Premium)\]", part)
        if m and TAG_RANK[m.group(1)] > rank:
            continue
        out.append(re.sub(r" \[(Basic|Standard|Premium)\]", "", part, count=1))
    return "".join(out)


def _mode_block(text: str, mode: str) -> str:
    keep, drop = ("TUNNEL", "VPN") if mode == "tunnel" else ("VPN", "TUNNEL")
    text = re.sub(rf"<{drop}>.*?</{drop}>\n?", "", text, flags=re.S)
    text = re.sub(rf"<{keep}>( \[Premium\])?\n", "", text)
    return text.replace(f"</{keep}>\n", "")


def relay_dns_block(report: str) -> str:
    m = re.search(r"## Relay DNS records\s*\n(.*?)(?=\n## |\Z)", report, re.S)
    if not m:
        return ""
    body = m.group(1).strip("\n")
    code = re.search(r"```[a-z]*\n(.*?)```", body, re.S)
    return textwrap.dedent(code.group(1) if code else body).strip("\n")


def runbook(order, report: str = "", postal_version: str = "", creds: dict = None) -> tuple:
    """The customer's runbook as Markdown; returns (text, [placeholders left for you])."""
    creds = creds or {}
    t = _strip_comment(config.RUNBOOK.read_text(encoding="utf-8"))
    t = _keep_sections(t, order.get("tier"))
    t = _mode_block(t, order.mode)
    host, ip, mode = order.smtp_host, order.get("server_ip"), order.mode
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    t = t.replace("Prepared <date>", f"Prepared {today}")
    t = t.replace("<SSH tunnel | VPN>", "VPN" if mode == "vpn" else "SSH tunnel")
    t = t.replace("<tunnel: only through an SSH tunnel — see §3> <vpn: https://web-panel.<smtp host>, VPN only>",
                  f"https://web-panel.{host}, VPN only" if mode == "vpn" else "only through an SSH tunnel — see §3")
    t = t.replace("<6|7>", "7" if mode == "vpn" else "6")
    allow = order.get("ssh_allow", "any")
    t = t.replace("<restricted to …>", "" if allow == "any" else f", restricted to {allow}")
    t = t.replace("<paste the \"Relay DNS records\" block from server-report.md>", relay_dns_block(report) or
                  "<paste the \"Relay DNS records\" block from server-report.md>")
    # one row per onboarded domain
    app = order.get("app_name", "app")
    rows = []
    for line in t.splitlines(keepends=True):
        if line.startswith("| <domain> |"):
            for d in order.domains:
                user = creds.get(d, f"<org>/{app}")
                r = line.replace("<domain>", d).replace("`<org>/<app>`", f"`{user}`")
                r = r.replace("<x>", str(order.get("mailtester_score") or "<x>"))
                rows.append(r)
        else:
            rows.append(line)
    t = "".join(rows)
    t = t.replace("<screenshots>", "Full-header screenshots and the Mail-Tester report are attached.")
    t = t.replace("message me on Fiverr.", "message me on Upwork." if order.get("platform") == "upwork" else
                  "message me on Fiverr.")
    t = t.replace("`<domain>_<app>.md`", "`<domain>_" + app + ".md`")
    fill = {
        "<Company>": order.get("company") or order.get("client"),
        "<smtp host>": host, "<public IP>": ip, "<company domain>": order.get("zone"),
        "<relay domain>": order.get("zone"), "<version>": postal_version, "<user>": order.get("ssh_user"),
        "<admin e-mail>": order.get("admin_email") or f"postmaster@{order.get('zone')}",
        "<VPN IP>": order.get("vpn_ip"), "<VPN CIDR>": order.get("vpn_cidr"),
        "<public IP or internal IP>": ip, "<app subnets>": "your application servers",
        "<org>/<app>": f"<org>/{app}",
    }
    for k, v in fill.items():
        if v:
            t = t.replace(k, str(v))
    # placeholders that stay on purpose: the client's own values in example commands
    keep = {"<date>", "<db file>", "<subnet>", "<name>", "<domain>", "<org>"}
    left = set(re.findall(r"<[^<>\n]{1,60}>", t)) - keep
    t, fig_left = figures(t)  # after the check above: the diagrams are SVG, full of <tags>
    return t, sorted(left | set(fig_left))


def figures(text: str) -> tuple:
    """The runbook's diagrams filled with this client's values (the gig repo's runbook_figures.py); a gig checkout
    without it leaves the text as it is."""
    if not config.RUNBOOK_FIGURES.exists():
        return text, []
    import importlib.util
    spec = importlib.util.spec_from_file_location("runbook_figures", config.RUNBOOK_FIGURES)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.inline(text)


def warmup(order) -> tuple:
    t = config.WARMUP.read_text(encoding="utf-8")
    t = re.sub(r"\A<!--.*?-->\s*", "", t, flags=re.S)
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    target = order.get("volume_m3") or "<N>"
    v = {"<company>": order.get("company") or order.get("client"), "<date>": today,
         "<company domain>": order.get("zone"), "<public IP>": order.get("server_ip"), "<N>": target,
         "<domain>": ", ".join(order.domains), "<rua address>": order.get("dmarc_rua")}
    return messages.fill(t, v)


def delivery_note(order, checks: str, postal_version: str) -> tuple:
    if order.get("platform") == "upwork":
        t = re.sub(r"\A<!--.*?-->\s*", "", config.UPWORK_NOTE.read_text(encoding="utf-8"), flags=re.S)
        end = (datetime.now(timezone.utc) + timedelta(days=14)).strftime("%Y-%m-%d")
        n = checks.split("/")[0] if checks else "<N>"
        v = {"<Name>": order.get("client"), "<company domain>": order.get("zone"), "<public IP>": order.get("server_ip"),
             "<version>": postal_version, "<domains>": ", ".join(order.domains),
             "<N>/<N>": checks or "<N>/<N>", "<score>": order.get("mailtester_score"),
             "<date + 14 days>": end, "<test inbox, e.g. a Gmail address>": order.get("test_to"),
             "<rua address>": order.get("dmarc_rua")}
        return messages.fill(t, v)
    return messages.render("M8", order, {"<X/Y>": checks})


def pdf(md_path):
    """Markdown → HTML (the runbook's own stylesheet) → PDF with Chrome or Edge; returns (ok, output)."""
    import html as _html

    import markdown

    from . import system
    text = md_path.read_text(encoding="utf-8")
    body = markdown.markdown(text, extensions=["tables", "fenced_code"])
    title = next((l[2:] for l in text.splitlines() if l.startswith("# ")), "Runbook")
    css = config.RUNBOOK_CSS.read_text(encoding="utf-8") if config.RUNBOOK_CSS.exists() else ""
    page = md_path.with_suffix(".html")
    page.write_text(f"<!doctype html><html><head><meta charset='utf-8'><title>{_html.escape(title)}</title>"
                    f"<style>{css}</style></head><body>{body}</body></html>", encoding="utf-8")
    try:
        return system.html_to_pdf(page, md_path.with_suffix(".pdf"))
    finally:
        page.unlink(missing_ok=True)


def bundle(order, files) -> "Path":
    out = order.path("delivery", f"{order.slug}-smtp-relay.zip")
    out.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for f in files:
            if f.exists():
                z.write(f, f.name)
    return out
