"""The five steps. Each takes an order and a log callback, saves its state, findings and ready-to-send messages on the
order, and returns them. States: done | waiting (the client must act) | blocked (decline or fix) | failed."""
import platform
import re
from datetime import datetime, timedelta, timezone

from . import config, handover, messages, screening, store, system
from .remote import Remote, exports


def _finish(order, step, state, findings, msgs, note=""):
    order.set_step(step, state, note)
    order.data.setdefault("results", {})[step] = {"findings": findings, "messages": msgs}
    order.save()
    return {"state": state, "findings": findings, "messages": msgs}


def _remote(order):
    from .system import ensure_ssh_key
    ensure_ssh_key()  # made once if this laptop has none; synced, encrypted, to your other laptops
    if not order.get("server_ip"):
        raise ValueError("The server's IP isn't in the order yet (Edit order).")
    return Remote(order.get("server_ip"), order.get("ssh_user", "root"), order.get("ssh_port", "22"))


# --------------------------------------------------------------------------------------------- 1. screen
def screen(order, log=print):
    r = screening.screen(order)
    for level, text in r.findings:
        log(f"{'✓' if level == 'ok' else '!' if level == 'warn' else '✗'} {text}")
    state = {"go": "done", "ask": "waiting", "decline": "blocked"}[r.verdict]
    return _finish(order, "screen", state, r.findings, r.messages, r.verdict)


# --------------------------------------------------------------------------------------------- 2. check
CHECK_SCRIPT = r"""
. /etc/os-release
echo "OS=$ID $VERSION_ID"
echo "ARCH=$(uname -m)"
echo "RAM_MB=$(free -m | awk '/^Mem:/{print $2}')"
echo "DISK_GB=$(df -BG --output=avail / | tail -1 | tr -dc 0-9)"
ip4=$(curl -4 -s --max-time 8 https://ifconfig.me || true); echo "EGRESS=$ip4"
if timeout 8 bash -c '</dev/tcp/gmail-smtp-in.l.google.com/25' 2>/dev/null; then echo PORT25=open; else echo PORT25=blocked; fi
ptr=$(getent hosts "$ip4" | awk '{print $2}' | head -1); echo "PTR=$ptr"
if [ -d /opt/smtp-relay ]; then echo STATE=installed; else echo STATE=clean; fi
echo "DONE=1"
"""


def check(order, log=print):
    rem = _remote(order)
    log(f"→ ssh {rem.user}@{rem.host} (as root{'' if rem.user == 'root' else ' via sudo'})")
    rc, out = rem.run(CHECK_SCRIPT)
    facts = dict(l.split("=", 1) for l in out.splitlines() if "=" in l and l.split("=", 1)[0].isupper())
    findings, msgs = [], []
    if facts.get("DONE") != "1":
        hint = "add my SSH key (M1)" if "Permission denied" in out else (
            "passwordless sudo, or log in as root" if "sudo" in out else "check the IP and that SSH is reachable")
        findings.append(("stop", f"Couldn't run the checks on the server: {hint}."))
        log(out[-400:])
        return _finish(order, "check", "blocked", findings, msgs)
    ok = lambda c, good, bad, lvl="stop": findings.append(("ok", good) if c else (lvl, bad))
    ok(facts.get("OS") == "ubuntu 24.04", f"Ubuntu 24.04", f"Server runs '{facts.get('OS')}', not Ubuntu 24.04.")
    ok(facts.get("ARCH") == "x86_64" or order.lab, "x86_64", f"Architecture {facts.get('ARCH')}: Postal needs x86_64.")
    ram, disk = int(facts.get("RAM_MB") or 0), int(facts.get("DISK_GB") or 0)
    ok(ram >= 3500, f"{ram} MB memory", f"Only {ram} MB memory (4 GB needed).", "warn")
    ok(disk >= 20, f"{disk} GB free disk", f"Only {disk} GB free disk (25 GB recommended).", "warn")
    egress = facts.get("EGRESS", "")
    ok(egress == order.get("server_ip"), f"Mail leaves from {egress}, the order's IP",
       f"Mail leaves from '{egress or '?'}', not {order.get('server_ip')}: rDNS and SPF must use the IP mail leaves from.",
       "warn")
    if facts.get("PORT25") == "open":
        findings.append(("ok", "Outbound port 25 is open"))
    elif order.lab:
        findings.append(("warn", "Outbound port 25 is blocked (lab: continuing; mail will queue)"))
    else:
        findings.append(("stop", "Outbound port 25 is blocked: the relay can't deliver. Send M3 to the client."))
        msgs.append(("M3 · Ask the hoster to open port 25", messages.render("M3", order)[0]))
    want = order.smtp_host
    if facts.get("PTR", "").rstrip(".") == want:
        findings.append(("ok", f"Reverse DNS already {want}"))
    else:
        findings.append(("warn", f"Reverse DNS is '{facts.get('PTR') or 'none'}', must be {want}: send M4 (the build can "
                                 "start; verify checks it at the end)."))
        msgs.append(("M4 · Reverse DNS line for the hoster", messages.render("M4", order, {"<IP>": egress or None})[0]))
    if facts.get("STATE") == "installed":
        findings.append(("warn", "smtp-relay is already installed: the build re-runs it (safe; keeps keys and passwords)."))
    for level, text in findings:
        log(f"{'✓' if level == 'ok' else '!' if level == 'warn' else '✗'} {text}")
    stops = [f for f in findings if f[0] == "stop"]
    state = "blocked" if stops else "done"
    return _finish(order, "check", state, findings, msgs)


