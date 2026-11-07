<!--
Müşteriye giden IP ısınma planı (PDF §4: "a written 2-6 week IP warm-up schedule"). Her Postal teslimine eklenir.
<...> alanlarını doldur, bu yorumu sil, sonra PDF'e çevir: ../../Fiverr/03_Rehberler/kaynak/runbook-pdf.sh isinma_plani.md
Hedef günlük hacmi müşterinin tarama cevabından al (3. ay hacmi). Rakamlar yol göstericidir; sinyaller kötüyse yavaşla.
-->
# IP warm-up schedule: <company>

Prepared <date> · Relay `smtp.<company domain>` (`<public IP>`) · Target volume: **<N> emails/day** by month three

Your relay's configuration is complete and verified. What it doesn't have yet is **reputation**: mailbox providers
(Gmail, Outlook, Yahoo…) have never seen mail from this IP, so they watch it carefully. Reputation is earned by sending
a small, steady amount of wanted mail and growing it gradually. This schedule is the plan for that.

## The schedule

Send no more than this many emails per day. Start with your most engaged recipients (people who opened or clicked
recently), and keep a steady daily rhythm rather than bursts.

| Week | Emails per day | Who to send to |
|---|---|---|
| 1 | 50 → 200 | Your most engaged recipients only |
| 2 | 300 → 800 | Engaged recipients |
| 3 | 1,000 → 2,500 | Add recent customers |
| 4 | 3,000 → 6,000 | All opted-in recipients, still in steady batches |
| 5–6 | Double every 2–3 days up to **<N>** | Your normal mix |

Small senders (under ~1,000 emails a day) can usually complete the plan in 2–3 weeks; large ones take the full six.

## Watch these, and slow down if they turn

| Signal | Where | Keep it | If it's worse |
|---|---|---|---|
| Spam complaints | Google Postmaster Tools (Gmail) | under 0.1% (never above 0.3%) | Hold the volume flat for a week; send only to engaged recipients |
| Bounces | Postal panel → Messages | under 2% | Remove invalid addresses; check your list source |
| IP and domain reputation | Google Postmaster Tools | "High" or "Medium" | Hold the volume; don't push through "Low" |
| DMARC results | DMARC aggregate reports to `<rua address>` | SPF and DKIM pass for your own mail | Tell me: an unknown sender may be using your domain |

**Monitoring hooks set up for you:** <Google Postmaster Tools for `<domain>`: verified / to verify with the TXT record
in the runbook> · DMARC aggregate reports to `<rua address>`.

## What this plan does not do

It can't guarantee where a given provider files a given message: that depends on your recipients' engagement and your
content as well as on the IP. If a provider blocks or lists the IP, that is reputation work outside the configuration
warranty; the monitoring retainer covers watching for it.
