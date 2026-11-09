# Müşteri mesajları (hazır metinler)

Fiverr'da müşteriye gönderdiğin her şey burada, İngilizce ve kopyala-yapıştır hazır. Relay Desk bu dosyayı yalnız
Fiverr siparişleri için okur.
`<...>` kısımlarını doldur; `<` ve `>` işaretlerini de sil.

**Kural:** Müşteriden **asla Fiverr mesajında parola istemezsin.** Fiverr'ın kuralları ve güvenlik için SSH erişimini anahtarla al: müşteri senin public anahtarını sunucuya ekler. Cloudflare token'ı bir istisna: tek amaçlı ve kısıtlı bir anahtar olduğu için mesajla alınabilir, iş bitince müşteri onu silebilir (M10).

---

## M1. Sipariş başında: hoş geldin + sorular (her paket)

Müşteri numarayla cevaplar; cevabı Relay Desk'te **Edit order → Fill from paste**'e yapıştırırsın (Platform: Fiverr):
Desk numaraları bu mesajın sorularıyla eşleştirir. Soruların sözünü değiştirirsen anahtar kelimeleri koru.

```
Hi <name>, thanks for your order! To start, please answer these by number (a short line each is fine):

1. SSH access to the server (Ubuntu 24.04, x86_64, clean install): please add my public key (one line, safe to share):
     <SENİN ~/.ssh/id_ed25519.pub İÇERİĞİN>
   Command for your admin:  echo '<the line above>' >> ~/.ssh/authorized_keys
   Then send me the server IP and the username (root or a sudo user).
2. Who hosts your server (provider and plan)?
3. A Cloudflare API token (instructions in my next message, 2 minutes).
4. The relay domain on Cloudflare (the relay becomes smtp.<that domain>, e.g. smtp.yourcompany.com)?
5. Which domains will send mail (your apps' From domains; they can be on any DNS provider)?
6. Is outbound port 25 open on your server's plan? Yes / No / I don't know (many plans block it by default; I'll test it).
7. Can you set reverse DNS (PTR) for the server's IP with your hoster? Yes, in their panel / Yes, by ticket / I don't know.
8. What will this server send, and for which business or product?
9. Where do the recipient addresses come from (how do people opt in)?
10. What daily volume do you expect in week one, week four and month three?
11. Who owns the sending domains and their DNS?
12. Has this domain or IP sent bulk mail before? If yes, its history.

As soon as I have these, the server is ready within the delivery time.
```

## M2. Cloudflare API token oluşturma (her paket)

```
How to create the Cloudflare API token (2 minutes):
1. Log in to dash.cloudflare.com → top right: My Profile → API Tokens.
2. Click "Create Token" → at the bottom: "Create Custom Token" → "Get started".
3. Token name: smtp-relay. Permissions (two lines, use "+ Add more"):
     Zone | Zone | Read
     Zone | DNS  | Edit
4. Zone Resources: Include → Specific zone → <relay domain>.
   Add one more line for every sending domain you want me to set up
   (or choose "All zones" to keep it simple).
5. Continue to summary → Create Token → copy the token and send it to me.
The token can only read zone info and edit DNS records in those zones. You can delete it after
delivery (My Profile → API Tokens → ⋯ → Delete).
```

## M3. Giden port 25 kapalı (sağlayıcıya gönderilecek)

Araç bu metni sunucunun IP'siyle birlikte kendisi de yazdırır.

```
Your hosting provider blocks outbound port 25 on this server, which an SMTP
relay needs to deliver mail. Please open a ticket with them:

"Please remove the outbound TCP port 25 restriction for server IP <IP>.
 It runs an authenticated SMTP relay for our own company domain (<domain>),
 no bulk or marketing mail."

Most providers do this within a day. I'll continue as soon as it's open.
```
Sağlayıcıya göre not: Hetzner (ilk faturadan sonra panelden istenir), DigitalOcean/Vultr/Linode (destek talebiyle), AWS EC2 ("Request to remove email sending limitations" formu), Azure (çoğu abonelikte hiç açılmaz: müşteriye başka sağlayıcı öner).

## M4. Reverse DNS / PTR (her paket)

