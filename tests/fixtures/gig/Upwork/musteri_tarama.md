# Müşteri tarama ve kabul edilebilir kullanım

Kaynak: PDF §6. Yabancılar için posta altyapısı kurmak bu modelin en riskli işi: sunucu, müşterinin gönderdiği her şeyin
kaynağı olur ve tek bir spam gönderimi IP'yi haftalarca kara listede tutar, müşteri banlanırsa Upwork hesabında da iz
bırakır. Tarama bir asenkron mesaj ve iki gereksinim alanı tutar. **Reddedilen $120'lik sipariş, kara listedeki bir IP'den
ucuzdur.**

## Sipariş öncesi tarama soruları (her SMTP siparişinin gereksinim formuna)

Katalog formlarında hazır: `katalog/01_postal_relay.md`, `katalog/03_pipeline.md`. Teklif ve davetlerde mesajla sor:

```
• What will this server send, and for which business or product?
• Where do recipient addresses come from - describe the opt-in mechanism.
• What is the expected daily volume in week one, week four and month three?
• Who owns the sending domain, and who controls its DNS records?
• Has this domain or IP sent bulk mail before, and with what history?
```

## Kırmızı bayraklar (PDF §6, Table 6)

| Kırmızı bayrak | Ne yap |
|---|---|
| Satın alınmış, kiralanmış ya da kazınmış (scraped) alıcı listeleri | Siparişi reddet |
| "Spam filtrelerini aşmak" / "tespit edilmemek" dili | Siparişi reddet |
| Müşteri gönderen domain'in ya da DNS'inin sahibi olmayacak | Siparişi reddet |
| Hacim, anlatılan kullanımın çok üstünde | Başlamadan önce yazılı kullanım senaryosu iste |
| Kripto, çekiliş (giveaway) ya da affiliate-blast içerik | Siparişi reddet |

Reddederken (İngilizce):

```
Thanks for the details. I only build relays for opt-in, first-party email, and this use case falls
outside that, so I'll have to pass on this order. Good luck with your project.
```

## Kabul edilebilir kullanım maddesi (proje açıklamasına, PDF §6, olduğu gibi)

```
The relay is provided for lawful email only. The client confirms that all
recipients have opted in, that lists are not purchased or scraped, and that
sending complies with applicable law (including CAN-SPAM and GDPR). The relay
may not be used to send for third parties, to forward unsolicited bulk mail,
or to circumvent provider policies. Violation allows immediate suspension of
work and cancellation of the order; fees for completed configuration stages
remain due. This summary does not replace Upwork's Terms of Service.
```

Bu madde ilk siparişten **önce** listelemede olmalı (PDF §10, son paragraf).
