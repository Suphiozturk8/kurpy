[English](README.md) | Türkçe

# Kurpy

Kurpy, kendi mesajlarınıza yazdığınız Python kodunu çalıştıran bir Telegram userbot'udur. Kod içeren bir mesaj gönderdiğinizde ya da mesajı düzenlediğinizde Kurpy mesajı yeniden yazar; kodu, çıktısını ve sonucunu aynı mesajda gösterir.

> **Durum:** Kurpy aktif olarak geliştiriliyor (sürüm 1.2.0). Komutlar ve ayarlar sürümler arasında değişebilir.

## İçindekiler

- [Ne işe yarar](#ne-işe-yarar)
- [Gereksinimler](#gereksinimler)
- [Kurulum](#kurulum)
- [Kurpy'yi ilk kez çalıştırma](#kurpyyi-ilk-kez-çalıştırma)
- [Arka planda çalıştırma](#arka-planda-çalıştırma)
- [Kullanım](#kullanım)
- [Komut başvurusu](#komut-başvurusu)
- [Modül yazma](#modül-yazma)
- [Yapılandırma](#yapılandırma)
- [Veri klasörü](#veri-klasörü)
- [Güvenlik notları](#güvenlik-notları)
- [Proje yapısı](#proje-yapısı)
- [Sorun giderme](#sorun-giderme)
- [Katkıda bulunma](#katkıda-bulunma)
- [Lisans](#lisans)

## Ne işe yarar

Kurpy, Telegram'a bot olarak değil, kendi hesabınızla bağlanır. Gönderdiğiniz her mesaja bakar; mesaj Python koduna benziyorsa kodu Kurpy'nin çalıştığı bilgisayarda çalıştırır:

```text
2 ** 10

Sonuç
1024
Süre: 0.001 sn
```

`merhaba dünya` gibi düz cümleler çalıştırılmaz, yani normal şekilde yazışmaya devam edebilirsiniz.

Başlıca özellikler:

- **Sohbette kod:** en üst düzeyde `await`, mesajlar arasında korunan değişkenler, uzun süren kodda canlı çıktı önizlemesi ve Kurpy'nin kendi iç adımlarını gizleyen sade hata görünümü.
- **Zengin çıktı:** görseller, matplotlib grafikleri, pandas tabloları (büyükse CSV olarak) ve dosya olarak gönderilen uzun çıktılar.
- **Hazır komutlar:** terminal komutları, dosya yükleme ve indirme, mesaj temizleme, sohbet ve sistem bilgisi, paket kurma, kod denetimi, biçimlendirme, süre ölçümü ve profil çıkarma.
- **Otomasyon:** belirli aralıklarla ya da cron zamanlamasıyla çalışan görevler (`"hafta içi 08:30"` gibi kolay yazımlarla) ve gelen mesajlarda, bahsedilmelerde ya da yanıtlarda çalışan tetikleyiciler.
- **Yeniden kullanım:** kod parçaları, takma adlar, kod geçmişi, her açılışta çalışan kalıcı modüller ve GitHub'dan modül kurma.
- **Güvenlik:** çıktıda gizlenen gizli değerler, yıkıcı işlemlerden önce onay adımı, telefon numarası gizleme ve çıktı, süre ve bellek sınırları.
- **İki dil:** arayüz ve yerleşik yardım Türkçe ve İngilizce olarak kullanılabilir.

## Gereksinimler

| Gereksinim | Ayrıntı |
| --- | --- |
| Python | 3.12 veya daha yeni (3.12 ve 3.14 ile test edildi) |
| Telegram | Bir hesap ve [my.telegram.org](https://my.telegram.org) üzerinden alacağınız kendi `api_id` / `api_hash` değerleriniz |
| İşletim sistemi | Linux üzerinde test edildi. macOS, Windows ve Android (Termux) kodda ele alınıyor ancak testlerin kapsamında değil. |
| Bağımlılıklar | [Kurigram](https://github.com/kurigram-org/kurigram) (Telegram istemcisi) ve [PyYAML](https://pypi.org/project/PyYAML/) |

## Kurulum

Kurpy kaynak kodun bulunduğu klasörden çalışır ve verilerini kodun yanındaki `data` klasöründe tutar.

```bash
git clone https://github.com/Suphiozturk8/kurpy
cd kurpy
python3 -m venv .venv            # python3 eskiyse python3.12 veya daha yenisini kullanın
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

İsteğe bağlı: Kurigram, hızlandırılmış bir şifreleme kütüphanesi kurulu değilse açılışta uyarı verir. `fast` ekini kurmak uyarıyı kaldırır ve bağlantıyı hızlandırır:

```bash
pip install "kurigram[fast]"
```

Depoyu klonlamak yerine Kurpy'yi bir komut olarak da kurabilirsiniz. Kurulu kopya verilerini kullanıcı veri klasörünüzde tutar ([Veri klasörü](#veri-klasörü) bölümüne bakın) ve `update()` kullanamaz:

```bash
pipx install git+https://github.com/Suphiozturk8/kurpy
kurpy
```

## Kurpy'yi ilk kez çalıştırma

```bash
python -m kurpy
```

Kurulum sırasıyla şunları sorar:

1. Arayüz dili (Türkçe veya English).
2. `api_id` ve `api_hash` değerleriniz. Bunları [my.telegram.org](https://my.telegram.org) → *API development tools* bölümünden oluşturabilirsiniz; uygulama başlığı ve kısa ad olarak istediğinizi yazabilirsiniz.
3. Telefon numaranız, Telegram'ın gönderdiği giriş kodu ve açıksa iki adımlı doğrulama parolanız.

Ardından Kurpy başlar ve terminale `Kurpy çalışıyor. Durdurmak için Ctrl+C tuşlarına basın.` yazar. Sonraki açılışlarda kurulum atlanır. Kurpy'yi `Ctrl+C` (veya `SIGTERM`) ile durdurabilirsiniz.

İlk giriş etkileşimli bir terminal gerektirir. Sonrasında Kurpy'yi systemd, tmux veya screen gibi herhangi bir süreç yöneticisiyle çalıştırabilirsiniz.

## Arka planda çalıştırma

İlk giriş etkileşimli bir terminal gerektirir. Sonrasında Kurpy gözetimsiz çalışabilir. Depoda bir `Dockerfile`, bir `docker-compose.yml` ve `deploy/kurpy.service` içinde örnek bir systemd birimi bulunur.

Docker ile bir kez giriş yapın, Kurpy çalışıyor yazınca `Ctrl+C` ile durdurun ve ardından arka planda başlatın. Veriler `kurpy-data` biriminde (volume) durur:

```bash
docker compose run --rm kurpy
docker compose up -d
```

systemd ile `deploy/kurpy.service` dosyasını kopyalayın, `User`, `WorkingDirectory` ve `ExecStart` değerlerini kendi kurulumunuza göre değiştirin ve etkinleştirin:

```bash
sudo cp deploy/kurpy.service /etc/systemd/system/
sudo systemctl enable --now kurpy
```

## Kullanım

Herhangi bir sohbete Python kodu içeren bir mesaj gönderin. Kurpy yalnızca sizin gönderdiğiniz mesajlara tepki verir; iletilen mesajlar ve botlar aracılığıyla gönderilen mesajlar bunun dışındadır. Kodu yeniden çalıştırmak için mesajı düzenlemeniz yeterlidir.

```python
await msg.reply('Merhaba')
```

```python
import asyncio

for i in track(range(5)):
    await asyncio.sleep(1)
```

Mesaj kuralları (`kod;`, `// metin`, `cancel()`, `stop()` ve diğerleri) ile kodunuzda kullanabileceğiniz adlar (`msg`, `orig`, `client`, `ctx`, `exc`, `Out`) aşağıdaki komut başvurusunda listelenir.

3000 karakterden uzun çıktılar `output.txt` dosyası olarak gönderilir, mesajda yalnızca bunu belirten bir not kalır. Yerleşik yardım için herhangi bir sohbete `help()`, tek bir kategori veya komut için `help("konu")` yazın.

## Komut başvurusu

Komut listesi yerleşik yardımdan (`help()`) üretilir, bu yüzden her zaman `help()` ile aynıdır.

## Modül yazma

Modül tek bir Python dosyasıdır. `data/modules` klasörüne koyun ya da GitHub'dan `modules.install("sahip/depo")` ile kurun. Dosya, `name` değerini taşıyan bir YAML docstring ile başlar (`priority` isteğe bağlıdır, küçük sayılar önce yüklenir) ve kullanıcıların çağırabileceği adları dışa aktarır:

```python
"""
name: hello
"""


def hello(who='world'):
    return f'Hello, {who}!'


__all__ = ['hello']
```

Bir modülü paylaşmak için:

- Dosyayı herkese açık bir GitHub deposuna koyun ve depoya kısa bir açıklama yazın.
- Depoya `kurpy-module` konusunu (topic) ekleyin, böylece `modules.search()` onu bulur.
- İnsanlara `modules.install("sahip/depo")` ile kurmalarını söyleyin. Hiçbir şey çalışmadan önce kodun önizlemesini görür ve onaylarlar.

## Yapılandırma

Ayarlar `data/config.yml` dosyasında tutulur. Sohbetten `settings("anahtar", değer)` ile değiştirebilir, `settings("anahtar", reset=True)` ile varsayılana döndürebilir veya `settings.edit()` ile adım adım düzenleyebilirsiniz.

| Ayar | Varsayılan | Açıklama |
| --- | --- | --- |
| `core.language` | `tr` | Arayüz dili: `tr` veya `en`. |
| `core.log_level` | `INFO` | Günlük seviyesi: `DEBUG`, `INFO`, `WARNING`, `ERROR` veya `CRITICAL`. |
| `core.initial_edit_delay` | `0` | Mesaj "çalışıyor" olarak işaretlenmeden önce beklenecek saniye. |
| `core.eval_timeout` | `0` | Kod, görev ve tetikleyiciler için saniye cinsinden süre sınırı (`0` = sınır yok). |
| `core.shell_timeout` | `60` | `sh()`, `py()` ve `isolated()` için saniye cinsinden varsayılan süre sınırı. |
| `core.mask_phone` | `true` | Çıktıdaki telefon numaranızı sahte bir numarayla değiştirir. |
| `core.mask_saved_messages` | `false` | Gizli değerleri ve telefon numaranızı Kayıtlı Mesajlar'da da gizler. Varsayılan olarak yalnızca başka sohbetlerde gizlenir, çünkü Kayıtlı Mesajlar'ı yalnızca siz görürsünüz. |
| `core.pretty_output` | `true` | Uzun sözlük ve listeleri girintili JSON olarak gösterir. |
| `core.confirm_dangerous` | `true` | Yıkıcı terminal komutlarından, 20'den fazla mesajlık `purge()` işleminden ve `downloads.clear()` komutundan önce `yes()` onayı ister. Uzak modül kurulumu her zaman onay ister. |
| `core.max_output_kb` | `1024` | Bir çalıştırmada izin verilen ekran çıktısı (KB); aşılırsa kod durdurulur (`0` = sınır yok). |
| `core.shell_max_kb` | `2048` | `sh()`, `py()`, `isolated()` ve `pip` çıktısından saklanan miktar (KB) (`0` = sınır yok). |
| `core.max_module_kb` | `256` | İndirilen modüller ve içe aktarılan kod parçaları için boyut sınırı (KB) (`0` = sınır yok). |
| `core.max_memory_mb` | `0` | Kurpy'nin kendi bellek kullanımı bu kadar MB'ı aşarsa mesajdan çalıştırılan kodu durdurur (`0` = kapalı). Linux veya `psutil` paketi gerekir. Aynı zamanda `isolated()` için bellek sınırıdır (`0` iken 1024 MB). |
| `core.persist_vars` | `false` | Değişkenlerinizi otomatik kaydeder ve açılışta geri yükler. |
| `core.disabled_modules` | `[]` | Yüklenmeyecek yerleşik özellikler, `kurpy/features` içindeki dosya adına göre (örneğin `["web"]`). Yeniden başlatınca etkili olur. `upload()` ve `download()` için `progress`, `update()` için `restart` gerekir. |
| `core.log_chat` | boş | Kurpy'nin kendi bildirimlerini (başarısız görevler ve tetikleyiciler, atlanan görevler, hata özeti) ve yedekleri alan sohbet: `-1001234567890` gibi bir sohbet kimliği ya da `@kullanıcıadı`. Boş olursa Kayıtlı Mesajlar kullanılır. Sohbete ulaşılamazsa yine Kayıtlı Mesajlar kullanılır. |
| `core.failure_digest_hours` | `0` | `0` her başarısız görev veya tetikleyici için ayrı mesaj gönderir. Saat cinsinden bir sayı, hataları toplar ve ilk hatadan bu kadar saat sonra tek bir özet gönderir (tekrarlayan hatalarla duraklatılan görev yine hemen bildirilir). |
| `core.flood_max_wait` | `60` | Telegram yavaşlamayı istediğinde, bekleme en fazla bu kadar saniyeyse bekleyip yeniden dener (`0` = hiç bekleme). |
| `core.timezone` | boş | Cron zamanlamaları ve `daily 09:00` gibi saatler için saat dilimi, örneğin `Europe/Istanbul` (boş = bilgisayarın saat dilimi). |
| `core.help_auto_delete` | `true` | Yardım mesajlarını bir süre sonra otomatik siler (sohbetten `help()` ve `help.timer()` ile değiştirilir). |
| `core.help_delete_after` | `60` | Yardım mesajının silinmesinden önceki saniye, 5 ile 86400 arasında. |
| `ai.provider` | `anthropic` | `ask()` ve `fix()` için yapay zeka sağlayıcısı: `anthropic`, `openai`, `gemini` veya `ollama`. `anthropic` dışındakiler için `ai.model` değerini de ayarlayın. |
| `ai.model` | `claude-sonnet-5-5` | Sağlayıcıya gönderilen model adı. |
| `ai.base_url` | boş | Özel API adresi, örneğin OpenAI uyumlu bir sunucu (`https://sunucu/v1`). |
| `ai.max_tokens` | `1500` | Yapay zeka yanıtının en fazla uzunluğu. |
| `ai.max_context` | `6000` | Yanıtlanan mesajdan bağlam olarak gönderilen karakter sayısı (`0` = sınır yok). |
| `ai.memory` | `0` | `ask()` bir sohbetin önceki kaç soru-yanıt çiftini birlikte gönderir (`0` = kapalı). Yalnızca bellekte tutulur; `ask.reset()` temizler. |
| `ai.stream` | `false` | `ask()` yanıtını sonunda değil, yazılırken gösterir. |

`core.api_id`, `core.api_hash` ve `core.proxy` sohbetten gösterilemez veya değiştirilemez; bunları `data/config.yml` dosyasında elle düzenleyin. `core.proxy`, Kurigram'ın kabul ettiği biçimleri kabul eder; örneğin `socks5://kullanici:parola@127.0.0.1:1080` ya da `{scheme: socks5, hostname: 127.0.0.1, port: 1080}` gibi bir eşleme.

Yapay zeka komutları anahtarı `ANTHROPIC_API_KEY`, `OPENAI_API_KEY` veya `GEMINI_API_KEY` adlı gizli değerden ya da ortam değişkeninden okur (`ollama` anahtar istemez; `ai.base_url` ayarlamazsanız `http://localhost:11434/v1` kullanır). Anahtarı `secrets.set("ANTHROPIC_API_KEY", "...")` ile kaydedin; anahtarı içeren mesaj silinir.

### Ortam değişkenleri

| Değişken | Açıklama |
| --- | --- |
| `KURPY_API_ID` | `core.api_id` değerinin yerine geçer. |
| `KURPY_API_HASH` | `core.api_hash` değerinin yerine geçer. |
| `KURPY_LANG` | Arayüz dili (`tr` veya `en`); `core.language` olarak da kaydedilir. |
| `KURPY_DATA` | Veri klasörünün konumu (varsayılan: proje klasöründeki `data`; kurulu kopyada kullanıcı veri klasörünüz). |

## Veri klasörü

Kurpy sakladığı her şeyi `data/` (veya `KURPY_DATA`) klasöründe tutar. Kurulu kopya (kaynak kod klasörü olmayan) bunun yerine Linux'ta `~/.local/share/kurpy`, macOS'ta `~/Library/Application Support/kurpy` ve Windows'ta `%APPDATA%\kurpy` klasörünü kullanır. Klasöre ve oturum dosyasına yalnızca sizin erişebileceğiniz izinler verilir; klasör git tarafından yok sayılır. Başlıca dosyalar:

| Yol | İçerik |
| --- | --- |
| `config.yml` | API bilgileriniz dahil ayarlar |
| `kurpy.session` | Telegram oturumu |
| `kurpy.log` | Günlük (512 KB'ta döndürülür) |
| `secrets.json` | `secrets.set()` ile kaydedilen değerler |
| `history.json`, `jobs.json`, `triggers.json`, `aliases.json`, `pending_deletions.json` | Kod geçmişi, zamanlanmış görevler, tetikleyiciler, takma adlar ve silinmeyi bekleyen mesajlar |
| `modules/`, `snippets/` | Modülleriniz ve kod parçalarınız (`.py` dosyaları) |
| `downloads/` | `download()` ile kaydedilen dosyalar |
| `workdir/` | Kurpy'nin çalışma dizini; kodunuzdaki göreli yollar buradan başlar |
| `vars.pkl` | `vars.save()` veya `core.persist_vars` ile kaydedilen değişkenler |

`backup()` bu klasörün zip arşivini Kayıtlı Mesajlar'a (ya da `core.log_chat` sohbetine) gönderir; `restore()` bu zip'i yanıtladığınızda geri yükler. Arşive `config.yml` dahildir; oturum dosyası, `secrets.json`, `vars.pkl`, günlükler, `downloads/` ve `workdir/` dahil edilmez.

## Güvenlik notları

- Kurpy kodu, kendisini başlatan kullanıcının izinleriyle çalıştırır. Hesabınızdan mesaj gönderebilen herkes o bilgisayarda komut çalıştırabilir.
- Oturum dosyası Telegram hesabınıza tam erişim sağlar. `data` klasörünü gizli tutun; asla depoya eklemeyin veya paylaşmayın.
- Gizli değerler `secrets.json` dosyasında düz metin olarak saklanır. Kurpy'nin çıktısında ve günlüklerinde gizlenirler, ancak veri klasörünü okuyabilen herkes onları da okuyabilir.
- Onay adımı (`yes()` / `no()`) yaygın yıkıcı komutları yakalar. Bir güvenlik ağıdır, yalıtılmış bir ortam (sandbox) değildir.
- `isolated()` bellek, işlemci süresi ve dosya boyutunu sınırlar ve temiz bir ortam kullanır, ancak bir güvenlik yalıtımı değildir. Windows'ta bu sınırlar uygulanmaz.
- Uzak modüller tam yetkiyle çalışır. `modules.install()` veya `modules.update()` işlemini onaylamadan önce kod önizlemesini okuyun.
- `vars.load()` ve `core.persist_vars` `pickle` kullanır. Yalnızca kendi oluşturduğunuz bir `vars.pkl` dosyasını yükleyin.

## Proje yapısı

```text
kurpy/
├── kurpy/
│   ├── __main__.py   # python -m kurpy giriş noktası
│   ├── main.py       # kurulum, giriş, başlatma ve kapatma
│   ├── api/          # kodunuz ve modülleriniz için yardımcılar (kurpy.api)
│   ├── engine/       # kod çalıştırma, mesaj düzeni, zamanlayıcı, tetikleyiciler
│   ├── features/     # açılışta modül olarak yüklenen yerleşik komutlar
│   ├── i18n/         # çeviriler ve yardım metinleri (tr, en)
│   ├── storage/      # veri klasöründeki dosyalar
│   └── system/       # yollar, günlük kaydı, süreç yardımcıları
├── tests/
├── pyproject.toml
└── requirements.txt
```

`kurpy/features` içindeki yerleşik özellikler ile `data/modules` içindeki kendi modülleriniz aynı şekilde yüklenir. Her dosya bir YAML açıklama bloğuyla (`name`, `origin`, `priority`) başlar ve komutlarını `__all__` veya `kurpy.api.variables` üzerinden dışa açar.

## Sorun giderme

| Sorun | Çözüm |
| --- | --- |
| `Kurpy için Python 3.12 veya daha yeni bir sürüm gerekir` | Sanal ortamı Python 3.12 veya daha yeni bir sürümle oluşturun. |
| `Telegram, api_id veya api_hash değerini reddetti` | İki değeri `data/config.yml` dosyasında veya ortam değişkenlerinde kontrol edin. |
| `Oturum geçersiz veya sonlandırılmış` | Oturum başka bir cihazdan kapatılmış. `data/kurpy.session` dosyasını silip Kurpy'yi yeniden başlatın. |
| `Telegram sunucularına bağlanılamadı` | İnternet bağlantınızı ve `core.proxy` ayarını kontrol edin. |
| `config.yml okunamadı` | Dosyada bir YAML hatası var. Mesajdaki satırı düzeltip yeniden başlatın. |
| `Kurulum etkileşimli bir terminal gerektirir` | Giriş yapmak için `python -m kurpy` komutunu bir kez terminalde çalıştırın. |
| Açılışta hızlandırılmış şifreleme kütüphanesi uyarısı | İsteğe bağlı: `pip install "kurigram[fast]"`. |
| Bir mesaj çalıştırılmıyor | Kurpy, düz kelimeler veya tek bir sayı gibi koda benzemeyen metinleri atlar. |
| `Kodu çalıştırmak için mesajı yeniden düzenleyin` | Kurpy'nin kaydı olmayan bir mesajı düzenlediniz; örneğin Kurpy çalışmıyorken gönderilmiş bir mesajı. Çalıştırmak için bir kez daha düzenleyin. |
| `update()` Kurpy'nin git ile kurulmuş olması gerektiğini söylüyor | `update()`, `git pull` çalıştırır ve yalnızca git ile klonlanmış bir kurulumda çalışır. |

Günlük `data/kurpy.log` dosyasındadır. Son satırlarını görmek için sohbete `log(50)` yazabilir, daha fazla ayrıntı için `core.log_level` ayarını `DEBUG` yapabilirsiniz.

## Katkıda bulunma

Hata bildirimleri ve pull request'ler memnuniyetle karşılanır.

```bash
pip install -e ".[dev]"
pytest
ruff check .
ruff format --check .
```

Lütfen şunlara dikkat edin:

- Kullanıcıya gösterilen metinler `t()` üzerinden geçmeli ve hem `kurpy/i18n/locales/en` hem de `kurpy/i18n/locales/tr` içinde bulunmalıdır. Testler anahtarların, yer tutucuların ve yardım girdilerinin eşleştiğini denetler.
- Yeni veya değişen bir komut, her iki `help.yml` dosyasına ve her iki README'ye eklenmelidir. README'lerdeki komut tabloları yerleşik yardımı izler.
- `kurpy/__init__.py` ve `kurpy/api/__init__.py` içindeki import sırasını koruyun: bu paketler yüklenirken birbirini içe aktarır.

## Lisans

MIT, [TGPy](https://github.com/tm-a-t/TGPy) projesinden türetilmiştir. [LICENSE](LICENSE) dosyasına bak.
