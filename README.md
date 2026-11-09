# Turnkey Flows · Relay Desk

A console app that runs every SMTP-relay order from Fiverr and Upwork in **five steps**, on **macOS, Linux and
Windows**. You press a button, read what it found, and paste the message it prepared to the client; it does the work on
the client's server over SSH and fills every document. Your orders follow you from laptop to laptop, encrypted.

## On any laptop

You need **Python 3.9+** and **git** (macOS: `brew install python git` · Linux: `sudo apt install python3 python3-venv
git` · Windows: python.org and git-scm.com; SSH comes with Windows 10/11).

```bash
git clone https://github.com/furkanpeker485/smtp-relay-desk.git
```
(git asks for your GitHub username, and for the password your GitHub token.) Then start it:

| macOS / Linux | Windows |
|---|---|
| `./smtp-relay-desk/relay-desk` | `smtp-relay-desk\relay-desk.cmd` |

The first start sets up its own Python environment. Everything else it fetches and updates by itself: the gig repo
(`smtp-relay-gig`: all of the freelance work; Relay Desk reads only its `1. SMTP Relay/` folder: `Tools/` for what every
order uses, and per order only that order's platform folder, `Upwork/` or `Fiverr/`), your encrypted data, and the app
itself.

### First run on a laptop (two screens, once)

1. **Sign in to GitHub.** A fine-grained token that can reach only your two repos; it goes into this laptop's
   keychain. The screen walks you through it; on [GitHub's token page](https://github.com/settings/personal-access-tokens/new):
   - **Token name** `Relay Desk · <this laptop>`, **Resource owner** `furkanpeker485`, **Expiration** 1 year.
   - **Repository access** → *Only select repositories* → pick `smtp-relay-desk` **and** `smtp-relay-gig` (the
     Repositories tab then shows 2).
   - **Permissions** → *Repositories* tab → **Add permissions** → search `Contents`, tick it, then change its row from
     *Read-only* to **Read and write**. *Metadata (Read-only)* is added by GitHub itself; leave it. Nothing else.
   - **Generate token**, copy it (`github_pat_…`), paste it into Relay Desk.
2. **Your passphrase.** On your first laptop you choose it and get a **recovery key**, shown once (keep it in your
   password manager, away from the laptop). On every other laptop you type the passphrase (or the recovery key) once.

From then on the laptop opens by itself and syncs on its own.

## Upwork and Fiverr

Both work end to end. An Upwork order uses only `1. SMTP Relay/Upwork/` (its messages, decline, delivery note, warm-up
plan, retainer offer), a Fiverr order only `1. SMTP Relay/Fiverr/` (its messages M1–M10, decline, custom offers); the
tests prove neither ever opens the other's files. **New order** reads either platform's page: Upwork's requirements, or
Fiverr's requirements page (hostname, sending domains, hoster, panel → package). On Fiverr, M1 asks the vetting questions
by number; paste the client's numbered reply into **Edit order → Fill from paste** (Platform: Fiverr).

## Your five steps

**Step by step, with pictures of every screen: [the Relay Desk guide (PDF)](docs/Relay-Desk-Guide.pdf)** ([Markdown](docs/guide.md)).

| # | You | Relay Desk does |
|---|---|---|
| 1 | **New order** (n): paste the client's requirements page, **Run** | Screens it (red flags → a polite decline; volume, provider's port 25 and rDNS, where DNS lives) and prepares the welcome, access and Cloudflare-token messages |
| 2 | **Edit order** with the access they sent, **Run** | Checks the server over SSH: Ubuntu 24.04, x86_64, memory, disk, the IP mail leaves from, port 25, rDNS |
| 3 | **Run** | Installs, onboards every sending domain, verifies, brings back the reports. Stopped for the client? **Continue** carries on where it stopped |
| 4 | **Run**, then upload the zip and paste the message on Fiverr / Upwork | Runbook, warm-up plan, delivery note, PDFs, one zip |
| 5 | **Run** after delivery (monthly for retainers) | Warranty date, retainer offer, the monthly server check |

**Recheck** (k) any time: port 25, rDNS and every DNS record, read-only. **Sync** (s) any time; it also syncs after
every step. Keys: n · r · k · a accept & continue · e edit · c copy · [ ] messages · o open folder · s sync · q quit.

What stays with you, on purpose: every click on Fiverr and Upwork (both forbid bots on accounts), talking with the
client, and what only the client can do (their hoster's port 25 and rDNS, their Cloudflare token).

## How your data is kept

- **Everything that leaves the laptop is encrypted** with AES-256-GCM under one random master key: every order (client
  answers, Cloudflare tokens, SMTP passwords, reports) and **your SSH key** (the one your clients' servers trust). The
  branch `smtp-relay-desk-data` of this repo holds only ciphertext; GitHub can't read it.
- **The master key is stored only wrapped:** by your passphrase (scrypt, slow on purpose), by the recovery key, and by
  each enrolled laptop's own key in its keychain (macOS Keychain, Windows Credential Manager, Linux Secret Service).
- **A new laptop must prove it's you** with your GitHub sign-in (GitHub's own two-step login) *and* your passphrase or
  recovery key. It then joins your device list, and **your other laptops announce it** ("New laptop added: …"), so
  you'd notice one that isn't yours.
- **On the laptop**, the working copy lives in `~/.relay-desk` (Windows: `%LOCALAPPDATA%\RelayDesk`), with secrets
  readable by you alone; keep the disk encrypted (FileVault, BitLocker, LUKS).
- **Lost a laptop?** On another one: change your passphrase, revoke that laptop's GitHub token on GitHub, and take its
  key off your clients' servers if you no longer trust it.

## Development

The guide: edit `docs/guide.md`, then `python docs/screens.py` (remakes the pictures from the real app, headless) and `python docs/build-guide.py` (the PDF).

```bash
python -m pip install -r requirements.txt -r requirements-dev.txt
python -m pytest -q tests
```

Tests use `tests/fixtures/gig` (a snapshot of the gig repo's texts) and never touch GitHub: the vault, a sync between
two laptops through a real git remote, the first-run screens and a restart, screening, every message, the runbook per
package, and the app headless. They run on macOS, Linux and Windows on every push.