```
One setting only your hosting provider can change: the reverse DNS (PTR) of
the server's IP. Without it, Gmail and Outlook treat the relay as suspicious.

In your provider's control panel (usually under the server's Networking / IP
settings → "Reverse DNS"), please set:
    <IP>  →  <smtp.yourcompany.com>
If you can't find it, send the line above to their support.
```

## M5. VPN erişimi (sadece Premium / VPN modu)

```
The admin panel listens only on the server's VPN address, nothing on the
public IP. Please ask your network team to allow:

    Source: VPN subnet <VPN_CIDR>   →   Destination: <VPN_IP>   TCP 443

The panel will then open at https://web-panel.<smtp host> for VPN users.
```

## M6. Gönderici domain Cloudflare'de değil (her paket)

`smtp-relay onboard` bu tabloyu kayıtlarla birlikte yazdırır; aşağıdakine ekleyerek gönder.

```
Here are the DNS records for <domain>. Please ask whoever manages its DNS to
add them exactly as written:

<ARACIN YAZDIRDIĞI TABLO>

Important: if <domain> already has an SPF record (a TXT starting with v=spf1),
do not create a second one. Add "include:spf.<smtp host>" to the existing one.
Tell me when they're in; I'll verify them from the server.
```

## M7. Relay için Cloudflare'de domain yok (her paket)

Müşterinin DNS'i **taşınmaz**. Relay'e ayrı, küçük bir domain alınır.

```
No problem, your existing DNS stays exactly where it is. The relay just needs
one domain on Cloudflare, so its certificates renew automatically. The easiest
way is a separate, low-cost domain only for the relay (Cloudflare shows the
yearly price before you buy; common extensions cost a few dollars a year):

1. Create a free account at dash.cloudflare.com (if you don't have one).
2. Domain Registration -> Register Domains -> pick a name such as
   yourcompany-mail.com and buy it. It's on Cloudflare DNS automatically.
3. Create the API token (instructions below) for that domain.

The relay will then run as smtp.yourcompany-mail.com. Your apps still send
from your normal domains (e.g. @yourcompany.com); your DNS team only adds
four records I'll give you for each of them.
```

## M8. Teslim mesajı

```
Your SMTP relay is live 🎉

• Server: smtp.<your domain>  ·  ports 587 and 25  ·  authentication required
• Set STARTTLS in every application: the server also accepts a login without it, which would send the password unencrypted
• Attached: SMTP settings for each sending domain (username/password inside),
  the server report and the runbook.
• Admin panel: <TUNNEL: ssh -L 5000:127.0.0.1:5000 <user>@<IP>, then open
  http://127.0.0.1:5000>  <VPN: https://web-panel.<smtp host> on the VPN>
• Checks passed: <X/Y> (TLS, no open relay, SPF/DKIM/DMARC, backups).
• Backups run every night at 02:30 UTC and are kept for 14 days.

Please store the passwords in your password manager and delete this message's
attachments afterwards. You can now remove my SSH key and the Cloudflare token.
Need changes later, more domains or a maintenance plan? Just message me.
```

## M9. Teslimden sonra "bir sorum var" (destek ücretli)

```
Happy to help! Post-delivery work is outside the order, so I'll send you a
custom offer: <ne yapılacak, kısaca> — <süre>, <fiyat>.
Quick questions about the delivered settings are of course free.
```

## M10. Erişimi kaldırma hatırlatması (teslimle birlikte)

```
For security, once you've confirmed everything works:
1. Remove my SSH key: delete the line ending in "<anahtar yorumu>" from
   ~/.ssh/authorized_keys on the server.
2. Delete the Cloudflare token (My Profile → API Tokens → ⋯ → Delete).
```

## M11. (kaldırıldı)

"DNS migration to Cloudflare" ekstrası 19 Ekim 2026'da kaldırıldı: müşterinin DNS'ini taşımak bu hizmetin işi değil. Yerine **M7** (ayrı relay domain'i) ve **M6** (DNS ekibine 4 kayıt).

## Reddetme

Reddederken (İngilizce):

```
Thanks for the details. I only build relays for opt-in, first-party email, and this use case falls
outside that, so I'll have to pass on this order. Good luck with your project.
```

## Runbook support line

```
Changes after delivery (more domains, a maintenance plan) are available as a separate order: message me on Fiverr.
```
