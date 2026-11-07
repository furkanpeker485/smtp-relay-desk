<!--
Her Upwork siparişinin teslim notu (Upwork → sipariş → Deliver work → mesaj). PDF §7: garanti ve yanıt süresi
yalnızca listelemede değil, her teslim notunda yazılı olmalı. PDF §4: her iddia teslim raporunda gösterilebilir olmalı.
Ekler: teslim aracının server-report.md'si (gizli alanlar çıkarılmış), her domain için <domain>_<app>.md,
runbook PDF'i (../../Fiverr/03_Rehberler/Runbook_Sablonu.md), ısınma planı PDF'i (isinma_plani.md), Mail-Tester ekran görüntüsü.
<...> alanlarını doldur, bu yorumu sil.
-->
Hi <Name>,

Your SMTP relay is delivered. Everything below is in the attached files.

What's done and verified
• Relay: smtp.<company domain> (<public IP>), Postal <version>, nightly backups
• DNS authentication for <domains>: SPF, DKIM 2048-bit, DMARC, MX, rDNS — all verified (smtp-relay verify: <N>/<N> checks)
• Outbound port 25 from the relay to recipient mail servers: open and tested (test message delivered to <test inbox, e.g. a Gmail address>)
• Reverse DNS: <public IP> → smtp.<company domain>, set by your hoster and verified
• Test sends with full headers: SPF, DKIM and DMARC pass (headers attached)
• Mail-Tester configuration score at handover: <score>/10 (screenshot attached)
• Your SMTP settings: one file per sending domain and application (attached); port 587 with STARTTLS — set it in every
  application

What happens next
• Follow the attached warm-up schedule: inbox placement builds as the new IP earns reputation over the next 2-6 weeks.
• Monitoring hooks: Google Postmaster Tools and DMARC reports to <rua address> (setup in the runbook).

Warranty and support
• 14-day configuration warranty, until <date + 14 days>: deployment or configuration defects, errors in DNS records I
  wrote, corrections to the runbook, and re-testing after hoster maintenance on my configuration.
• Not covered: IP reputation and blocklist listings, hoster policy changes or port re-blocks, your own edits to DNS,
  the server or application code, third-party outages, and new features.
• After the warranty: an optional monitoring retainer ($60-90/month: queue checks, blocklist watch, patching, one small
  change), or per-incident work at $45-65/hour, each under a separate Upwork contract.
• I reply within one business day, asynchronously. There is no emergency channel.

Thanks for the clear requirements — they made this a smooth build.
