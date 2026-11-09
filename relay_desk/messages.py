"""Client messages, read from the order's own platform folder (Upwork/ or Fiverr/: Musteri_Mesajlari.md M1–M10, the
offers, the decline) and filled for the order."""
import re

from . import config

# Placeholders that are instructions *to the client*, never filled.
LITERAL = {"<the line above>", "<your domain>", "<that domain>"}


def _blocks(text: str):
    """Fenced blocks in a Markdown text, in order."""
    return re.findall(r"```[a-z]*\n(.*?)```", text, re.S)


def library(platform: str) -> dict:
    """{'M1': text, ...} from the platform's Musteri_Mesajlari.md: each section's first fenced block."""
    text = config.messages_file(platform).read_text(encoding="utf-8")
    out = {}
    for m in re.finditer(r"^## (M\d+)\.[^\n]*\n(.*?)(?=^## M\d+\.|\Z)", text, re.S | re.M):
        blocks = _blocks(m.group(2))
        if blocks:
            out[m.group(1)] = blocks[0].rstrip()
    return out


def first_block(path) -> str:
    blocks = _blocks(path.read_text(encoding="utf-8"))
    return blocks[0].rstrip() if blocks else ""


def block_after(path, heading: str) -> str:
    """The first fenced block after a heading (a line starting with `heading`)."""
    text = path.read_text(encoding="utf-8")
    i = text.find(heading)
    blocks = _blocks(text[i:]) if i >= 0 else []
    return blocks[0].rstrip() if blocks else ""


def fill(text: str, values: dict):
    """Replace <placeholders> (case-insensitive keys); returns (text, [placeholders left])."""
    for key, val in values.items():
        if val:
            text = re.sub(re.escape(key), lambda _m, v=str(val): v, text, flags=re.I)
    left = sorted({p for p in re.findall(r"<[^<>\n]{1,60}>", text)} - LITERAL)
    return text, left


def values(order) -> dict:
    """Every placeholder an order can fill."""
    ip = order.get("server_ip")
    return {
        "<name>": order.get("client"),
        "<SENİN ~/.ssh/id_ed25519.pub İÇERİĞİN>": config.pubkey(),
        "<smtp host>": order.smtp_host,
        "<smtp.yourcompany.com>": order.smtp_host,  # how M4 writes it
        "<IP>": ip,
        "<public IP>": ip,
        "<domain>": order.domains[0] if order.domains else "",
        "<relay domain>": order.get("zone"),
        "<user>": order.get("ssh_user"),
        "<VPN_IP>": order.get("vpn_ip"),
        "<VPN IP>": order.get("vpn_ip"),
        "<VPN_CIDR>": order.get("vpn_cidr"),
        "<VPN CIDR>": order.get("vpn_cidr"),
        "<anahtar yorumu>": (config.pubkey().split() + ["", "", ""])[2],
    }


def render(msg_id: str, order, extra: dict = None):
    text = library(order.get("platform"))[msg_id]
    if msg_id == "M8":
        start, end = text.find("• Admin panel:"), text.find("• Checks passed")
        if order.mode == "vpn":
            panel = f"• Admin panel: https://web-panel.{order.smtp_host} on the VPN\n"
        else:
            panel = (f"• Admin panel: ssh -L 5000:127.0.0.1:5000 {order.get('ssh_user')}@{order.get('server_ip')}, "
                     "then open\n  http://127.0.0.1:5000\n")
        text = text[:start] + panel + text[end:]
    v = values(order)
    v.update(extra or {})
    return fill(text, v)


def support_line(platform: str) -> str:
    """The runbook's support sentence, in the platform's own words."""
    return block_after(config.messages_file(platform), "## Runbook support line")
