"""Orders on disk: ~/TurnkeyFlows/orders/<slug>/order.json, secrets.json (0600), log.txt, handoff/, delivery/."""
import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path

from . import config

STEPS = ("screen", "check", "build", "handover", "aftercare")
STEP_TITLES = {
    "screen": "Screen the order",
    "check": "Check the server",
    "build": "Build the relay",
    "handover": "Hand over",
    "aftercare": "Aftercare",
}
TIERS = {
    "fiverr": {"basic": 90, "standard": 180, "premium": 350},
    "upwork": {"basic": 120, "standard": 220, "premium": 380},
}

FIELDS = {
    # name: (label, default)
    "platform": ("Platform", "upwork"),
    "tier": ("Package", "standard"),
    "client": ("Client's first name", ""),
    "company": ("Company", ""),
    "provider": ("Hosting provider (and plan)", ""),
    "port25_answer": ("Outbound port 25 open? (the client's answer)", "unknown"),
    "rdns_answer": ("Can the client set reverse DNS?", "unknown"),
    "zone": ("Relay domain on Cloudflare (relay = smtp.<this>)", ""),
    "domains": ("Sending domains (comma-separated)", ""),
    "app_name": ("Application name (for the SMTP login)", "app"),
    "use_case": ("What will the server send?", ""),
    "list_source": ("Where do recipients come from (opt-in)?", ""),
    "volume_w1": ("Emails/day, week 1", ""),
    "volume_w4": ("Emails/day, week 4", ""),
    "volume_m3": ("Emails/day, month 3", ""),
    "owns_domain": ("Client owns the sending domain and its DNS?", "yes"),
    "history": ("Bulk-mail history of the domain/IP", ""),
    "server_ip": ("Server's public IPv4", ""),
    "ssh_user": ("SSH user", "root"),
    "ssh_port": ("SSH port", "22"),
    "ssh_allow": ("Who may reach SSH (CIDR or 'any')", "any"),
    "vpn_ip": ("VPN IP on the server (Premium)", ""),
    "vpn_cidr": ("VPN subnet (Premium)", ""),
    "admin_email": ("Panel login e-mail (blank: postmaster@zone)", ""),
    "test_to": ("Your test inbox (for the live test mail)", ""),
    "dmarc_rua": ("DMARC report address (the client's mailbox for aggregate reports)", ""),
    "mailtester_score": ("Mail-Tester score at handover (e.g. 10)", ""),
    "lab": ("Lab mode (test VM: self-signed, no DNS)", "no"),
}


def now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def slugify(text: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return s[:40] or "order"


class Order:
    def __init__(self, slug: str, data: dict):
        self.slug = slug
        self.data = data

    # -- paths
    @property
    def dir(self) -> Path:
        return config.ORDERS / self.slug

    def path(self, *parts) -> Path:
        return self.dir.joinpath(*parts)

    # -- fields
    def get(self, key, default=""):
        v = self.data.get(key)
        return default if v in (None, "") else v

    def __getitem__(self, key):
        return self.get(key)

    @property
    def domains(self):
        return [d.strip().lower() for d in str(self.get("domains")).split(",") if d.strip()]

    @property
    def mode(self) -> str:
        return "vpn" if self.get("tier") == "premium" else "tunnel"

    @property
    def smtp_host(self) -> str:
        return f"smtp.{self.get('zone')}" if self.get("zone") else ""

    @property
    def price(self) -> int:
        return TIERS.get(self.get("platform"), {}).get(self.get("tier"), 0)

    @property
    def title(self) -> str:
        return self.get("company") or self.get("client") or self.slug

    @property
    def lab(self) -> bool:
        return str(self.get("lab")).lower() in ("yes", "true", "1")

    # -- step state
    def step(self, name) -> dict:
        return self.data.setdefault("steps", {}).setdefault(name, {"state": "todo"})

    def set_step(self, name, state, note=""):
        self.data.setdefault("steps", {})[name] = {"state": state, "at": now(), "note": note}

    @property
    def current_step(self) -> str:
        for s in STEPS:
            if self.step(s)["state"] != "done":
                return s
        return "aftercare"

    # -- persistence
    def save(self):
        self.dir.mkdir(parents=True, exist_ok=True)
        if os.name != "nt":
            os.chmod(self.dir, 0o700)
        # sync: the newer copy of an order wins (microseconds: two saves in one second still order correctly)
        self.data["updated"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")
        tmp = self.path("order.json.tmp")
        tmp.write_text(json.dumps(self.data, indent=2, ensure_ascii=False), encoding="utf-8")
        tmp.replace(self.path("order.json"))

    def secrets(self) -> dict:
        p = self.path("secrets.json")
        return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}

    def set_secret(self, key, value):
        s = self.secrets()
        if value:
            s[key] = value
        else:
            s.pop(key, None)
        self.dir.mkdir(parents=True, exist_ok=True)
        p = self.path("secrets.json")
        p.write_text(json.dumps(s), encoding="utf-8")
        from .system import lock_down
        lock_down(p)

    def log(self, line: str):
        self.dir.mkdir(parents=True, exist_ok=True)
        p = self.path("log.txt")
        if not p.exists():
            p.touch(mode=0o600)
        with p.open("a", encoding="utf-8") as f:
            f.write(line.rstrip("\n") + "\n")


def new_order(fields: dict) -> Order:
    data = {k: fields.get(k, d) for k, (_, d) in FIELDS.items()}
    data["created"] = now()
    base = slugify(f"{data.get('company') or data.get('client') or 'order'}-{data['platform']}")
    slug, n = base, 2
    while (config.ORDERS / slug).exists():
        slug, n = f"{base}-{n}", n + 1
    o = Order(slug, data)
    o.save()
    return o


def load(slug: str) -> Order:
    return Order(slug, json.loads((config.ORDERS / slug / "order.json").read_text(encoding="utf-8")))


def all_orders():
    if not config.ORDERS.exists():
        return []
    out = [load(p.name) for p in config.ORDERS.iterdir() if (p / "order.json").exists()]
    return sorted(out, key=lambda o: o.get("created"), reverse=True)