# --------------------------------------------------------------------------------------------- 3. build
def _env(order):
    s = order.secrets()
    env = {
        "MODE": order.mode, "ZONE": order.get("zone"), "PUBLIC_IP": order.get("server_ip"),
        "SSH_ALLOW": order.get("ssh_allow", "any"), "VPN_IP": order.get("vpn_ip"), "VPN_CIDR": order.get("vpn_cidr"),
        "ADMIN_EMAIL": order.get("admin_email") or f"postmaster@{order.get('zone')}",
        "LE_EMAIL": order.get("admin_email") or f"postmaster@{order.get('zone')}",
        "CF_API_TOKEN": s.get("cf_api_token"), "ASSUME_YES": "1",
    }
    if order.lab:
        env.update(TLS_MODE="selfsigned", MANAGE_DNS="no", SKIP_PORT25="1", ALLOW_EMULATION="1")
    return env


def build(order, log=print):
    if not order.lab and not order.secrets().get("cf_api_token"):
        f = [("stop", "The Cloudflare API token isn't in the order yet (Edit order → token). Send M2 if they haven't.")]
        return _finish(order, "build", "blocked", f, [("M2 · Cloudflare API token", messages.render("M2", order)[0])])
    rem = _remote(order)
    log("→ copying smtp-relay to the server")
    rc, out = rem.put(config.TOOL, "/tmp/smtp-relay")
    if rc:
        return _finish(order, "build", "failed", [("stop", f"Couldn't copy the tool: {out}")], [])
    app = order.get("app_name", "app")
    org = order.get("company") or order.get("client") or "Company"
    onboard = "\n".join(
        exports({"DOMAIN": d, "ORG_NAME": org, "APP_NAME": app, "TEST_TO": order.get("test_to") or "skip",
                 "DMARC_RUA": order.get("dmarc_rua")})
        + "\nsmtp-relay onboard || echo 'ONBOARD_FAILED=" + d + "'" for d in order.domains)
    script = f"""
{exports(_env(order))}
chmod 700 /tmp/smtp-relay
/tmp/smtp-relay deploy; rc=$?
echo "DEPLOY_RC=$rc"
[ $rc -eq 0 ] || exit $rc
{onboard}
smtp-relay verify | tee /tmp/smtp-relay-verify.txt
echo "POSTAL_VERSION=$(grep -E '^POSTAL_VERSION=' /opt/smtp-relay/relay.conf | cut -d= -f2- | tr -d "'\\"")"
for f in /opt/smtp-relay/handoff/*.md; do echo "=== FILE $(basename "$f")"; cat "$f"; done
echo "=== END"
"""
    log("→ deploy, onboard each domain, verify (unattended; 15–30 min the first time)")
    collecting, files, cur = False, {}, None
    def on_line(line):
        nonlocal collecting, cur
        if line.startswith("=== FILE "):
            cur = line[9:].strip(); files[cur] = []; return
        if line == "=== END":
            cur = None; return
        if cur:
            files[cur].append(line); return
        log(line)
    rc, out = rem.run(script, on_line=on_line)
    hd = order.path("handoff"); hd.mkdir(parents=True, exist_ok=True)
    for name, lines in files.items():
        p = hd / name; p.write_text("\n".join(lines) + "\n", encoding="utf-8"); p.chmod(0o600)
    m = re.search(r"Result: (\d+)/(\d+) checks passed", out)
    ver = re.search(r"^POSTAL_VERSION=(.*)$", out, re.M)
    order.data["checks"] = f"{m.group(1)}/{m.group(2)}" if m else ""
    order.data["postal_version"] = ver.group(1) if ver else ""
    findings, msgs = [], []
    deploy_rc = re.search(r"DEPLOY_RC=(\d+)", out)
    if not deploy_rc or deploy_rc.group(1) != "0":
        why = "outbound port 25 is blocked (send M3)" if "Outbound TCP 25 is blocked" in out else "see the log"
        findings.append(("stop", f"The deploy stopped: {why}."))
        if "port 25" in why:
            msgs.append(("M3 · Ask the hoster to open port 25", messages.render("M3", order)[0]))
        return _finish(order, "build", "blocked", findings, msgs)
    for d in re.findall(r"ONBOARD_FAILED=(\S+)", out):
        findings.append(("stop", f"Onboarding {d} failed: see the log."))
    if m and m.group(1) == m.group(2):
        findings.append(("ok", f"All {m.group(2)} checks passed"))
    elif m:
        failed = re.findall(r"✗ (.*)", out)
        findings.append(("warn", f"{m.group(1)}/{m.group(2)} checks passed. Not yet: " + "; ".join(failed[-6:])))
        if any("Reverse DNS" in f for f in failed):
            msgs.append(("M4 · Reverse DNS line for the hoster", messages.render("M4", order)[0]))
    for name in files:
        if name != "server-report.md":
            findings.append(("ok", f"SMTP settings saved: {name}"))
    for d in order.domains:
        if not screening.on_cloudflare(d) and not order.lab:
            msgs.append((f"M6 · DNS records for {d}", messages.render("M6", order, {"<domain>": d})[0] +
                         f"\n\n(The records are in handoff/{d}_{order.get('app_name', 'app')}.md.)"))
    for level, text in findings:
        log(f"{'✓' if level == 'ok' else '!' if level == 'warn' else '✗'} {text}")
    stops = [f for f in findings if f[0] == "stop"]
    state = "failed" if stops else ("done" if m and m.group(1) == m.group(2) else "waiting")
    return _finish(order, "build", state, findings, msgs, order.data["checks"])


