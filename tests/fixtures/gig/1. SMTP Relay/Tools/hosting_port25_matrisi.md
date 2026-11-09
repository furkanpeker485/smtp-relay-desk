# Sağlayıcıların port 25 ve rDNS matrisi

Kaynak: PDF §3 ve §10 (Gün 1–3: "build the hoster port-25 policy matrix"). Çoğu VPS sağlayıcısı giden port 25'i
varsayılan olarak kapatır; bu tek gerçek, Postal kurulumlarını teknik hatalardan çok daha sık öldürür. Müşterinin cevabını
(katalog formu soru 1–3, teklifteki sağlayıcı sorusu) **ödemeden önce** bu tabloyla karşılaştır.

## İki bağlantı, iki port: bu tablo hangisi için?

```
 Müşterinin uygulaması ──(1)──▶ Postal (müşterinin VPS'i) ──(2)──▶ Gmail / Outlook / …
                  587 + STARTTLS                     port 25, her zaman
```

- **(1) Uygulama → Postal:** müşteriye **587 + STARTTLS** öneriyoruz; 25 isteğe bağlı yedek (ofis ve ev ağları çoğu zaman
  25'i kapatır, 587'yi neredeyse hiç). Postal'da 587 kanıtlı: aracın kontrolleri, OpsTAG'in gerçek PoC sunucusu ve Postal'ın
  kendi kodu (2026-11-06). Bu tablo bununla **ilgili değil**.
- **(2) Postal → alıcının posta sunucusu:** posta sunucuları başka sunuculardan postayı **yalnızca port 25'te** kabul eder;
  587 sadece uygulamaların giriş yapıp gönderdiği porttur. Sağlayıcı giden 25'i kapatırsa Postal, uygulamalardan 587'de
  postayı alır ama **hiçbirini teslim edemez**. Bu tablo **bunun** için.

