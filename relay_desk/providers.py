"""The hosting providers' port-25 and rDNS facts, read from Tools/hosting_port25_matrisi.md (the one source)."""
import re

from . import config

ALIASES = {
    "Hetzner Cloud": ("hetzner",),
    "DigitalOcean": ("digitalocean", "digital ocean", "droplet"),
    "Vultr": ("vultr",),
    "Linode (Akamai)": ("linode", "akamai"),
    "AWS EC2": ("aws", "amazon", "ec2", "lightsail"),
    "Google Cloud": ("google cloud", "gcp", "compute engine"),
    "Microsoft Azure": ("azure", "microsoft"),
    "Scaleway": ("scaleway",),
    "OVHcloud": ("ovh",),
    "Contabo": ("contabo",),
}


def table(text: str = None) -> dict:
    """{provider: {port25, unblock, rdns, check, verified}} from the matrix's Markdown table."""
    text = text if text is not None else config.MATRIX.read_text(encoding="utf-8")
    rows, header = {}, None
    for line in text.splitlines():
        if not line.startswith("| "):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if header is None:
            if cells and cells[0].startswith("Sağlayıcı"):
                header = cells
            continue
        if set(line) <= set("|-: "):
            continue
        if len(cells) >= 6:
            rows[cells[0]] = dict(port25=cells[1], unblock=cells[2], rdns=cells[3], check=cells[4], verified=cells[5])
    return rows


def lookup(provider: str, rows: dict = None):
    """(name, facts, status) for the client's answer; status: open | blocked | never | unknown."""
    rows = rows if rows is not None else table()
    p = (provider or "").lower()
    for name, keys in ALIASES.items():
        if name in rows and any(k in p for k in keys):
            facts = rows[name]
            t, u = facts["port25"].lower().lstrip("*"), facts["unblock"].lower()
            # the cell's opening words decide ("Kapalı (25 ve 465; 587 açık)" is blocked, not open)
            if t.startswith(("açık", "genelde açık")):
                status = "open"
            elif "her zaman" in t or u.startswith("açılmaz"):
                status = "never"
            else:
                status = "blocked"
            return name, facts, status
    return None, None, "unknown"
