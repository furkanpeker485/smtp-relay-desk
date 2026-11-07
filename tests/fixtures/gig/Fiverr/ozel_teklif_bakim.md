# Özel teklifler (Fiverr → mesajlaşma → Create an Offer)

## 1. Aylık bakım (teslimden sonra)

**Offer description:**
```
Monthly maintenance for your SMTP relay:
• SMTP relay and Ubuntu security updates (smtp-relay upgrade + apt), with a backup first
• Monthly check: smtp-relay verify, certificate expiry, backups, blacklist lookup of your IP
• Up to 2 small changes per month (new credential, new sending domain, DNS fix)
• Short written report after each check
Response within 1 business day. Emergencies outside the monthly check are quoted separately.
```
| Alan | Öneri |
|---|---|
| Price | $40 / ay (Fiverr'da "Subscription" seçeneği varsa aylık; yoksa tek seferlik, her ay yeni teklif) |
| Delivery | 30 gün |
| Revisions | 0 |

**Ne yaparsın:** ayda bir `sudo smtp-relay upgrade`, `sudo apt update && sudo apt upgrade -y`, `sudo smtp-relay verify`, mxtoolbox.com → Blacklist Check ile IP; sonuçları 5–6 satırlık bir raporla gönder.

## 2. Teslimden sonra tek seferlik iş (M9)

```
<What will be done, in one sentence>. Includes testing and an updated
section for your runbook.
```
| İş | Öneri fiyat |
|---|---|
| Ek gönderici domain (Cloudflare'de) | $20 |
| Ek gönderici domain (başka DNS sağlayıcısında) | $30 |
| Ek uygulama entegrasyonu | $30 |
| Sorun giderme (1 saate kadar) | $30 |
| Tunnel'dan VPN moduna geçiş | $120 |
| Sunucu taşıma (yeni sunucuya, yedekten) | $80 |
