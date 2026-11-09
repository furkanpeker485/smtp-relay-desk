"""The parts that decide things: provider facts, messages, screening, the runbook, the order store, and the app."""
import asyncio
import json
import os

import pytest

from relay_desk import config, handover, messages, providers, screening, steps, store


@pytest.fixture(autouse=True)
def home(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "ORDERS", tmp_path / "orders")
    monkeypatch.setattr(screening, "on_cloudflare", lambda d: None)  # no network in tests
    yield tmp_path


def order(**kw):
    base = dict(platform="upwork", tier="standard", client="Ana", company="Kestrel Freight", provider="Hetzner CX22",
                port25_answer="unknown", rdns_answer="panel", zone="kestrel.example", domains="kestrel.example, mail.k.example",
                use_case="Invoices and password resets from our ERP", list_source="Our own customers who signed up",
                volume_w1="200", volume_w4="800", volume_m3="1500", owns_domain="yes", server_ip="203.0.113.10",
                ssh_user="root", app_name="erp")
    base.update(kw)
    return store.new_order(base)


# ---------------------------------------------------------------- providers (the Upwork matrix)
def test_matrix_is_read_from_the_upwork_file():
    rows = providers.table()
    assert {"Hetzner Cloud", "Google Cloud", "OVHcloud"} <= set(rows)
    assert "Reverse DNS" in rows["Hetzner Cloud"]["rdns"]


@pytest.mark.parametrize("answer,name,status", [
    ("Hetzner CX22", "Hetzner Cloud", "blocked"),
    ("google cloud compute engine", "Google Cloud", "never"),
    ("OVH VPS", "OVHcloud", "blocked"),  # its own support article, checked 2026-11-09
    ("Contabo VPS M", "Contabo", "blocked"),  # reports disagree: treat as blocked until tested
    ("AWS EC2 t3.small", "AWS EC2", "blocked"),
    ("Some local host", None, "unknown"),
])
def test_provider_lookup(answer, name, status):
    n, _, s = providers.lookup(answer)
    assert (n, s) == (name, status)


# ---------------------------------------------------------------- messages (Musteri_Mesajlari.md)
@pytest.mark.parametrize("platform", ["upwork", "fiverr"])
def test_every_message_is_read_from_its_own_platform(platform):
    assert {f"M{i}" for i in range(1, 11)} <= set(messages.library(platform))
    other = {"upwork": "fiverr", "fiverr": "upwork"}[platform]
    assert other not in config.messages_file(platform).read_text(encoding="utf-8").lower()


def test_m1_is_filled_and_keeps_the_client_facing_hints():
    o = order()
    text, left = messages.render("M1", o)
    assert "Hi Ana," in text
    assert "<the line above>" in text and "<that domain>" in text  # meant for the client
    assert left == [] or left == ["<SENİN ~/.ssh/id_ed25519.pub İÇERİĞİN>"]  # only when this Mac has no SSH key


def test_m8_picks_the_panel_line_for_the_mode():
    t, _ = messages.render("M8", order(platform="fiverr", tier="standard"), {"<X/Y>": "19/19"})
    assert "ssh -L 5000:127.0.0.1:5000 root@203.0.113.10" in t and "19/19" in t and "<TUNNEL" not in t
    t, _ = messages.render("M8", order(platform="fiverr", tier="premium"), {"<X/Y>": "20/20"})
    assert "https://web-panel.smtp.kestrel.example on the VPN" in t and "<VPN" not in t


# ---------------------------------------------------------------- screening (PDF §3, §6)
def test_a_clean_order_goes_with_its_messages():
    r = screening.screen(order(provider="Hetzner CX22", port25_answer="yes"), lookup_dns=False)
    assert r.verdict == "go", r.findings
    assert [t for t, _ in r.messages][:2] == ["M1 · Welcome and what I need", "M2 · Cloudflare API token"]


@pytest.mark.parametrize("field,value", [
    ("list_source", "We bought a lead list of 50k emails"),
    ("use_case", "We need to bypass spam filters for our promo"),
    ("use_case", "Crypto giveaway announcements"),
    ("owns_domain", "no"),
])
def test_red_flags_decline_with_the_polite_message(field, value):
    r = screening.screen(order(provider="OVH", **{field: value}), lookup_dns=False)
    assert r.verdict == "decline"
    assert r.messages[0][0] == "Decline (polite)" and "pass on this order" in r.messages[0][1]


def test_volume_spike_asks_for_a_written_use_case():
    r = screening.screen(order(provider="OVH", volume_w1="100", volume_m3="200000"), lookup_dns=False)
    assert r.verdict == "ask" and any("written use case" in t for _, t in r.findings)