**Tek IPv4 (araç 1.2.0):** A, SPF (`ip4:`) ve rDNS hep sunucunun tek **sabit** genel IPv4'ünü gösterir ve posta yalnızca
ondan çıkar (araç, giden IPv6'yı port 25'te reddeder: Postal önce IPv6'yı dener, Gmail PTR'siz IPv6'yı geri çevirir).
AWS, Google Cloud ve Azure'da IP önceden ayrılmalı (Elastic IP / static external IP / static public IP), yoksa durdurup
başlatınca değişir. Diğer sağlayıcılar sunucu silinene kadar IP'yi korur.

**rDNS (PTR) da bağlantı (2) için:** Gmail ve Outlook, IP'nin adına geri döndüğünü (`<IP> → smtp.<alanadi>`) kontrol eder;
yoksa relay'i şüpheli sayar. Bu kaydı yalnızca IP'nin sahibi, yani sağlayıcı ayarlayabilir (panel ya da destek talebi);
müşterinin DNS'i ya da biz değil. Tablodaki "rDNS" sütunu sağlayıcıya göre nerede ayarlandığını gösterir.

Müşteriye giden her Upwork metninde bu iki uyarı aynı sözlerle var ("Two ports, two jobs" ve "One setting only your hoster
can make: reverse DNS"): `profil_smtp.md`,
`katalog/01_postal_relay.md` (açıklama, gereksinim 2, SSS), `katalog/03_pipeline.md` (açıklama, gereksinim 5),
`teklif_sablonu.md` (P.S.), `teslim_ekleri/teslim_notu.md` (25'in açık ve test edilmiş olduğu ve rDNS'in doğrulandığı
satırlar). rDNS için ayrıca katalog 1'de gereksinim 3 ve bir SSS var. Müşteriye hazır mesaj: `../Fiverr/03_Rehberler/Musteri_Mesajlari.md` → M4.

> **İlk sürüm, doğrulanmamış (2026-11-06):** satırlar genel bilgiden yazıldı ve sağlayıcılar politikalarını değiştirir. Bir
> müşteriye söylemeden önce sağlayıcının kendi belgesine bak ("Doğrula" sütunu) ve tarihi yaz.

| Sağlayıcı | Giden port 25 (bilinen durum) | Açtırma | rDNS (PTR) nasıl ayarlanır | Doğrula (sağlayıcı belgesinde ara) | Doğrulandı |
|---|---|---|---|---|---|
| Hetzner Cloud | Kapalı (25 ve 465; 587 açık) | İlk ay dolup ilk fatura ödendikten sonra destek talebi (limit request); kullanım ve hacim soruluyor, duruma göre | Panel: sunucu → Networking → IP → Reverse DNS | "Hetzner Cloud port 25 unblock" | 2026-11-09 (forum ve blog; resmî FAQ: docs.hetzner.com/cloud/servers/faq) |
| DigitalOcean | Kapalı | Genelde açılmıyor; bir SMTP servisi öneriyorlar | Otomatik: Droplet'in adı (adı `smtp.<alanadi>` yap) | "DigitalOcean SMTP port blocked" | |
| Vultr | Yeni sunucularda kapalı (resmî belge) | Destek talebi, kullanım anlatılır; hesap yaşına göre duruma göre | Panel: sunucu → Settings → IPv4 → Reverse DNS | "Vultr why is SMTP blocked" | 2026-11-09 (docs.vultr.com) |
| Linode (Akamai) | 2019-11-05 sonrası hesaplarda 25, 465 ve 587 kapalı (resmî belge) | Destek talebi; hesap bütünüyle incelenir; TLS ve opt-in şartı | Panel: Network → IP → Edit RDNS | "Akamai send email on the cloud computing platform" | 2026-11-09 (techdocs.akamai.com) |
| AWS EC2 | Kapalı/kısıtlı | "Remove email sending limitations" formu | Elastic IP → Update reverse DNS (önce A kaydı gerekir) | "EC2 port 25 throttling" | |
| Google Cloud | Her zaman kapalı | Açılmaz; bir SMTP servisi ya da 587/465 üzerinden relay | VM'in dış IP'sinde PTR (alan adı doğrulaması ister) | "GCP sending email port 25" | |
| Microsoft Azure | Çoğu abonelik türünde kapalı | Kurumsal sözleşmelerde açık; diğerlerinde açılmaz | Public IP'nin reverse FQDN'i (CLI / PowerShell) | "Azure outbound SMTP connectivity" | |
| Scaleway | Varsayılan kapalı | Kimlik doğrulamasından sonra konsoldan açılabilir | Konsol: IP → reverse | "Scaleway SMTP port" | |
| OVHcloud | **Kapalı** (resmî destek makalesi; üçüncü taraflar "açık" diyor, yanlış) | Belgede açtırma yolu net değil; destek | Panel: IP → Modify reverse | "OVHcloud how to optimize the sending of emails" | 2026-11-09 (support.us.ovhcloud.com) |
| Contabo | **Belirsiz**: raporlar çelişiyor (açık / destekle açıldı) | Kurulumdan hemen sonra test et; kapalıysa destek | Panel: Reverse DNS management | "Contabo port 25" | 2026-11-09 (yalnız forum; resmî belge yok) |

## Port 25 kapalıysa: iki standart çıkış yolu (PDF §3)

1. **E-postaya izin veren bir sağlayıcıya geçmek** (tablodaki "açık" ya da açtırılabilen satırlar).
2. **Relay'in önüne bir transactional SMTP servisi koymak:** Postal postayı 587 üzerinden o servise verir, servis de
   kendi ağından alıcılara port 25'te teslim eder. Bağlantı (2) değişir; (1) aynı kalır.

Müşteriye (İngilizce):

```
Before you order: your plan at [provider] blocks outbound port 25. Your apps would send to the relay
on port 587 without any problem, but the relay itself delivers to Gmail, Outlook and other mail servers
on port 25 only, so with it blocked your mail would be accepted but never delivered. Two standard
options: (1) [ask the provider to open it / move to a provider that allows it], or (2) have the relay
hand its mail to a transactional SMTP service on port 587, which then delivers it. Tell me which you
prefer and I'll quote it.
```

Teslim aracı da kurulumun başında giden port 25'i dener ve kapalıysa durur
(`../Fiverr/02_Teslimat_Kitleri/smtp-relay-cli/smtp-relay`, ön kontrol; müşteriye mesaj: `../Fiverr/03_Rehberler/Musteri_Mesajlari.md`).
