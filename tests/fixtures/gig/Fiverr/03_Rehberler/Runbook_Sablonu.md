<!--
Runbook şablonu (müşteriye gider, İngilizce).
Kullanım: kopyala → <...> alanlarını doldur → etikete göre bölümleri bırak:
  [Basic]    : Basic, Standard ve Premium'da kalır
  [Standard] : Standard ve Premium'da kalır
  [Premium]  : sadece Premium
Etiketleri ve bu yorumu teslimden önce sil. PDF: kaynak/runbook-pdf.sh runbook.md
Şemalar (![...](kaynak/runbook-figures/*.svg)) PDF'te müşterinin değerleriyle kendiliğinden dolar.
-->

# SMTP Relay Runbook — <Company>

Prepared <date> · Server `<smtp host>` · Postal <version> · Mode: <SSH tunnel | VPN>

## 1. What you have [Basic]

A private, authenticated SMTP relay for your applications. Your systems hand their outgoing
e-mail to `<smtp host>`; the relay signs it (DKIM) and delivers it to Gmail, Outlook and every
other mail provider. It does not store mailboxes and does not receive mail for your users.

![How your mail travels: from your applications, through the relay, to every inbox](kaynak/runbook-figures/mail-flow.svg)

| | |
|---|---|
| Server | `<smtp host>` (`<public IP>`), Ubuntu 24.04 |
| Ports open to the internet | 25, 587 (SMTP), 22 (SSH<restricted to …>) |
| Admin panel | <tunnel: only through an SSH tunnel — see §3> <vpn: https://web-panel.<smtp host>, VPN only> |
| Install path | `/opt/smtp-relay` (Docker Compose, <6|7> containers) |
| Certificates | Let's Encrypt, renewed automatically (checked every 12 h) |
| Backups | every night 02:30 UTC → `/opt/smtp-relay/backups`, 14 days kept |

## 2. Sending settings [Basic]

| Setting | Value |
|---|---|
| SMTP host | `smtp.<company domain>` |
| Port | 587 (STARTTLS). 25 also works |
| Encryption | **Set every application to STARTTLS.** The server offers it but also accepts a login without it, which would send the password unencrypted. |
| Authentication | required (LOGIN / PLAIN) |
| Username / password | per application, see the attached `<domain>_<app>.md` files |
| From address | any address at an onboarded domain |
| Max message size | 14 MB |

Onboarded sending domains:

| Domain | Username | DNS status at delivery |
|---|---|---|
| <domain> | `<org>/<app>` | SPF ✓ DKIM ✓ Return-path ✓ DMARC ✓ |

## 3. Admin panel [Basic]

<TUNNEL>
The panel is not reachable from the internet; it only listens inside the server. You open it
through an **SSH tunnel**: one command that carries the panel securely from the server to your
computer. Nothing needs to be installed. You need the same SSH access you use to log in to the server.

![How the SSH tunnel brings the panel to your computer](kaynak/runbook-figures/tunnel.svg)

This is the command (already filled in for your server):

```
ssh -L 5000:127.0.0.1:5000 <user>@<public IP>
```

**Mac or Linux**

1. Open **Terminal**.
2. Run the command above. The first time it asks "Are you sure you want to continue connecting?": type `yes`.
3. Leave this window open. In your browser, go to **http://127.0.0.1:5000**.

**Windows 10 / 11**

1. Open **PowerShell** (Start menu → type "PowerShell").
2. Run the same command and leave the window open.
3. In your browser, go to **http://127.0.0.1:5000**.

(If you use PuTTY instead: Connection → SSH → Tunnels → Source port `5000`, Destination
`127.0.0.1:5000` → Add, then connect to `<public IP>` as usual.)

Log in with `<admin e-mail>` (password handed over separately). When you're done, close the
terminal window: the panel becomes unreachable again.

**Firewall:** only SSH (TCP 22) has to be reachable from your computer to the server. The panel
travels inside that encrypted SSH connection; port 5000 is never opened on any firewall.

| If you see | It means |
|---|---|
| `bind: Address already in use`, or the browser shows an AirPlay/403 page | On Macs, **AirPlay Receiver** uses port 5000. Turn it off: System Settings → General → AirDrop & Handoff → AirPlay Receiver → off, then run step 2 again |
| `Permission denied (publickey)` | Your SSH key isn't on the server; ask whoever manages the server to add it |
| Browser: "can't connect" | The terminal window was closed, or the SSH login didn't finish; run step 2 again |
</TUNNEL>

<VPN> [Premium]
Connect to the VPN and open https://web-panel.<smtp host> (standard HTTPS, port 443; no port
number needed). Login: `<admin e-mail>`.

![How the VPN reaches the panel](kaynak/runbook-figures/vpn.svg)

The panel listens only on `<VPN IP>:443`; nothing is exposed on the public IP. The only network
rule needed is VPN subnet → `<VPN IP>` TCP 443 (see §10).
</VPN>

What you'll use the panel for (the pictures come from a test installation of the same Postal version; yours
shows your own domains and messages):

**Messages:** every message your applications sent, newest first, with its status (SENT, a bounce, or a retry
still to come). Click one for its full delivery log: which mail server accepted it, and when.

![Messages: every message and its delivery status](kaynak/runbook-figures/panel-messages.jpg)

**Credentials:** one SMTP login per application. Create a new one, or revoke one that leaked, and the others keep
sending.

![Credentials: one login per application (the password itself is hidden in this picture)](kaynak/runbook-figures/panel-credentials.jpg)

**Domains:** each sending domain and its DNS checks. SPF, DKIM and Return Path must be green. MX stays grey or red,
and that's expected: the relay only sends, it doesn't receive mail for the domain.

![Domains: SPF, DKIM and Return Path green for the sending domain](kaynak/runbook-figures/panel-domains.jpg)

**Suppressions:** addresses that bounced for good. The relay stops sending to them, which protects your reputation
with Gmail and Outlook. Empty is the normal state.

![Suppressions: empty, as it should be](kaynak/runbook-figures/panel-suppressions.jpg)

## 4. Everyday commands (on the server) [Basic]

```
sudo smtp-relay                 # menu
sudo smtp-relay status          # containers, health, certificate expiry, last backup
sudo smtp-relay verify          # full check (TLS, open-relay test, DNS, PTR, backups)
sudo smtp-relay onboard         # add a sending domain / application credential
sudo smtp-relay backup          # backup now
cd /opt/smtp-relay && sudo docker compose logs -f --tail 50 worker   # live delivery log
```

## 5. DNS records [Standard]

![Which DNS records live where, and what each one does](kaynak/runbook-figures/dns.svg)

Relay records (zone `<relay domain>`, all DNS-only):
```
<paste the "Relay DNS records" block from server-report.md>
```
Per sending domain: see each `<domain>_<app>.md`. Rules: one SPF record per domain (merge, never add a
second); keep the DKIM record exactly as given; `rp.<domain>` must stay a CNAME.

## 6. Deliverability check at delivery [Standard]

![What every receiving server checks before it puts your message in the inbox](kaynak/runbook-figures/checks.svg)

| Domain | SPF | DKIM | DMARC | mail-tester |
|---|---|---|---|---|
| <domain> | PASS | PASS | PASS | <x>/10 |

<screenshots>

Recommendation: after 2–4 weeks without problems, tighten DMARC from `p=none` to `p=quarantine`.

## 7. Backup and restore [Standard]

![Nightly backups: 14 kept on the server, copied off by you](kaynak/runbook-figures/backup.svg)

Nightly at 02:30 UTC: full database dump + configuration, 14 days kept in `/opt/smtp-relay/backups`.
Copy them off the server regularly (your backup system, or `scp`).

Restore the database (takes a safety backup first, then verifies):
```
sudo smtp-relay restore                                   # latest dump
sudo smtp-relay restore /opt/smtp-relay/backups/db_<date>.sql.gz
```
Full rebuild on a new server: install Ubuntu 24.04, copy `smtp-relay` and the newest
`files_<date>.tar.gz` + `db_<date>.sql.gz`, extract the files archive into `/opt/smtp-relay`
(`sudo mkdir -p /opt/smtp-relay && sudo tar xzf files_<date>.tar.gz -C /opt/smtp-relay`).
If the IP changed, set the new `PUBLIC_IP=` in `/opt/smtp-relay/relay.conf` and update the PTR.
Then `sudo bash smtp-relay deploy` (keeps passwords and keys, updates DNS) and
`sudo smtp-relay restore <db file>`.

## 8. Updates [Standard]

```
sudo smtp-relay upgrade          # latest Postal 3.x: backup → pull → migrate → restart → verify
sudo smtp-relay upgrade 3.x.y    # a specific version
```
Ubuntu security updates: `sudo apt update && sudo apt upgrade` monthly, then `sudo smtp-relay verify`.

## 9. Troubleshooting [Standard]

| Symptom | Check | Fix |
|---|---|---|
| App gets "authentication failed" | username is `<org>/<app>`, port 587, STARTTLS | create a new credential in the panel |
| App can't connect | `nc -vz <smtp host> 587` from the app server | firewall between app and relay |
| Mail goes to spam | `sudo smtp-relay verify` (PTR, DNS); message headers: SPF/DKIM/DMARC | fix the failing record; new domains/IPs need a few days of normal volume |
| Messages stay "Pending" | `docker compose logs worker` | outbound port 25 blocked by the provider, or recipient server greylisting (retries automatically) |
| Certificate warning | `sudo smtp-relay status` (expiry) | `cd /opt/smtp-relay && sudo docker compose logs certbot`; Cloudflare token still valid? |
| A container is restarting | `sudo smtp-relay status` | `cd /opt/smtp-relay && sudo docker compose logs <name>`; `sudo docker compose up -d` |

## 10. Network team [Premium]

![The only network rules the relay needs](kaynak/runbook-figures/network.svg)

| Rule | Source | Destination | Port |
|---|---|---|---|
| Admin panel | `<VPN CIDR>` | `<VPN IP>` | TCP 443 |
| Applications → relay | `<app subnets>` | `<public IP or internal IP>` | TCP 587 |
| Relay → internet | `<public IP>` | any | TCP 25 (outbound) |

Add another VPN subnet: `sudo ufw allow from <subnet> to any port 443 proto tcp`.
VPN IP change: set `VPN_IP=` in `/opt/smtp-relay/relay.conf`, run `sudo FORCE=1 smtp-relay deploy`
(updates Caddy, firewall and the DNS record), then update the firewall rule above.

## 11. Emergency panel access (VPN down) [Premium]

On an admin laptop:

1. Add `127.0.0.1 web-panel.<smtp host>` to the hosts file (`/etc/hosts`, or
   `C:\Windows\System32\drivers\etc\hosts`).
2. `ssh -L 8443:<VPN IP>:443 <user>@<public IP>`
3. Browse to https://web-panel.<smtp host>:8443. Remove the hosts line afterwards.

## 12. Support

The deployment is complete and handed over. Changes, new domains, maintenance or incident help
are available as a separate order: message me on Fiverr.