def test_google_cloud_is_a_stop_before_payment():
    r = screening.screen(order(provider="GCP"), lookup_dns=False)
    assert r.verdict == "decline" and any("never opened" in t for _, t in r.findings)


# ---------------------------------------------------------------- the runbook
def test_basic_runbook_keeps_only_its_sections_and_the_tunnel():
    t, left = handover.runbook(order(tier="basic"), "", "3.3.7", {"kestrel.example": "kestrel-freight/erp"})
    heads = [l for l in t.splitlines() if l.startswith("## ")]
    assert heads == ["## 1. What you have", "## 2. Sending settings", "## 3. Admin panel",
                     "## 4. Everyday commands (on the server)", "## 12. Support"]
    assert "ssh -L 5000:127.0.0.1:5000 root@203.0.113.10" in t and "<VPN>" not in t and "<TUNNEL>" not in t
    assert "| kestrel.example | `kestrel-freight/erp` |" in t and "| mail.k.example |" in t
    assert "message me on Upwork." in t and "SMTP Relay Runbook — Kestrel Freight" in t
    assert left == []


def test_premium_runbook_has_the_vpn_and_network_sections():
    o = order(tier="premium", vpn_ip="10.8.0.1", vpn_cidr="10.8.0.0/24", mailtester_score="10")
    report = "## Relay DNS records\n```\nA smtp.kestrel.example 203.0.113.10\n```\n"
    t, left = handover.runbook(o, report, "3.3.7")
    assert "## 10. Network team" in t and "## 11. Emergency panel access (VPN down)" in t
    assert "https://web-panel.smtp.kestrel.example" in t and "SSH tunnel" not in t.split("## 3.")[0]
    assert "A smtp.kestrel.example 203.0.113.10" in t and "10/10" in t
    assert left == []


def _figures(t):
    import re
    return re.findall(r'<figure class="rb-fig">.*?</figure>', t)


def test_basic_runbook_draws_the_mail_flow_and_the_tunnel_with_the_clients_values():
    t, left = handover.runbook(order(tier="basic"), "", "3.3.7", {"kestrel.example": "kestrel-freight/erp"})
    figs = _figures(t)
    assert [f.split('aria-label="')[1].split('"')[0] for f in figs if "<svg" in f] == [
        "How your mail travels", "How the SSH tunnel reaches the panel"]
    assert "smtp.kestrel.example" in figs[0] and "203.0.113.10" in figs[0]
    assert "root@203.0.113.10" in figs[1] and "postmaster@kestrel.example" in figs[1]
    assert "{{" not in t and "runbook-figures/" not in t and left == []
    shots = [f for f in figs if "data:image/jpeg;base64," in f]  # the panel's own screens, embedded
    assert len(shots) == 4 and any("Suppressions" in f for f in shots)


def test_premium_runbook_draws_every_diagram_and_names_any_value_missing():
    o = order(tier="premium", vpn_ip="10.8.0.1", vpn_cidr="10.8.0.0/24")
    t, left = handover.runbook(o, "", "3.3.7")
    figs = _figures(t)
    assert len(figs) == 10 and all("{{" not in f for f in figs)  # 6 diagrams (VPN: no tunnel) + 4 panel screens
    assert not any("SSH tunnel" in f for f in figs)
    assert any("10.8.0.0/24" in f and "10.8.0.1:443" in f for f in figs)  # the VPN picture
    assert any("rp.kestrel.example" in f and "_dmarc.kestrel.example" in f for f in figs)  # DNS, first domain
    o2 = order(tier="premium", vpn_ip="10.8.0.1")  # no VPN subnet in the order
    _, left2 = handover.runbook(o2, "", "3.3.7")
    assert "<VPN CIDR>" in left2


def test_fiverr_runbook_points_to_fiverr():
    t, _ = handover.runbook(order(platform="fiverr", tier="basic"), "", "3.3.7")
    assert "message me on Fiverr." in t


# ---------------------------------------------------------------- the store
def test_secrets_are_owner_only_and_never_in_the_order(home):
    o = order()
    o.set_secret("cf_api_token", "tok-123")
    p = o.path("secrets.json")
    if os.name != "nt":
        assert oct(p.stat().st_mode)[-3:] == "600"
    assert "tok-123" not in o.path("order.json").read_text(encoding="utf-8")
    assert store.load(o.slug).secrets()["cf_api_token"] == "tok-123"


