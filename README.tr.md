[English](README.md) | Türkçe

# Kurpy

Kendi mesajlarına yazdığın Python kodunu çalıştıran bir Telegram userbot’u. Kod içeren bir mesaj gönder ya da düzenle; Kurpy kodu, çıktısını ve sonucu aynı mesajda gösterir.

```text
2 ** 10

Sonuç
1024
```

**Dokümantasyon: https://suphiozturk8.github.io/kurpy/** (Türkçe ve İngilizce; tüm komutlar, ayarlar ve güvenlik notları)

## Hızlı başlangıç

Python 3.12+ ve [my.telegram.org](https://my.telegram.org) üzerinden alınmış `api_id` / `api_hash` gerekir.

```bash
git clone https://github.com/Suphiozturk8/kurpy && cd kurpy
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python -m kurpy
```

Sonra herhangi bir sohbette `help()` yaz.

## Uyarı

Kurpy kodu, onu başlatan kullanıcının yetkileriyle çalıştırır; `data/` klasörü Telegram oturumunu tutar. Gizli tut. Ayrıntılar [dokümantasyonda](https://suphiozturk8.github.io/kurpy/).

## Lisans

MIT, [TGPy](https://github.com/tm-a-t/TGPy) projesinden türetilmiştir. [LICENSE](LICENSE) dosyasına bak.