# --------------------------------------------------------------------------------------------- 4. hand over
def handover_step(order, log=print):
    hd = order.path("handoff")
    report = (hd / "server-report.md").read_text(encoding="utf-8") if (hd / "server-report.md").exists() else ""
    creds = {}
    for f in hd.glob("*.md"):
        m = re.search(r"\| Username \| `([^`]+)` \|", f.read_text(encoding="utf-8"))
        dom = f.name.split("_")[0]
        if m and dom in order.domains:
            creds[dom] = m.group(1)
    out = order.path("delivery"); out.mkdir(parents=True, exist_ok=True)
    findings, msgs, files = [], [], []
    text, left = handover.runbook(order, report, order.get("postal_version"), creds)
    rb = out / "runbook.md"; rb.write_text(text, encoding="utf-8")
    ok, o = handover.pdf(rb)
    findings.append(("ok", "Runbook PDF made") if ok else ("warn", f"Runbook PDF not made: {o[-200:]}"))
    files.append(rb.with_suffix(".pdf") if ok else rb)
    if order.get("platform") == "upwork":
        w, wleft = handover.warmup(order)
        wp = out / "warm-up-schedule.md"; wp.write_text(w, encoding="utf-8")
        ok, o = handover.pdf(wp)
        files.append(wp.with_suffix(".pdf") if ok else wp)
        left += wleft
    files += [hd / f.name for f in hd.glob("*.md")]
    note, nleft = handover.delivery_note(order, order.get("checks"), order.get("postal_version"))
    left += nleft
    msgs.append(("Delivery message (paste with the zip)", note))
    msgs.append(("M10 · Remove my access afterwards", messages.render("M10", order)[0]))
    z = handover.bundle(order, files)
    findings.append(("ok", f"Package ready: {system.short(z)}"))
    left = sorted(set(left))
    if left:
        findings.append(("warn", "Fill these before sending (Edit order, or the files in delivery/): " + ", ".join(left)))
    for level, t in findings:
        log(f"{'✓' if level == 'ok' else '!'} {t}")
    order.data["delivered_at"] = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    return _finish(order, "handover", "waiting" if left else "done", findings, msgs)