def test_steps_advance_in_order():
    o = order()
    assert o.current_step == "screen"
    o.set_step("screen", "done"); o.set_step("check", "waiting")
    assert o.current_step == "check"


# ---------------------------------------------------------------- the app
def test_the_app_starts_shows_orders_and_screens_one():
    from relay_desk.app import RelayDesk
    order(provider="Hetzner CX22", port25_answer="yes", company="Acme Logistics")

    async def go():
        app = RelayDesk()
        async with app.run_test(size=(160, 48)) as pilot:
            await pilot.pause()
            assert "Acme Logistics" in str(app.query_one("#order-title").render())
            await pilot.press("r")
            for _ in range(50):
                await pilot.pause(0.1)
                if not app.busy:
                    break
            o = store.load(app.order.slug)
            assert o.step("screen")["state"] == "done"
            assert "M1" in str(app.query_one("#msg-title").render())
            assert "Run: Check the server" in str(app.query_one("#run").label)
            log = o.path("log.txt").read_text(encoding="utf-8")
            assert "━━ Screen the order" in log and "[b]" not in log  # the header is bold, not literal markup
    asyncio.run(go())


# ---------------------------------------------------------------- intake (paste the requirements page)
UPWORK_ANSWERS = """Who hosts your server (VPS provider and plan)?
Hetzner, CX22
Is outbound port 25 permitted on your server's plan? The relay delivers to Gmail, Outlook and other mail servers on port 25 only (your apps will use 587).
I don't know — please check for me
Can you set reverse DNS (PTR) for the server's IP with your hoster?
Yes, in their panel
What will this server send, and for which business or product?
Invoices and password resets for our SaaS, Kestrel Freight.
Where do recipient addresses come from? Describe the opt-in mechanism.
Customers who create an account in our app.
What is the expected daily volume in week one, week four and month three?
200 / 800 / 1.5k
Who owns the sending domain?
We do (Kestrel Freight Ltd).
Has this domain or IP sent bulk mail before, and with what history?
No.
Server access: server IP and how you'll give SSH access (root or sudo user).
IP 203.0.113.10, user root, your key is added
Relay domain: a domain on Cloudflare DNS for the relay
kestrel-mail.com
Which domains will send mail?
kestrelfreight.com and kestrel.de
"""


def test_paste_fills_the_order():
    from relay_desk import intake
    f = intake.parse(UPWORK_ANSWERS)
    assert f["provider"] == "Hetzner, CX22" and f["port25_answer"] == "unknown" and f["rdns_answer"] == "panel"
    assert (f["volume_w1"], f["volume_w4"], f["volume_m3"]) == ("200", "800", "1500")
    assert f["owns_domain"] == "yes" and f["server_ip"] == "203.0.113.10" and f["ssh_user"] == "root"
    assert f["zone"] == "kestrel-mail.com" and f["domains"] == "kestrelfreight.com, kestrel.de"
    assert f["use_case"].startswith("Invoices") and f["list_source"].startswith("Customers")


def test_form_fill_from_paste():
    from relay_desk.app import OrderForm, RelayDesk

    async def go():
        app = RelayDesk()
        async with app.run_test(size=(160, 60)) as pilot:
            form = OrderForm()
            app.push_screen(form)
            await pilot.pause()
            form.query_one("#paste").text = UPWORK_ANSWERS
            form.fill()
            await pilot.pause()
            assert form.query_one("#f-server_ip").value == "203.0.113.10"
            assert form.query_one("#f-zone").value == "kestrel-mail.com"
    asyncio.run(go())


# ---------------------------------------------------------------- recheck (read-only, any time)
def _handoff(o):
    hd = o.path("handoff"); hd.mkdir(parents=True, exist_ok=True)
    (hd / "kestrel.example_erp.md").write_text(
        "## DNS records for kestrel.example\n| Type | Name | Value |\n|---|---|---|\n"
        "| TXT | kestrel.example | SPF must contain `include:spf.smtp.kestrel.example` |\n"
        "| TXT | smtp-abc._domainkey.kestrel.example | `v=DKIM1; p=XYZ` |\n"
        "| CNAME | rp.kestrel.example | rp.smtp.kestrel.example |\n\nPostal DNS status at handover: x\n")


def test_recheck_script_asks_for_every_record():
    from relay_desk import steps
    o = order(domains="kestrel.example"); _handoff(o)
    s = steps.recheck_script(o)
    for want in ("REC relay-a=$(q A smtp.kestrel.example)", "REC kestrel.example|dkim=$(q TXT smtp-abc._domainkey.kestrel.example)",
                 "REC kestrel.example|rp=$(q CNAME rp.kestrel.example)", "gmail-smtp-in.l.google.com/25", "-x 203.0.113.10"):
        assert want in s


