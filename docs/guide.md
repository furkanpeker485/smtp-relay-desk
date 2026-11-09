# Relay Desk guide

Turnkey Flows · every Fiverr and Upwork SMTP-relay order in five steps, on macOS, Linux or Windows.

The pictures come from the real app (`python docs/screens.py` remakes them). The order in them, **Kestrel Freight**, is
an example client: steps 1, 4 and 5 ran for real; steps 2, 3 and the recheck need a client's server, so they show a
sample of what those steps report.

## The screen at a glance

![The main screen with one order](img/step2-checked.png)

| Part | What it tells you |
|---|---|
| **Top bar** | How many orders you have, how many **need you**, and the last **sync** (green: your encrypted copy on GitHub is up to date). |
| **Orders** (left) | One line per order: company, platform, package and price, and five dots, one per step (green done, half yellow waiting, red stopped). |
| **Stepper** (top) | The five steps of the selected order: **done** (green ✓), **up next** (orange number), **needs the client** (yellow !). |
| **Main button** | Always the next thing to do: **Run** a new step, **Continue** a step that stopped, **Run again** when all five are done. |
| **Findings** (middle left) | What the last step found: ✓ fine, ! needs attention, ✗ stops the order. |
| **Messages for the client** (bottom left) | Ready-to-send texts, already filled with the client's name, domains and IP. ◀ ▶ moves between them; **Copy** puts one on the clipboard. |
| **Log** (right) | Everything the step did, line by line; also saved in the order's `log.txt`. |
| **Keys** (bottom) | `n` new order · `r` run · `a` accept & continue · `k` recheck · `e` edit · `c` copy · `[` `]` messages · `o` open folder · `s` sync · `q` quit |

## First run on a laptop

You do this once per laptop. Before you start, you need **Python 3.9+**, **git** and **Google Chrome** (or Chromium or
Edge, for the PDFs).

```bash
git clone https://github.com/furkanpeker485/smtp-relay-desk.git
cd smtp-relay-desk
./relay-desk          # Windows: relay-desk.cmd
```

The first start builds Relay Desk's own Python environment, which takes about a minute.

### 1. Sign in to GitHub

![Step 1 of 2: Sign in to GitHub](img/first-1-signin.png)

1. Click **Open GitHub's token page**, and sign in to GitHub if it asks.
2. **Token name:** `Relay Desk · <this laptop>`. **Resource owner:** `furkanpeker485`. **Expiration:** 1 year.
3. **Repository access:** choose *Only select repositories* and pick both `smtp-relay-desk` **and** `smtp-relay-gig`.
   The *Repositories* count below it must then show **2**.
4. **Permissions:** on the *Repositories* tab, click **Add permissions**, type `Contents` in the search box and tick it.
   Close the list. On the **Contents** row, change *Read-only* to **Read and write**. GitHub adds *Metadata (Read-only)*
   by itself; leave it there. Add nothing else, and leave the *Account* tab at 0.
5. Click **Generate token**, copy it (it starts with `github_pat_`), paste it into Relay Desk, then click **Connect**.

The token goes into this laptop's keychain and is never shown again. Relay Desk then fetches the gig repo (its `1. SMTP Relay/` folder: every text
it sends) and your encrypted data by itself.

### 2. Your passphrase (first laptop only)

![Step 2 of 2: your passphrase](img/first-2-passphrase.png)

Choose a passphrase of at least 12 characters. A short sentence you'll remember works well. It encrypts your orders,
your clients' secrets and your SSH key before anything reaches GitHub. Nobody can open your data without it, GitHub
included. Click **Create**.

![Your recovery key, shown only once](img/first-3-recovery.png)

Next comes your **recovery key**, which is shown only once. It is the only way back in if you forget the passphrase.
Put it in your password manager, away from this laptop, then click **I've saved it**. *(The key in the picture is a
made-up example.)*

### On every other laptop: prove it's you