# --------------------------------------------------------------------------------------------- 5. aftercare
def aftercare(order, log=print):
    findings, msgs = [], []
    delivered = order.get("delivered_at")
    if order.get("platform") == "upwork":  # the platform alone decides: never the other platform's texts
        if delivered:
            end = datetime.strptime(delivered, "%Y-%m-%d") + timedelta(days=14)
            days = (end - datetime.utcnow()).days
            findings.append(("ok" if days >= 0 else "warn",
                             f"Warranty ends {end:%Y-%m-%d} ({days} days left)" if days >= 0 else
                             f"Warranty ended {end:%Y-%m-%d}: further work is a separate contract"))
        else:
            findings.append(("warn", "Not handed over yet: the 14-day warranty starts at delivery."))
        msgs.append(("Monitoring retainer offer", messages.first_block(config.offer_file("upwork"))))
    else:
        findings.append(("ok", "Fiverr: every job after delivery is a custom offer (M9)."))
        msgs.append(("Monthly maintenance offer", messages.first_block(config.offer_file("fiverr"))))
        msgs.append(("M9 · A question after delivery", messages.render("M9", order)[0]))
    if order.get("retainer") == "yes" and order.get("server_ip"):
        log("→ monthly check on the server")
        rem = _remote(order)
        rc, out = rem.run("smtp-relay status; smtp-relay verify", on_line=log)
        m = re.search(r"Result: (\d+)/(\d+)", out)
        stamp = datetime.now(timezone.utc).strftime("%Y-%m")
        rp = order.path("delivery", f"monthly-check-{stamp}.txt"); rp.write_text(out, encoding="utf-8")
        findings.append(("ok" if m and m.group(1) == m.group(2) else "warn",
                         f"Monthly check {stamp}: {m.group(0) if m else 'no result'} (saved {rp.name})"))
    for level, t in findings:
        log(f"{'✓' if level == 'ok' else '!'} {t}")
    return _finish(order, "aftercare", "done", findings, msgs)


RUN = {"screen": screen, "check": check, "build": build, "handover": handover_step, "aftercare": aftercare}


# --------------------------------------------------------------------------------------------- recheck (any time)
def _dkim_names(order) -> dict:
    """{domain: DKIM record name} from the handoff files the build brought back."""
    out = {}
    for f in order.path("handoff").glob("*_*.md") if order.path("handoff").exists() else []:
        m = re.search(r"^\| TXT \| (\S+\._domainkey\.\S+) \|", f.read_text(encoding="utf-8"), re.M)
        dom = f.name.rsplit("_", 1)[0]
        if m:
            out[dom] = m.group(1)
    return out


def recheck_script(order) -> str:
    """Read-only: port 25 out, the IP's rDNS, and every DNS record the relay and the sending domains need."""
    zone, ip = order.get("zone"), order.get("server_ip")
    host, rp = f"smtp.{zone}", f"rp.smtp.{zone}"
    names = {
        "relay-a": ("A", host), "relay-spf": ("TXT", f"spf.{host}"), "relay-dkim": ("TXT", f"smtp._domainkey.{rp}"),
        "relay-mx": ("MX", rp),
    }
    for d in order.domains:
        names[f"{d}|spf"] = ("TXT", d)
        names[f"{d}|rp"] = ("CNAME", f"rp.{d}")
        names[f"{d}|dmarc"] = ("TXT", f"_dmarc.{d}")
        dk = _dkim_names(order).get(d)
        if dk:
            names[f"{d}|dkim"] = ("TXT", dk)
    lines = [
        "if timeout 8 bash -c '</dev/tcp/gmail-smtp-in.l.google.com/25' 2>/dev/null; then echo PORT25=open; else echo PORT25=blocked; fi",
        "q() { if command -v dig >/dev/null; then dig +short +time=3 +tries=2 \"$1\" \"$2\" @1.1.1.1 | tr '\\n' ' '; fi; }",
        f"if command -v dig >/dev/null; then echo \"PTR=$(dig +short -x {ip} @1.1.1.1 | sed 's/\\.$//')\"; "
        f"else echo \"PTR=$(getent hosts {ip} | awk '{{print $2}}')\"; fi",
        "command -v dig >/dev/null && echo DIG=yes || echo DIG=no",
    ]
    for key, (rtype, name) in names.items():
        lines.append(f"echo \"REC {key}=$(q {rtype} {name})\"")
    return "\n".join(lines)