ALL_GOOD = """PORT25=open
PTR=smtp.kestrel.example.
DIG=yes
REC relay-a=203.0.113.10 
REC relay-spf="v=spf1 ip4:203.0.113.10 ~all" 
REC relay-dkim="v=DKIM1; p=AAA" 
REC relay-mx=10 smtp.kestrel.example. 
REC kestrel.example|spf="v=spf1 include:spf.smtp.kestrel.example ~all" 
REC kestrel.example|rp=rp.smtp.kestrel.example. 
REC kestrel.example|dmarc="v=DMARC1; p=none; sp=none;" 
REC kestrel.example|dkim="v=DKIM1; p=XYZ" 
"""


def test_recheck_all_in_place():
    from relay_desk import steps
    o = order(domains="kestrel.example"); _handoff(o)
    f, msgs, good = steps.evaluate_recheck(o, ALL_GOOD)
    assert good and msgs == [], f


def test_recheck_names_what_is_missing_with_the_message_to_send():
    from relay_desk import steps
    o = order(domains="kestrel.example"); _handoff(o)
    out = (ALL_GOOD.replace("PORT25=open", "PORT25=blocked").replace("PTR=smtp.kestrel.example.", "PTR=static.your-server.de")
           .replace('REC kestrel.example|dkim="v=DKIM1; p=XYZ"', "REC kestrel.example|dkim="))
    f, msgs, good = steps.evaluate_recheck(o, out)
    assert not good
    titles = [t for t, _ in msgs]
    assert titles[:2] == ["M3 · Ask the hoster to open port 25", "M4 · Reverse DNS line for the hoster"]
    assert "M6 · DNS records for kestrel.example" in titles
    assert any("kestrel.example: missing DKIM" in t for _, t in f)
    m6 = dict(msgs)["M6 · DNS records for kestrel.example"]
    assert "smtp-abc._domainkey.kestrel.example" in m6 and "<ARACIN" not in m6


def test_every_message_fills_the_relay_name_and_ip():
    o = order()
    for mid in ("M3", "M4", "M5", "M6"):
        text, left = messages.render(mid, o, {"<ARACIN YAZDIRDIĞI TABLO>": "(table)"})
        assert "yourcompany.com>" not in text, mid
    t, _ = messages.render("M4", o)
    assert "203.0.113.10  →  smtp.kestrel.example" in t


def test_the_button_says_continue_for_a_step_that_stopped():
    from relay_desk.app import RelayDesk
    o = order(provider="Hetzner CX22", port25_answer="yes", company="Acme Logistics")
    o.set_step("screen", "done"); o.set_step("check", "done"); o.set_step("build", "waiting"); o.save()

    async def go():
        app = RelayDesk()
        async with app.run_test(size=(160, 48)) as pilot:
            await pilot.pause()
            assert str(app.query_one("#run").label) == "▶ Continue: Build the relay"
            o2 = store.load(o.slug); o2.set_step("build", "done"); o2.save()
            app.reload_orders(o.slug); await pilot.pause()
            assert str(app.query_one("#run").label) == "▶ Run: Hand over"
    asyncio.run(go())


def test_aftercare_offer_names_the_relay_and_the_button_says_run_again():
    from relay_desk.app import RelayDesk
    o = order(provider="Hetzner CX22", port25_answer="yes", company="Acme Logistics", platform="upwork")
    o.data["delivered_at"] = "2026-11-01"
    for s in store.STEPS[:-1]:
        o.set_step(s, "done")
    o.save()
    res = steps.aftercare(o, log=lambda line: None)
    offer = dict(res["messages"])["Monitoring retainer offer"]
    assert "SMTP relay" in offer and "n8n" not in offer

    async def go():
        app = RelayDesk()
        async with app.run_test(size=(160, 48)) as pilot:
            await pilot.pause()
            assert "Run again: Aftercare" in str(app.query_one("#run").label)
    asyncio.run(go())


def test_paths_under_home_are_shown_with_a_tilde(tmp_path):
    from pathlib import Path

    from relay_desk import system
    assert system.short(Path.home() / "x" / "y.zip") == str(Path("~") / "x" / "y.zip")
    assert system.short(Path("/elsewhere/y.zip")).endswith("y.zip")