![New laptop: prove it's you](img/first-4-new-laptop.png)

After the GitHub sign-in, a new laptop asks for your passphrase (or the recovery key) once. It then joins your device
list, and your other laptops show **"New laptop added: …"**. If you didn't add one, change your passphrase straight
away.

After the first run, the laptop opens Relay Desk by itself and syncs on its own.

## A new order, step by step

![No order yet](img/order-0-empty.png)

### Step 0: create the order

1. Accept the order on Fiverr or Upwork, and open the client's **requirements page** (the client's answers to your questions).
2. In Relay Desk, press **n** (or click **+ New order**).
3. Select everything on the requirements page, copy it, and paste it into the big box at the top.

    ![New order: paste the client's answers](img/order-1-paste.png)

4. Click **Fill from paste**. Relay Desk matches each answer to its question and fills the fields: hoster and plan,
   port 25, reverse DNS, relay domain, sending domains, volumes, server IP and SSH user.

    ![The fields, filled from the paste](img/order-2-filled.png)

5. **Check every field**, then fill what the page doesn't have:
    - **Platform** and **Package**.
    - The **client's first name** and **company**.
    - The **application name** for the SMTP login (for example `erp`).
    - The **DMARC report address**.
    - The **Cloudflare API token**, if the client has sent it already.
6. Click **Save**. The order appears on the left, with step 1 **up next**.

    ![The order is created](img/order-3-created.png)

### Step 1: Screen the order

**You:** press **r** (or click **▶ Run: Screen the order**).

**Relay Desk** checks:

- the answers, for red flags (bought lists, bulk promotion, a domain the client doesn't own);
- the volumes;
- the **hoster's port 25 and reverse-DNS rules**, from the port-25 matrix;
- where each domain's DNS lives.

Then it prepares the messages:

- **M1 · Welcome and what I need:** SSH access (with your public key to add), a Cloudflare API token, the relay
  domain, and confirmation that the client's hoster allows outbound port 25.
- **M2 · Cloudflare API token:** how the client makes the token, click by click.

![Step 1: the findings, and M1 ready to copy](img/step1-screened.png)

![The second message, M2: how to make the Cloudflare token](img/step1-m2.png)

What the step can end with:

| State | Why | What you do |
|---|---|---|
| **done** | No red flags, nothing to ask. | Send the messages. |
| **needs the client** (!) | Something must happen first. In the picture, Hetzner blocks port 25 on new accounts, so the client asks Hetzner to open it. | Send the messages, and ask the client to do what the finding says. |
| **blocked** (✗) | A red flag. | Send the polite decline it prepares, and don't take the order. |

**You:**

1. For each message, click **Copy** and paste it to the client on Fiverr or Upwork. Use ◀ ▶ to move between messages.
2. When the client replies with the access and the token, press **e** (**Edit order**) and add the server IP, the SSH
   user and the Cloudflare token.
3. Once what the step waited for is settled (here, the client has asked the hoster for port 25), press **a**
   (**Accept & continue**). Step 2 checks it on the server anyway.

### Step 2: Check the server

**You:** press **r**.

**Relay Desk** logs in over SSH with your key (M1 gave the client your public key), and checks:

- Ubuntu 24.04 and x86_64;
- memory and disk;
- the IP mail really leaves from;
- outbound **port 25**;
- **reverse DNS**.

![Step 2 done: the server's findings, and M4 for the hoster](img/step2-checked.png)

If something is missing, it gives you the message for it:

- **Port 25 is still blocked:** the step waits and gives you **M3**, the request for the hoster.
- **Reverse DNS isn't set yet:** you get **M4**, the exact line for the hoster. The build can still start, and its
  final check looks again.

### Recheck, any time

**You:** press **k** (or click **Recheck**) whenever the client says "done": port 25 opened, reverse DNS set, DNS
records added.

**Relay Desk** checks port 25, the reverse DNS and every DNS record. It only reads; it changes nothing. For each thing
still missing, it gives you the message to send.

![A recheck: one domain still misses two records](img/recheck.png)

When the build was waiting only for these, a recheck that finds everything in place marks the build done by itself.

### Step 3: Build the relay

**You:** press **r**. This is the longest step; the log shows each command as it runs.

**Relay Desk** runs the delivery tool on the server:

1. **install** Postal, with its TLS certificate;
2. publishes the relay's own DNS records on Cloudflare;
3. **onboards** every sending domain (SPF, DKIM, return-path, DMARC);
4. **verifies** everything;
5. brings the reports back to the order's `handoff/` folder.

![Step 3 done: 19 of 19 checks passed](img/step3-built.png)

If it stops for the client (a missing DNS record on a domain that isn't on Cloudflare, or reverse DNS), it gives you
the message (**M6** with the exact records, or **M4**). When the client confirms, press **Continue**: it carries on where it
stopped and doesn't start again.

### Step 4: Hand over

**You:** press **r**.

**Relay Desk** makes the client's package, one zip with:

- the **runbook PDF** for the client's package;
- the **warm-up plan** (Upwork);
- the SMTP details for each domain;
- the **delivery message**.

![Step 4: the package, and the blanks to fill](img/step4-handover.png)

**You:**

1. If it lists blanks (for example the **Mail-Tester score** or your **test inbox**), press **e** to fill them, or edit
   the files in `delivery/`. Then press **Continue**.
2. Press **o** (**Open folder**). Upload the zip to Fiverr or Upwork, and paste the **delivery message** with it.
3. Send **M10 · Remove my access afterwards**.

### Step 5: Aftercare

**You:** press **r** after delivery (Upwork: during the 14-day warranty; retainers: once a month, with **Run again**).

**Relay Desk** shows the **warranty date** and the **retainer offer** (Upwork), or the **maintenance offer** and **M9**
(Fiverr). For a retainer, it also runs the monthly check on the server.

![Step 5: the warranty and the retainer offer](img/step5-aftercare.png)

## What stays with you

You do these yourself, on purpose:

- **Every click on Fiverr and Upwork**: accepting, messaging, uploading, delivering. Both platforms forbid bots on
  accounts.
- **Talking with the client.**
- **Anything only the client can do:** asking the client's hoster for port 25 and reverse DNS, and creating the client's
  Cloudflare token.

## Your data

- **Every order is encrypted** (AES-256-GCM) before it leaves the laptop, and so is your SSH key. The
  `smtp-relay-desk-data` branch holds only ciphertext.
- Relay Desk **syncs after every step**, and whenever you press **s**. On another laptop, your orders come back just
  as you left them.
- **Lost a laptop?** On another one:
    1. Change your passphrase.
    2. Revoke that laptop's GitHub token on GitHub.
    3. If you no longer trust the lost laptop, take its key off your clients' servers.
