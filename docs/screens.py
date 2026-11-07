"""Remake the guide's pictures (docs/img/*.png) from the real app, headless.

    python docs/screens.py

The first-run screens and one sample order (Kestrel Freight, an example client) go through the five steps. Steps 1, 4
and 5 run for real; steps 2 and 3 and the recheck need a client's server, so their results are a sample of what they
report. Nothing touches GitHub, a server or your own orders: everything happens in a throwaway home folder.
"""
import asyncio
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
IMG = ROOT / "docs" / "img"
TMP = Path(tempfile.mkdtemp(prefix="relay-desk-docs-"))
os.environ.update(RELAY_DESK_HOME=str(TMP / ".relay-desk"),
                  RELAY_DESK_GIG=str(ROOT / "tests" / "fixtures" / "gig"), RELAY_DESK_NO_SYNC="1",
                  RELAY_DESK_KDF_N=str(2 ** 10))
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]

from test_core import UPWORK_ANSWERS  # noqa: E402  (the sample client's answers, shared with the tests)

from relay_desk import messages, screening, steps, store, system  # noqa: E402
from relay_desk.app import OrderForm, RelayDesk  # noqa: E402
from relay_desk.setup_screens import CreateVaultScreen, RecoveryScreen, SignInScreen, UnlockScreen  # noqa: E402

SIZE = (160, 46)
screening.on_cloudflare = lambda d: True  # the sample's domains are on Cloudflare
system.short = lambda p: "~/.relay-desk/" + Path(p).relative_to(TMP / ".relay-desk").as_posix()  # as on a real laptop
SVGS = []


def shot(app, name):
    svg = TMP / f"{name}.svg"
    app.save_screenshot(str(svg))
    SVGS.append((name, svg))


async def idle(app, pilot):
    await pilot.pause(0.3)
    for _ in range(900):  # the hand-over makes PDFs with Chrome: give it time
        await pilot.pause(0.1)
        if not app.busy:
            return


async def first_run():
    app = RelayDesk()
    async with app.run_test(size=SIZE) as pilot:
        for name, scr in [("first-1-signin", SignInScreen()), ("first-2-passphrase", CreateVaultScreen()),
                          ("first-3-recovery", RecoveryScreen("K7QD-2MXA-9RFP-LV4C-8NWT-HJ3Y-6BZE-QT5U")),
                          ("first-4-new-laptop", UnlockScreen())]:
            app.push_screen(scr)
            await pilot.pause()
            shot(app, name)
            app.pop_screen()
            await pilot.pause()