def evaluate_recheck(order, out: str):
    """(findings, messages, all good) from the recheck's output."""
    facts = dict(l.split("=", 1) for l in out.splitlines() if "=" in l and not l.startswith("REC "))
    recs = dict(l[4:].split("=", 1) for l in out.splitlines() if l.startswith("REC ") and "=" in l)
    zone, ip = order.get("zone"), order.get("server_ip")
    host = f"smtp.{zone}"
    f, msgs = [], []
    if facts.get("PORT25") == "open":
        f.append(("ok", "Outbound port 25 is open"))
    else:
        f.append(("stop", "Outbound port 25 is blocked: send M3."))
        msgs.append(("M3 · Ask the hoster to open port 25", messages.render("M3", order)[0]))
    ptr = facts.get("PTR", "").strip().rstrip(".")
    if ptr == host:
        f.append(("ok", f"rDNS: {ip} → {host}"))
    else:
        f.append(("warn", f"rDNS is '{ptr or 'none'}', must be {host}: send M4."))
        msgs.append(("M4 · Reverse DNS line for the hoster", messages.render("M4", order)[0]))
    if facts.get("DIG") != "yes":
        f.append(("warn", "DNS records not checked yet: the server has no dig until the build installs it."))
        return f, msgs, False
    rv = lambda k: recs.get(k, "").replace('"', "")
    relay = [("A", ip in rv("relay-a").split()), ("SPF", f"ip4:{ip}" in rv("relay-spf")),
             ("DKIM", "v=DKIM1" in rv("relay-dkim")), ("MX", host in rv("relay-mx"))]
    bad = [n for n, ok in relay if not ok]
    f.append(("warn", f"Relay records missing or wrong: {', '.join(bad)} (zone {zone})") if bad else
             ("ok", f"Relay records: A, SPF, DKIM, MX for {host}"))
    for d in order.domains:
        checks = [("SPF include", f"include:spf.{host}" in rv(f"{d}|spf")),
                  ("DKIM", "v=DKIM1" in rv(f"{d}|dkim") if f"{d}|dkim" in recs else False),
                  ("return-path CNAME", f"rp.{host}" in rv(f"{d}|rp")),
                  ("DMARC", "v=DMARC1" in rv(f"{d}|dmarc"))]
        missing = [n for n, ok in checks if not ok]
        if missing:
            f.append(("warn", f"{d}: missing {', '.join(missing)}"))
            table = ""
            hf = next(order.path("handoff").glob(f"{d}_*.md"), None) if order.path("handoff").exists() else None
            if hf:
                m = re.search(r"## DNS records for .*?(?=\n\nPostal DNS status|\Z)", hf.read_text(encoding="utf-8"), re.S)
                table = m.group(0) if m else ""
            msgs.append((f"M6 · DNS records for {d}",
                         messages.render("M6", order, {"<domain>": d, "<ARACIN YAZDIRDIĞI TABLO>": table})[0]))
        else:
            f.append(("ok", f"{d}: SPF include, DKIM, return-path, DMARC all in place"))
    good = all(level == "ok" for level, _ in f)
    return f, msgs, good


def recheck(order, log=print):
    rem = _remote(order)
    log(f"→ recheck on {rem.host} (read-only: port 25, rDNS, DNS records)")
    rc, out = rem.run(recheck_script(order))
    findings, msgs, good = evaluate_recheck(order, out)
    for level, t in findings:
        log(f"{'✓' if level == 'ok' else '!' if level == 'warn' else '✗'} {t}")
    order.data.setdefault("results", {})["recheck"] = {"findings": findings, "messages": msgs, "at": store.now()}
    if good and order.step("build")["state"] == "waiting":
        order.set_step("build", "done", "recheck: all in place")
        log("✓ Everything the build was waiting for is in place: the build is done.")
    order.save()
    return {"state": "done" if good else "waiting", "findings": findings, "messages": msgs}


RUN["recheck"] = recheck  # not one of the five steps: `turnkey run <order> recheck`, or the Recheck button