# ---------------------------------------------------------------- Upwork and Fiverr never mix
@pytest.mark.parametrize("platform", ["upwork", "fiverr"])
def test_an_order_reads_only_its_own_platform_folder(platform):
    """Screening (a clean order and a declined one), the runbook, the delivery message and aftercare: no file of the
    other platform is ever opened, and the words the client gets name only its own platform."""
    import sys
    other = str(config.platform_dir({"upwork": "fiverr", "fiverr": "upwork"}[platform]))
    mine = str(config.platform_dir(platform))
    opened = []

    def hook(event, args):
        if event == "open" and args and isinstance(args[0], (str, os.PathLike)):
            opened.append(os.path.abspath(os.fspath(args[0])))
    sys.addaudithook(hook)
    o = order(platform=platform, provider="Hetzner CX22", port25_answer="yes")
    start = len(opened)
    clean = screening.screen(o, lookup_dns=False)
    declined = screening.screen(order(platform=platform, list_source="We bought a lead list"), lookup_dns=False)
    text, _ = handover.runbook(o, "", "3.3.7", {})
    note, _ = handover.delivery_note(o, "19/19", "3.3.7")
    after = steps.aftercare(o, log=lambda l: None)
    seen = opened[start:]
    assert not [p for p in seen if p.startswith(other)], "opened the other platform's files"
    assert any(p.startswith(mine) for p in seen), "read nothing from its own platform"
    words = " ".join([text, note] + [m for _, m in clean.messages + declined.messages + after["messages"]]).lower()
    name, other_name = ("upwork", "fiverr") if platform == "upwork" else ("fiverr", "upwork")
    assert other_name not in words and name in words
    assert "Decline (polite)" in dict(declined.messages)


# ---------------------------------------------------------------- Fiverr: its requirements page, then M1 by number
FIVERR_PAGE = """Which hostname do you want for the relay (e.g. smtp.yourcompany.com), which domains will send mail, and which apps or servers will use it? Where is your server hosted?
smtp.kestrel-mail.com; we send from kestrelfreight.com and kestrel.de; our ERP uses it. Hosted at Hetzner, CX22.
The relay needs one domain on Cloudflare DNS (free plan). Your sending domains can be anywhere. Which fits?
We have a domain on Cloudflare we can use
How should your team reach the relay's admin panel?
From our private VPN: the server already has a VPN/private IP (Premium)
"""

FIVERR_M1_REPLY = """1. 203.0.113.10, user root, key added
2. Hetzner CX22
3. sent separately
4. kestrel-mail.com
5. kestrelfreight.com and kestrel.de
6. I don't know
7. Yes, in their panel
8. Invoices and password resets from our ERP
9. Customers who sign up in our app
10. 200 / 800 / 1.5k
11. We do, Kestrel Freight Ltd
12. No
"""


def test_the_fiverr_requirements_page_fills_the_relay_domains_hoster_and_package():
    from relay_desk import intake
    f = intake.parse(FIVERR_PAGE)
    assert f["zone"] == "kestrel-mail.com" and f["domains"] == "kestrelfreight.com, kestrel.de"
    assert f["provider"].startswith("Hosted at Hetzner") and f["tier"] == "premium"


def test_a_fiverr_reply_to_m1_by_number_fills_the_vetting_answers():
    from relay_desk import intake
    asked = intake.numbered_questions(messages.library("fiverr")["M1"])
    assert len(asked) >= 11
    f = intake.parse(FIVERR_M1_REPLY, asked)
    assert (f["server_ip"], f["ssh_user"], f["zone"]) == ("203.0.113.10", "root", "kestrel-mail.com")
    assert f["port25_answer"] == "unknown" and f["rdns_answer"] == "panel" and f["owns_domain"] == "yes"
    assert (f["volume_w1"], f["volume_w4"], f["volume_m3"]) == ("200", "800", "1500")
    assert f["use_case"].startswith("Invoices") and f["list_source"].startswith("Customers")
    # and the order these fill is a clean one for screening
    o = order(**dict(f, platform="fiverr", port25_answer="yes"))  # the client then confirmed port 25 by message
    assert screening.screen(o, lookup_dns=False).verdict == "go"


def test_the_form_reads_a_fiverr_reply_when_fiverr_is_picked():
    from relay_desk.app import OrderForm, RelayDesk

    async def go():
        app = RelayDesk()
        async with app.run_test(size=(160, 60)) as pilot:
            form = OrderForm()
            app.push_screen(form)
            await pilot.pause()
            form.query_one("#f-platform").value = "fiverr"
            form.query_one("#paste").text = FIVERR_M1_REPLY
            form.fill()
            await pilot.pause()
            assert form.query_one("#f-zone").value == "kestrel-mail.com"
            assert form.query_one("#f-volume_m3").value == "1500"
    asyncio.run(go())
