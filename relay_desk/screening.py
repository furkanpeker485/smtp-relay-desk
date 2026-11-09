"""Step 1, Screen the order: the plan's vetting rules (Upwork PDF §6), the port-25 / rDNS facts (§3), and where each
domain's DNS lives. Returns a verdict, findings, and the messages to send."""
import json
import re
import urllib.parse
import urllib.request

from . import messages, providers

RED_FLAGS = [
    (r"\b(purchas\w*|bought|buy(ing)?|rent(ed|ing)?|scrap(ed|ing|e)|harvest\w*)\b.{0,30}\b(list|leads?|contacts?|emails?)\b",
     "Purchased, rented or scraped recipient lists"),
    (r"\b(lead|email|contact)s? lists? (we|i) (bought|purchased|rented)\b", "Purchased, rented or scraped recipient lists"),
    (r"\b(bypass|avoid|evade|get (past|around))\b.{0,25}\b(spam|filters?|detection|blocks?)\b",
     "\"Bypass spam filters\" / \"avoid detection\" language"),
    (r"\b(crypto\w*|bitcoin|nft|giveaway|airdrop|affiliate)\b", "Crypto, giveaway or affiliate-blast content"),
]

REQUIRED = ("client", "provider", "zone", "domains", "use_case", "list_source", "volume_w1", "volume_m3", "owns_domain")


def _int(v):
    try:
        return int(str(v).replace(",", "").replace(".", "").strip() or 0)
    except ValueError:
        return 0


def _doh(name: str, rtype: str):
    q = urllib.parse.urlencode({"name": name, "type": rtype})
    req = urllib.request.Request(f"https://cloudflare-dns.com/dns-query?{q}", headers={"accept": "application/dns-json"})
    with urllib.request.urlopen(req, timeout=8) as r:
        return json.loads(r.read().decode())


def ns(domain: str):
    """The nameservers of the zone the domain is in (a subdomain asks its parent zone), over HTTPS; None offline."""
    try:
        d = _doh(domain, "NS")
        servers = [a["data"].rstrip(".").lower() for a in d.get("Answer", []) if a.get("type") == 2]
        if not servers:
            zone = next((a["name"].rstrip(".") for a in d.get("Authority", []) if a.get("type") == 6), "")
            if zone and zone != domain:
                d = _doh(zone, "NS")
                servers = [a["data"].rstrip(".").lower() for a in d.get("Answer", []) if a.get("type") == 2]
        return servers
    except (OSError, ValueError):
        return None


def on_cloudflare(domain: str):
    servers = ns(domain)
    if servers is None:
        return None
    return any(s.endswith(".ns.cloudflare.com") for s in servers)


class Result:
    def __init__(self):
        self.verdict = "go"  # go | ask | decline
        self.findings = []  # (level, text): ok | warn | stop
        self.messages = []  # (title, text)

    def add(self, level, text):
        self.findings.append((level, text))
        if level == "stop":
            self.verdict = "decline"
        elif level == "warn" and self.verdict == "go":
            self.verdict = "ask"


def screen(order, lookup_dns=True) -> Result:
    r = Result()
    lookup_dns = lookup_dns and not order.lab  # a lab order's domains aren't real
    missing = [k for k in REQUIRED if not order.get(k)]
    if missing:
        r.add("warn", "Missing answers: " + ", ".join(missing))

    # -- vetting (PDF §6)
    text = " ".join(str(order.get(k)) for k in ("use_case", "list_source", "history")).lower()
    for pattern, flag in RED_FLAGS:
        if re.search(pattern, text):
            r.add("stop", f"Red flag: {flag}. Decline the order.")
    if str(order.get("owns_domain")).lower() in ("no", "false", "0"):
        r.add("stop", "Red flag: the client will not own the sending domain or its DNS. Decline the order.")
    w1, m3 = _int(order.get("volume_w1")), _int(order.get("volume_m3"))
    if m3 > 100_000 or (w1 and m3 > 50 * w1):
        r.add("warn", f"Volume far beyond a normal ramp ({w1}/day → {m3}/day). Require a written use case before starting.")
    elif w1 > 2_000:
        r.add("warn", f"{w1}/day in week 1 is too much for a fresh IP: the warm-up schedule must cap it.")
    if r.verdict != "decline" and not missing:
        r.add("ok", "Screening questions answered; no red flags.")

    # -- port 25 and rDNS (PDF §3)
    name, facts, status = providers.lookup(order.get("provider"))
    answer = str(order.get("port25_answer")).lower()
    if status == "never":
        r.add("stop", f"{name}: outbound port 25 is never opened. Offer the two routes (another provider, or a "
                      "transactional SMTP service) before payment.")
    elif status == "blocked" and answer != "yes":
        r.add("warn", f"{name}: port 25 blocked by default — unblock: {facts['unblock']}. The client opens a ticket (M3).")
    elif status == "open":
        r.add("ok", f"{name}: outbound port 25 usually open.")
    elif status == "unknown":
        r.add("warn", f"Provider '{order.get('provider') or '?'}' isn't in the port-25 matrix: check its policy (and "
                      "add a row to Tools/hosting_port25_matrisi.md).")
    if facts:
        r.add("ok", f"rDNS at {name}: {facts['rdns']}" + ("" if facts.get("verified") else "  (matrix row not verified yet)"))
    if str(order.get("rdns_answer")).lower() in ("no", "unknown", ""):
        r.add("warn", "The client hasn't confirmed they can set reverse DNS: send M4 with the exact line once the IP is known.")

    # -- DNS homes
    if lookup_dns and order.get("zone"):
        cf = on_cloudflare(order.get("zone"))
        if cf is False:
            r.add("warn", f"Relay domain {order.get('zone')} isn't on Cloudflare: send M7.")
        elif cf:
            r.add("ok", f"Relay domain {order.get('zone')} is on Cloudflare.")
    if lookup_dns:
        for d in order.domains:
            cf = on_cloudflare(d)
            if cf is False:
                r.add("ok", f"{d} isn't on Cloudflare: its 4 records go to their DNS team after onboarding (M6).")
            elif cf:
                r.add("ok", f"{d} is on Cloudflare: its records are added automatically.")

    # -- messages
    if r.verdict == "decline":
        r.messages.append(("Decline (polite)", messages.block_after(*messages.config.decline(order.get("platform")))))
    else:
        welcome, _ = messages.render("M1", order)
        r.messages.append(("M1 · Welcome and what I need", welcome))
        r.messages.append(("M2 · Cloudflare API token", messages.render("M2", order)[0]))
        if order.mode == "vpn" and order.get("vpn_cidr"):
            r.messages.append(("M5 · VPN rule for their network team", messages.render("M5", order)[0]))
        if any(f.startswith(f"Relay domain") and "M7" in f for _, f in r.findings):
            r.messages.append(("M7 · A small domain for the relay", messages.render("M7", order)[0]))
    return r
