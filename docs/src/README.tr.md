[English](README.md) | Türkçe

# Kurpy

Kurpy, kendi mesajlarınıza yazdığınız Python kodunu çalıştıran bir Telegram userbot'udur. Kod içeren bir mesaj gönderdiğinizde ya da mesajı düzenlediğinizde Kurpy mesajı yeniden yazar; kodu, çıktısını ve sonucunu aynı mesajda gösterir.

> **Durum:** Kurpy aktif olarak geliştiriliyor (sürüm 1.1.2). Komutlar ve ayarlar sürümler arasında değişebilir.

## İçindekiler

- [Ne işe yarar](#ne-işe-yarar)
- [Gereksinimler](#gereksinimler)
- [Kurulum](#kurulum)
- [Kurpy'yi ilk kez çalıştırma](#kurpyyi-ilk-kez-çalıştırma)
- [Kullanım](#kullanım)
- [Komut başvurusu](#komut-başvurusu)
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

Mesaj kuralları:

| Yazım | Etkisi |
| --- | --- |
| `kod;` | Kodu çalıştırır ama sonucu göstermez. |
| Son satırda `# raw`, `# file`, `# saved` | Çıktıyı düz mesaj olarak, dosya olarak ya da Kayıtlı Mesajlar'a gönderir. |
| `// metin` | Metni çalıştırmadan gönderir. |
| `cancel()` / `iptal()` | Yanıtladığınız (yoksa son) Kurpy mesajını iptal eder ve o mesajı bundan sonra yok sayar. |
| `stop()` / `durdur()` | Çalışan kodu durdurur. |
| `ifade.await` | `await ifade` yazmanın kısa yolu. |

Kodunuzda doğrudan kullanabileceğiniz adlar: `msg` (geçerli mesaj), `orig` (yanıtladığınız mesaj), `client` (Kurigram istemcisi), `ctx`, `exc` (son hata), `_`, `__`, `___` (son sonuçlar) ve `Out` (sonuç geçmişi).

3000 karakterden uzun çıktılar `output.txt` dosyası olarak gönderilir, mesajda kısa bir önizleme kalır. Yerleşik yardım için herhangi bir sohbete `help()`, tek bir kategori veya komut için `help("konu")` yazın.

## Komut başvurusu

Bu tablolar yerleşik yardımla (`help()`) aynıdır.

<details>
<summary><b>Temel Kullanım</b>: Kod çalıştırma ve mesaj kuralları</summary>

| Komut | Açıklama |
| --- | --- |
| `<kod>` | Python kodu içeren mesaj gönderin veya düzenleyin. Son ifadenin değeri gösterilir. |
| `<kod>;` | Sonucun gösterilmesini engeller. Çıktıyı yönlendirmek için son satıra # raw (düz mesaj), # file (dosya) veya # saved (Kayıtlı Mesajlar) yorumu ekleyin. |
| `// <metin>` | Mesajı çalıştırmadan gönderir. |
| `cancel()` | Yanıtladığınız (yoksa son) Kurpy mesajının çalışmasını iptal eder ve mesajı yok sayar. iptal() de çalışır. Parantezsiz yazılan düz metin komut sayılmaz. |
| `stop()` | Çalışan kodu durdurur. durdur() da çalışır. |
| `<ifade>.await` | await yazmanın kısa yolu. |

</details>

<details>
<summary><b>Değişkenler</b>: Kodda hazır kullanılabilen nesneler</summary>

| Komut | Açıklama |
| --- | --- |
| `msg` | Kodun yazıldığı mesaj. |
| `orig` | Yanıtladığınız mesaj. Yanıt yoksa None. |
| `client` | Kurigram istemcisi. |
| `ctx` | Bağlam: ctx.msg, ctx.is_module, ctx.is_manual_output. |
| `exc` | Son hata. Hata yoksa None. |

</details>

<details>
<summary><b>Komutlar</b>: Hazır işlevler</summary>

| Komut | Açıklama |
| --- | --- |
| `ping()` | Çalışıp çalışmadığını ve sürümü gösterir. |
| `help(konu)` | Bu yardımı gösterir. |
| `run()` | Yanıtladığınız mesajdaki kodu çalıştırır. |
| `restart(mesaj)` | Kurpy'yi yeniden başlatır. |
| `update()` | Son sürümü indirir ve yeniden başlatır. Yalnızca git ile kurulumda çalışır. |

</details>

<details>
<summary><b>Araçlar</b>: Sistem, sohbet ve dosya işlemleri</summary>

| Komut | Açıklama |
| --- | --- |
| `sh(komut)` | Terminal komutu çalıştırır ve çıktısını gösterir. Süre aşılırsa komut durdurulur. |
| `sysinfo()` | Sistem, Python, bellek, disk ve çalışma süresi bilgisini gösterir. |
| `info(hedef)` | Sohbetin, mesajın ve gönderenin kimliklerini gösterir. Bir mesaja yanıt verirseniz o mesajı inceler. Hedef verilirse o kullanıcıyı veya sohbeti gösterir. |
| `purge(sayı, chat)` | Bu sohbetteki veya belirtilen sohbetteki son mesajlarınızdan belirtilen sayıda olanı siler (en fazla 200). |
| `upload(yol, caption, delete, chat)` | Bilgisayardaki bir dosyayı bu sohbete veya belirtilen sohbete gönderir. Zamanlanmış görevlerde chat verilebilir. |
| `download(mesaj, ad)` | Yanıtladığınız veya belirttiğiniz mesajdaki medyayı data/downloads klasörüne indirir. |
| `downloads()` | İndirilen dosyaları listeler. Dosyalar data/downloads klasöründedir. |
| `downloads.remove(sıra)` | Belirtilen dosyayı siler. Sıra veya dosya adı verilebilir. |
| `downloads.clear()` | İndirilen tüm dosyaları siler. |

</details>

<details>
<summary><b>Yönetim</b>: Geçmiş, kod parçaları, ayarlar, günlük ve yedek</summary>

| Komut | Açıklama |
| --- | --- |
| `history()` | Son çalıştırdığınız kodları listeler. Önceki sonuçlar Out içindedir (örneğin Out[-1]). |
| `snippets()` | Kayıtlı kod parçalarını listeler. Parçalar yalnızca siz çağırınca çalışır. |
| `snippets.save(ad, kod)` | Kodu parça olarak kaydeder. Kod yoksa yanıtlanan mesaj kullanılır. |
| `snippets.run(ad, *args)` | Kayıtlı parçayı çalıştırır. Ek argümanlar kodda args ve kwargs olarak gelir. |
| `snippets.show(ad)` | Parçanın kodunu gösterir. |
| `snippets.remove(ad)` | Parçayı siler. |
| `snippets.export(ad)` | Parçayı .py dosyası olarak gönderir. Ad verilmezse hepsini zip yapar. |
| `snippets.load()` | Yanıtladığınız .py veya .zip dosyasından parça içe aktarır. |
| `settings(anahtar, değer)` | Ayarları gösterir veya değiştirir. API bilgileri değiştirilemez. |
| `settings.edit()` | Ayarları numaralı listeyle adım adım düzenlemenizi sağlar. |
| `log(satır)` | Kurpy günlüğünün son satırlarını gösterir (en fazla 5000). |
| `alias()` | Takma adları listeler. Takma ad, kendi işlevinizdir: ad() yazınca kodu çalışır. |
| `alias.add(ad, kod)` | Takma ad ekler veya günceller. Kod yoksa yanıtlanan mesaj kullanılır. Argümanlar kodda args listesinde gelir. |
| `alias.remove(ad)` | Takma adı siler. |
| `alias.show(ad)` | Takma adın kodunu gösterir. |
| `every()` | Zamanlanmış görevleri listeler. Görevler Kurpy kapanıp açılınca kaldığı yerden devam eder. |
| `every.add(ad, aralık, kod)` | Kodu aralıkla veya cron zamanlamasıyla çalıştıran görev ekler. Kod yoksa yanıtlanan mesaj kullanılır. Çıktısı gösterilmez, mesaj gönderen kod yazın. Kodda `chat` görevin eklendiği sohbetin kimliğidir (`msg` görevlerde yoktur). |
| `every.remove(ad)` | Görevi siler. |
| `every.pause(ad)` | Görevi duraklatır. |
| `every.resume(ad)` | Duraklatılmış görevi yeniden başlatır. |
| `every.show(ad)` | Görevin durumunu, çalışma sayısını ve son hatasını gösterir. |
| `every.run(ad)` | Görevi hemen bir kez çalıştırıp çıktısını gösterir. Zamanlamayı değiştirmez. |
| `backup()` | Ayarları, modülleri ve parçaları zip yapıp Kayıtlı Mesajlar sohbetine gönderir. Oturum dosyası dahil değildir. |

</details>

<details>
<summary><b>Modüller</b>: Kalıcı ve her açılışta çalışan kodlar</summary>

| Komut | Açıklama |
| --- | --- |
| `modules()` | Modülleri listeler. |
| `modules.add(ad, kod)` | Kodu modül olarak kaydeder. Kod yoksa yanıtlanan mesaj kullanılır. |
| `modules.remove(ad)` | Modülü siler. |
| `modules.share(ad)` | Modülü .py dosyası olarak sohbete gönderir. Aldığınız kişi dosyayı yanıtlayıp modules.add() ile ekleyebilir. |
| `modules.install(kaynak)` | GitHub deposundan (kullanici/depo) veya .py adresinden modül kurar. Kod önizlemesi gösterilir; yes() ile onaylayın. |
| `modules.update()` | Uzaktan kurulmuş modülleri günceller. Değişiklik varsa yes() ile onaylayın. |

</details>

<details>
<summary><b>Çıktı ve değişkenler</b>: Görsel, tablo, değişken ve sonuç geçmişi</summary>

| Komut | Açıklama |
| --- | --- |
| `show(nesne)` | Nesneyi zengin biçimde gösterir: görsel, matplotlib şekli, tablo veya JSON. |
| `plot(x, y)` | Grafik çizip görsel olarak gönderir. Argümansız yazarsanız mevcut matplotlib şeklini gönderir. |
| `trace()` | Son hatanın tam izini traceback.txt olarak gönderir. |
| `vars()` | Kendi değişkenlerinizi tür, boyut ve önizlemeyle listeler. Argüman verirseniz Python vars gibi çalışır. |
| `vars.remove(ad)` | Değişkeni siler. |
| `vars.clear()` | Tüm kullanıcı değişkenlerini siler. |
| `vars.save()` | Değişkenleri diske kaydeder. core.persist_vars açıksa otomatik kaydedilir ve açılışta yüklenir. |
| `vars.load()` | Kaydedilmiş değişkenleri yükler. |
| `Out[n]` | Sonuç geçmişi. Out[3] üç numaralı sonucu, Out[-1] sonuncuyu verir. _ , __ ve ___ son üç sonuçtur. |

</details>

<details>
<summary><b>Geliştirici araçları</b>: Paket kurma, kod denetimi, ölçüm ve inceleme</summary>

| Komut | Açıklama |
| --- | --- |
| `pip(paket)` | Paket kurur. Eksik modül hatası alınca önerilir. |
| `pip.list(arama)` | Kurulu paketleri listeler. |
| `pip.remove(paket)` | Paketi kaldırır. |
| `check(kod)` | Çalıştırmadan sözdizimini ve tanımsız adları denetler. Kod yoksa yanıtlanan mesaj kullanılır. |
| `fmt(kod)` | Kodu ruff veya black ile biçimlendirip gösterir. Kod yoksa yanıtlanan mesaj kullanılır. |
| `timeit(kod)` | Kodun veya işlevin süresini ölçer. |
| `profile(kod)` | Kodu profilleyip en yavaş çağrıları gösterir. |
| `doc(nesne)` | İmzayı, açıklamayı, tanım yerini ve kaynak kodu gösterir. |
| `inspect(nesne)` | Nesnenin alanlarını ve yöntemlerini listeler. Python inspect modülünün işlevleri de çalışır. |
| `progress(sayı, toplam)` | Mesajda canlı ilerleme çubuğu gösterir. |
| `progress_callback(label)` | Pyrogram'ın progress parametresine verilebilen ilerleme işlevi döndürür. download() ve upload() bunu kullanır. |
| `track(liste)` | Döngüde ilerleme çubuğu gösterir. async for ile de çalışır. |

</details>

<details>
<summary><b>Çalışma ortamı</b>: Dizin, sanal ortam ve yalıtılmış çalıştırma</summary>

| Komut | Açıklama |
| --- | --- |
| `cd(yol)` | sh(), py() ve upload() için kalıcı çalışma dizinini değiştirir. Argümansız yazarsanız mevcut dizini gösterir. |
| `cwd()` | Çalışma dizinini verir. |
| `venv(yol)` | Sanal ortamı etkinleştirir. sh(), py() ve pip() onu kullanır. Argümansız yazarsanız durumu gösterir. |
| `venv.off()` | Sanal ortamı kapatır. |
| `venv.new(yol)` | Yeni sanal ortam oluşturup etkinleştirir. |
| `py(kod)` | Kodu ayrı bir Python sürecinde (etkin sanal ortamla) çalıştırır. Kod yoksa yanıtlanan mesaj kullanılır. |
| `isolated(kod)` | Kodu bellek, işlemci ve dosya sınırlı, geçici klasörde, temiz ortamla çalıştırır. Kurpy değişkenlerine erişemez. |

</details>

<details>
<summary><b>Ağ ve yapay zeka</b>: HTTP, çeviri, kısaltma, QR ve yapay zeka</summary>

| Komut | Açıklama |
| --- | --- |
| `http.get(adres)` | HTTP isteği gönderir; durum, metin ve json() içeren yanıt verir. |
| `http.post(adres, json=...)` | POST isteği gönderir. |
| `fetch(adres)` | Adresin içeriğini metin olarak getirir. JSON ise okunaklı biçimlendirir. |
| `tr(metin, to)` | Metni çevirir. Dil verilmezse arayüz dili kullanılır. |
| `short(adres)` | Adresi kısaltır. |
| `qr(metin)` | QR kod görseli gönderir. qrcode paketi gerekir. |
| `ask(soru)` | Yapay zekaya sorar. Bir mesajı yanıtlarsanız o mesaj bağlam olur. Anahtar secrets içinde ANTHROPIC_API_KEY veya OPENAI_API_KEY adıyla durmalı. |
| `fix()` | Son hatayı ve kodu yapay zekaya gösterip nedenini ve düzeltmeyi ister. |

</details>

<details>
<summary><b>Güvenlik</b>: Gizli değerler ve onay adımı</summary>

| Komut | Açıklama |
| --- | --- |
| `secrets()` | Kayıtlı gizli değerlerin adlarını listeler. Değer kodda secrets.ANAHTAR olarak okunur ve çıktıda maskelenir. |
| `secrets.set(ad, değer)` | Gizli değeri kaydeder ve değeri içeren mesajı siler. |
| `secrets.get(ad)` | Gizli değeri verir. |
| `secrets.remove(ad)` | Gizli değeri siler. |
| `yes()` | Onay bekleyen yıkıcı işlemi (rm -rf, uzun purge, uzak modül kurulumu) çalıştırır. |
| `no()` | Onay bekleyen işlemi iptal eder. |

</details>

<details>
<summary><b>Tetikleyiciler</b>: Gelen mesajlara göre çalışan kodlar</summary>

| Komut | Açıklama |
| --- | --- |
| `on()` | Tetikleyicileri listeler. Tetikleyiciler gelen mesajlarda kodu çalıştırır; kodda msg tetikleyen mesajdır. |
| `on.message(ad, desen, kod)` | Metni düzenli ifadeye uyan gelen mesajda kodu çalıştırır. Kodda match eşleşmedir. |
| `on.mention(ad, kod)` | Sizden bahseden gelen mesajda kodu çalıştırır. |
| `on.reply(ad, kod)` | Mesajınıza yanıt gelince kodu çalıştırır. |
| `on.remove(ad)` | Tetikleyiciyi siler. |
| `on.pause(ad)` | Tetikleyiciyi duraklatır. |
| `on.resume(ad)` | Tetikleyiciyi yeniden başlatır. |
| `on.show(ad)` | Tetikleyicinin durumunu ve son hatasını gösterir. |

</details>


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
| `core.pretty_output` | `true` | Uzun sözlük ve listeleri girintili JSON olarak gösterir. |
| `core.confirm_dangerous` | `true` | Yıkıcı terminal komutlarından, 20'den fazla mesajlık `purge()` işleminden ve `downloads.clear()` komutundan önce `yes()` onayı ister. Uzak modül kurulumu her zaman onay ister. |
| `core.max_output_kb` | `1024` | Bir çalıştırmada izin verilen ekran çıktısı (KB); aşılırsa kod durdurulur (`0` = sınır yok). |
| `core.shell_max_kb` | `2048` | `sh()`, `py()`, `isolated()` ve `pip` çıktısından saklanan miktar (KB) (`0` = sınır yok). |
| `core.max_module_kb` | `256` | İndirilen modüller ve içe aktarılan kod parçaları için boyut sınırı (KB) (`0` = sınır yok). |
| `core.max_memory_mb` | `0` | Kurpy'nin kendi bellek kullanımı bu kadar MB'ı aşarsa mesajdan çalıştırılan kodu durdurur (`0` = kapalı). Linux veya `psutil` paketi gerekir. Aynı zamanda `isolated()` için bellek sınırıdır (`0` iken 1024 MB). |
| `core.persist_vars` | `false` | Değişkenlerinizi otomatik kaydeder ve açılışta geri yükler. |
| `core.disabled_modules` | `[]` | Yüklenmeyecek yerleşik özellikler, `kurpy/features` içindeki dosya adına göre (örneğin `["web"]`). Yeniden başlatınca etkili olur. `upload()` ve `download()` için `progress`, `update()` için `restart` gerekir. |
| `ai.provider` | `anthropic` | `ask()` ve `fix()` için yapay zeka sağlayıcısı: `anthropic` veya `openai`. |
| `ai.model` | `claude-sonnet-5-5` | Sağlayıcıya gönderilen model adı. |
| `ai.base_url` | boş | Özel API adresi, örneğin OpenAI uyumlu bir sunucu (`https://sunucu/v1`). |
| `ai.max_tokens` | `1500` | Yapay zeka yanıtının en fazla uzunluğu. |
| `ai.max_context` | `6000` | Yanıtlanan mesajdan bağlam olarak gönderilen karakter sayısı (`0` = sınır yok). |

`core.api_id`, `core.api_hash` ve `core.proxy` sohbetten gösterilemez veya değiştirilemez; bunları `data/config.yml` dosyasında elle düzenleyin. `core.proxy`, Kurigram'ın kabul ettiği biçimleri kabul eder; örneğin `socks5://kullanici:parola@127.0.0.1:1080` ya da `{scheme: socks5, hostname: 127.0.0.1, port: 1080}` gibi bir eşleme.

Yapay zeka komutları anahtarı `ANTHROPIC_API_KEY` veya `OPENAI_API_KEY` adlı gizli değerden ya da ortam değişkeninden okur. Anahtarı `secrets.set("ANTHROPIC_API_KEY", "...")` ile kaydedin; anahtarı içeren mesaj silinir.

### Ortam değişkenleri

| Değişken | Açıklama |
| --- | --- |
| `KURPY_API_ID` | `core.api_id` değerinin yerine geçer. |
| `KURPY_API_HASH` | `core.api_hash` değerinin yerine geçer. |
| `KURPY_LANG` | Arayüz dili (`tr` veya `en`); `core.language` olarak da kaydedilir. |
| `KURPY_DATA` | Veri klasörünün konumu (varsayılan: proje klasöründeki `data`). |

## Veri klasörü

Kurpy sakladığı her şeyi `data/` (veya `KURPY_DATA`) klasöründe tutar. Klasör yalnızca sizin erişebileceğiniz izinlerle oluşturulur ve git tarafından yok sayılır. Başlıca dosyalar:

| Yol | İçerik |
| --- | --- |
| `config.yml` | API bilgileriniz dahil ayarlar |
| `kurpy.session` | Telegram oturumu |
| `kurpy.log` | Günlük (512 KB'ta döndürülür) |
| `secrets.json` | `secrets.set()` ile kaydedilen değerler |
| `history.json`, `jobs.json`, `triggers.json`, `aliases.json` | Kod geçmişi, zamanlanmış görevler, tetikleyiciler ve takma adlar |
| `modules/`, `snippets/` | Modülleriniz ve kod parçalarınız (`.py` dosyaları) |
| `downloads/` | `download()` ile kaydedilen dosyalar |
| `workdir/` | Kurpy'nin çalışma dizini; kodunuzdaki göreli yollar buradan başlar |
| `vars.pkl` | `vars.save()` veya `core.persist_vars` ile kaydedilen değişkenler |

`backup()` bu klasörün zip arşivini Kayıtlı Mesajlar'a gönderir. Arşive `config.yml` dahildir; oturum dosyası, `secrets.json`, `vars.pkl`, günlükler, `downloads/` ve `workdir/` dahil edilmez.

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