async def an_order():
    app = RelayDesk()
    async with app.run_test(size=SIZE) as pilot:
        await pilot.pause()
        shot(app, "order-0-empty")
        form = OrderForm()
        app.push_screen(form, app.saved_new)
        await pilot.pause()
        form.query_one("#paste").text = UPWORK_ANSWERS
        await pilot.pause()
        shot(app, "order-1-paste")
        form.fill()
        await pilot.pause()
        form.query_one("#f-provider").scroll_visible(top=True, animate=False)
        await pilot.pause()
        shot(app, "order-2-filled")
        for key, value in dict(client="Ana", company="Kestrel Freight", app_name="erp",
                               dmarc_rua="dmarc@kestrelfreight.com").items():
            form.query_one(f"#f-{key}").value = value
        form.save()
        await pilot.pause(0.5)
        shot(app, "order-3-created")

        await pilot.press("r")  # 1. Screen the order (real)
        await idle(app, pilot)
        shot(app, "step1-screened")
        app.msg_i = 1
        app.show_msg()
        await pilot.pause()
        shot(app, "step1-m2")
        await pilot.press("a")  # the client sent the access and asked the hoster for port 25
        await pilot.pause()

        o = store.load(app.order.slug)  # 2. Check the server (sample: needs the client's server)
        steps._finish(o, "check", "done", [
            ("ok", "Ubuntu 24.04"), ("ok", "x86_64"), ("ok", "3912 MB memory, 34 GB free disk"),
            ("ok", "Mail leaves from 203.0.113.10, the order's IP"), ("ok", "Outbound port 25 is open"),
            ("warn", "Reverse DNS is 'static.10.113.0.203.clients.your-server.de', must be smtp.kestrel-mail.com: "
                     "send M4 (the build can start; verify checks it at the end).")],
            [("M4 · Reverse DNS line for the hoster", messages.render("M4", o)[0])])
        app.reload_orders(o.slug)
        await pilot.pause()
        for line in ["→ ssh root@203.0.113.10", "✓ Ubuntu 24.04", "✓ x86_64", "✓ Outbound port 25 is open",
                     "! Reverse DNS is 'static.10.113.0.203…'"]:
            app.write_log(line)
        await pilot.pause()
        shot(app, "step2-checked")

        o = store.load(o.slug)  # Recheck (sample), any time
        app.show_result({"findings": [
            ("ok", "Outbound port 25 is open"),
            ("ok", "Reverse DNS 203.0.113.10 → smtp.kestrel-mail.com"),
            ("ok", "Relay records: A, SPF, DKIM, MX for smtp.kestrel-mail.com"),
            ("ok", "kestrelfreight.com: SPF include, DKIM, return-path, DMARC all in place"),
            ("warn", "kestrel.de: missing DKIM, return-path CNAME")],
            "messages": [("M6 · DNS records for kestrel.de", messages.render("M6", o, {"<domain>": "kestrel.de", "<ARACIN YAZDIRDIĞI TABLO>": (
                "TXT    smtp-x7k2._domainkey.kestrel.de    v=DKIM1; k=rsa; p=MIIBIjANBgkqh…\n"
                "CNAME  rp.kestrel.de                      rp.smtp.kestrel-mail.com")})[0])]})
        app.write_log("━━ Recheck · Kestrel Freight", bold=True)
        await pilot.pause()
        shot(app, "recheck")

        o = store.load(o.slug)  # 3. Build the relay (sample: runs on the client's server)
        hd = o.path("handoff")
        hd.mkdir(parents=True, exist_ok=True)
        (hd / "server-report.md").write_text("# Server report\n\nPostal 3.3.4 · 19/19 checks passed\n", encoding="utf-8")
        for d in o.domains:
            (hd / f"{d}_erp.md").write_text(f"## SMTP for {d}\n| Field | Value |\n|---|---|\n"
                                           f"| Host | `smtp.kestrel-mail.com` |\n| Port | `587` |\n"
                                           f"| Username | `erp@{d}` |\n", encoding="utf-8")
        o.data.update(checks="19/19", postal_version="3.3.4")
        steps._finish(o, "build", "done", [
            ("ok", "Postal installed, TLS certificate for smtp.kestrel-mail.com"),
            ("ok", "Relay records published on Cloudflare: A, SPF, DKIM, MX"),
            ("ok", "kestrelfreight.com and kestrel.de onboarded (SPF include, DKIM, return-path, DMARC)"),
            ("ok", "Reverse DNS 203.0.113.10 → smtp.kestrel-mail.com"),
            ("ok", "19/19 checks passed; reports saved in handoff/")], [])
        app.reload_orders(o.slug)
        await pilot.pause()
        for line in ["━━ Build the relay · Kestrel Freight", "→ smtp-relay install", "→ smtp-relay onboard kestrelfreight.com",
                     "→ smtp-relay onboard kestrel.de", "→ smtp-relay verify", "✓ Result: 19/19"]:
            app.write_log(line, bold=line.startswith("━━"))
        await pilot.pause()
        shot(app, "step3-built")

        await pilot.press("r")  # 4. Hand over (real)
        await idle(app, pilot)
        shot(app, "step4-handover")

        o = store.load(app.order.slug)  # you filled the blanks the step listed, then Continue
        o.set_step("handover", "done", "filled by you")
        o.save()
        app.reload_orders(o.slug)
        await pilot.pause()
        await pilot.press("r")  # 5. Aftercare (real)
        await idle(app, pilot)
        shot(app, "step5-aftercare")


def to_png():
    b = system.browser()
    if not b:
        sys.exit("No Chrome, Chromium or Edge found (set CHROME=/path).")
    IMG.mkdir(parents=True, exist_ok=True)
    for name, svg in SVGS:
        subprocess.run([b, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--window-size=1580,940",
                        f"--screenshot={IMG / (name + '.png')}", svg.as_uri()], capture_output=True, timeout=120)
        print("✓", f"docs/img/{name}.png")


try:
    asyncio.run(first_run())
    asyncio.run(an_order())
    to_png()
finally:
    shutil.rmtree(TMP, ignore_errors=True)
