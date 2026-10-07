# project.md — برنامه Configurator (نسخه دسکتاپ و نقشه اندروید)

> **این فایل برای ایجنت هوش مصنوعی / توسعه‌دهنده بعدی است.** هر آنچه برای ادامه توسعه — از جمله ساخت نسخه اندروید — لازم است اینجاست. این فایل باید با هر تغییر در برنامه به‌روز شود (اصل اساسی ۶ مالک پروژه). در انتشار نسخه، برنامه + همین مستندات به‌صورت zip در GitHub Releases منتشر می‌شود (اصل اساسی ۸).

## ۱) هدف و معماری کلی

Configurator برنامه‌ای است که تکنسین روی موبایل/کامپیوتر خودش اجرا می‌کند تا **مستقیماً و آفلاین** مودم فیبر نوری متصل به همان دستگاه را پیکربندی کند. سرور (پلاگین وردپرس Configrator) فقط «منبع دانش» است: مدل‌ها، دستورات، اسکیمای تنظیمات و پروفایل‌ها را از طریق REST API می‌دهد؛ اجرای تلنت/TFTP کاملاً محلی است. (اصل اساسی ۸: بعد از یک سینک موفق، برنامه بدون اینترنت هم کار می‌کند — سرور برای کارهای روزمره لازم نیست، فقط برای بروزرسانی/لایسنس/بکاپ اختیاری.)

```
[سرور وردپرس: API مرکزی]        ← مدل‌ها، پروفایل‌ها، مستندات (REST + کلید API)
        ↑ (HTTP — فقط برای sync/لایسنس/بکاپ اختیاری)
[برنامه Configurator]           ← کلید ذخیره‌شده، دیتابیس محلی، موتور اجرا، لایسنس محلی
        ↓ (تلنت 23 + TFTP UDP — محلی، آفلاین)
[مودم 192.168.100.1]
```

## ۲) قرارداد API سرور (نسخه protocol = 1)

- احراز: هدر `X-Configrator-Key: <کلید>` (کلیدها از پنل وردپرس «کاربران و کلیدهای API» ساخته می‌شوند؛ هر کاربر کلید خودش).
- `GET /wp-json/configrator-api/v1/handshake` → `{ok, protocol, plugin_version, site{name,url}, user{login,display_name}, api_base, license{interval_days,grace_days,server_time}, last_used_at}`
- `GET /wp-json/configrator-api/v1/sync` → `{ok, sync:{...}}` با این ساختار:
  - `models[]`: {id, slug, brand, base_model, display_name, wifi, engine, config{main,backup}, sw_hint, schema{groups:[{id,title,description,service?,map?,field_types?,fields:[{id,label,type(bool/text/number/secret/select),options?,value,hint?}]}]}, docs(markdown فارسی), book_url(HTML کتابچه تلنت), access{telnet_user,telnet_pass,su_pass,tftp_port}}
  - `profiles[]`: پروفایل‌های عمومی هر مدل {id, model_id, name, is_default, scope:"global", data{کلید نقطه‌دار مثل tr069.enable یا wan_internet.vlan}}
  - `assignments[]`: پروفایل‌های اختصاصی همین کاربر (همان ساختار، scope:"user")
  - `license{interval_days,grace_days,server_time}`، `sync_hash`، `generated_at`
- `GET /wp-json/configrator-api/v1/license` (اصل ۸) → چک‌این سبک لایسنس بدون sync کامل: `{ok, license{interval_days,grace_days,server_time}, last_used_at, user{login}, message}` — GET یا POST.
- `POST /wp-json/configrator-api/v1/backup` (اصل ۸، اختیاری) → آپلود باندل بکاپ محلی روی سایت. بدنه JSON: `{host, model, created, note, bundle_b64(zip base64)}` → `{ok, saved, file, bytes, message}`. محدودیت: سقف ۸MB، zip (PK)، نگهداری ۵۰ باندل آخر هر کاربر. شکست آن (آفلاین بودن) هیچ‌وقت نباید جریان برنامه را بشکند.
- خطاها: HTTP 401 با `{code:"configrator_api_auth", message}` برای کلید نامعتبر.
- **سازگاری با هاست‌های رایگان/اشتراکی (0.7.1):** برخی هاست‌ها (openresty مثل freedev.app) کلاینت‌های غیرمرورگری را با یک صفحه چالش جاوااسکریپتی (`__test` + slowAES) متوقف می‌کنند. کلاینت پایتون (cfglib/antibot.py) این صفحه را تشخیص می‌دهد، کوکی را با AES-128-CBC خالص (بدون وابستگی) محاسبه و درخواست را شفاف تکرار می‌کند؛ UA مرورگری می‌فرستد، خطاهای شبکه گذرا را retry می‌کند و برای هر پاسخ غیر JSON پیام فارسی خوانا با کد HTTP و بخشی از بدنه می‌دهد (نه JSONDecodeError خام). کوکی به‌ازای هر host در حافظه کلاینت نگه داشته می‌شود (چالش مقادیر چرخشی دارد — همیشه از صفحه تازه حل می‌شود).
- **تشخیص اتصال + پارس مقاوم (0.7.2):** دکمه «تشخیص اتصال» در دیالوگ اتصال (`ApiClient.diagnose_iter`) زنجیره پارس → DNS → TCP → TLS → GET بدون کلید (کشف چالش/پاسخ خالی) → handshake با کلید را مرحله‌به‌مرحله در باکس گزارش می‌نویسد (thread + `after` — UI فریز نمی‌شود) و برای چالش حل‌شده/حل‌نشده و پاسخ خالی پیام راهنمای فارسی اختصاصی دارد. `parse_connection_code` دیگر به خطای پیست حساس نیست: زباله قبل از URL (مثل «6https://…» گزارش‌شده از کاربر)، نویسه‌های صفر-عرض/RTL، کوتیشن/نقطه‌گذاری دور کد و پیست چندخطی خودکار پاک می‌شوند. شماره نسخه (`cfglib.__version__`) در عنوان پنجره و دیالوگ‌ها نمایش داده می‌شود.
- **نکته لایسنس:** سمت سرور هر تماس معتبری `last_used_at` را تازه می‌کند — یعنی handshake، sync، /license و حتی POST /backup همگی «تمدید» محسوب می‌شوند. کلاینت بعد از هر کدام از این‌ها `License.record_check()/apply_policy()` را صدا بزند.

### ۲.۱) مکانیک لایسنس کلاینت (اصل ۸ — cfglib/license.py)

- فایل: `~/.configurator/license.json` = `{last_check_local, last_check_server, interval_days, grace_days, checked_at_utc}`.
- وضعیت‌ها: `fresh` (بدون چک‌این — قفل نیست ولی sync لازم است)، `ok`، `warning` (grace_days آخر بازه)، `expired` (قفل نرم).
- بعد از انقضا GUI فقط پنجره تمدید باز می‌کند (`show_license_window`): کد اتصال + دکمه تمدید (GET /license) — بعد از موفقیت، برنامه ری‌استارت داخلی می‌شود. هیچ داده محلی پاک نمی‌شود.
- خط‌مشی از سرور خوانده می‌شود و روی دیسک ماندگار است (باز شدن مجدد برنامه، interval/grace ذخیره‌شده را نگه می‌دارد).

## ۳) موتور محلی (آنچه در cfglib/ پیاده شده — مرجع پورت اندروید)

| ماژول | نقش | نکات کلیدی |
| --- | --- | --- |
| telnet.py | کلاینت تلنت هوآوی WAP | پاسخ IAC (WONT/DONT همه گزینه‌ها)، لاگین root/admin، `su` → `SU_WAP>` → `shell` → `stty -echo`، read-until-prompt |
| tftp.py | سرور TFTP درون-پردازش (UDP) | WRQ (مودم→اپ) و RRQ (اپ→مودم)، بلاک ۵۱۲، پورت دلخواه (پیش‌فرض ۱۰۶۹)؛ **هرگز transfer() را وسط انتقال reset نکنید** |
| xmlmod.py | ویرایش درخت کانفیگ (ET) | فقط attributeهای موجود؛ set_management_server؛ WAN: match فقط با X_HW_SERVICELIST؛ ساخت instance با شمارنده‌ها (NumberOfInstances، WANConnectionNumberOfEntries، X_HW_MacId یکتا)؛ WiFi فقط attributeهای موجود |
| engine.py | خط لوله کامل | detect → pull (اول hw_ctree.xml، fallback hw_ctree_bak.xml که همیشه gzip خواناست) → ویرایش → gzip → push → بکاپ داخلی → cp → sync → اعتبارسنجی zcat → reboot → poll → verify؛ بکاپ محلی باندل zip؛ **wp_ip اختیاری — None = resolve مودم‌محور (`lanip.py`)** |
| lanip.py | تشخیص آی‌پی LAN (0.8.2) | `probe_ip` (UDP connect بدون ارسال بسته)، `list_local_ips` (مودم اول، سپس زیرشبکه‌های رایج، loopback آخر)، `resolve_lan_ip`، `is_ipv4` — آفلاین‌سازگار؛ مرجع پورت اندروید: `ConnectivityManager.bindProcessToNetwork` همین مشکل را در اندروید حل می‌کند |
| storage.py | ~/.configurator/ | credentials.json (کلید — فقط حذف دستی)، db.json (sync)، license.json (اصل ۸)، books/، backups/ (باندل zip بکاپ محلی بعد از هر اعمال) |
| api.py | کلاینت REST | هدر کلید، handshake/sync، check_license (GET /license)، upload_backup (POST /backup — اختیاری و بی‌خطر برای جریان آفلاین) |
| license.py | لایسنس آفلاین‌محور (اصل ۸) | fresh/ok/warning/expired؛ apply_policy از سرور؛ قفل نرم محلی؛ مسیر: license.json |
| sound.py | فیدبک صوتی مراحل (0.9.0) | ۱۲ پیش‌مونهٔ متمایز (فرکانس/الگوی متفاوت)؛ سنتز sine+envelope → WAV کش در temp؛ پخش async (winsound/paplay/aplay/afplay)؛ `play()` هرگز exception نمی‌دهد |
| watcher.py | پروب خودکار مودم (0.9.0) | ترد دیمون؛ DOWN→UP → detect → تطابق مدل (`model_matches`) → on_match؛ skip روی busy/disabled؛ گارد سریال اعمال‌شده (`note_applied`) + کلید unknown host|model؛ callbacks فقط با root.after |
| xlsx.py | نویسندهٔ اکسل مینیمال (0.9.0) | zip+XML استاندارد، inlineStr؛ بدون وابستگی؛ سلول‌ها متنی تا سریال/تاریخ اوتوفرمت نشوند |
| i18n.py | رشته‌های UI (0.8.3: انگلیسی‌only) | یک جدول ساده `_STRINGS` انگلیسی + `I18n.t(key)`؛ منوی «زبان» حذف شد؛ عبارت‌های فارسی ثابت پلاگین در پاسخ‌های REST با `_SERVER_MSG_MAP` (api.py) ترجمه می‌شوند |

## ۴) نقشه نسخه اندروید (برای ایجنت آینده)

- **زبان/UI:** Kotlin + Jetpack Compose؛ RTL بومی؛ دو زبانه (fa/en) — رشته‌ها از `values-fa/strings.xml`.
- **نقشه ماژول‌ها:** telnet.py → کلاس TelnetClient با `Socket` خام (همان منطق IAC — بایت‌به‌بایت قابل پورت)؛ tftp.py → DatagramSocket روی پورت ۱۰۶۹ (نیاز به `setSoTimeout`)؛ xmlmod.py → XmlPullParser/DocumentBuilder (محدودیت‌های attribute فقط-موجود حفظ شود)؛ engine.py → UseCase های suspend با WorkManager برای prepare/flash/poll؛ storage.py → DataStore (credentials رمزشده با Android Keystore + EncryptedSharedPreferences) و Room برای db.json؛ api.py → Retrofit/OkHttp با Interceptor هدر کلید.
- **نکات سخت‌افزاری:** تتراژ اتصال موبایل به مودم (Wi-Fi بدون اینترنت) → کاربر باید در Android 10+ اتصال را از «Network & internet → VPN & private network» یا با `ConnectivityManager.bindProcessToNetwork(network)` به برنامه وصل نگه دارد — پیاده‌سازی bindProcessToNetwork الزامی است (وگرنه اندروید ترافیک را به موبایل‌دیتا می‌فرستد).
- **امنیت:** کلید API در Keystore؛ ارتباط sync فقط HTTPS؛ هشدار کاربر درباره تلنت روی شبکه محلی.
- **قابلیت‌های فاز ۲ اندروید:** اسکن خودکار رنج 192.168.100.x برای یافتن مودم، بارکد/QR برای ورود کلید، کش آفلاین کامل کتابچه‌ها، نوتیفیکیشن پیشرفت.
- **تست پذیرش:** همان سناریوهای `tests/` دسکتاپ (sync با فیکسچر + اعمال پروفایل روی مودم واقعی).

## ۵) وضعیت فعلی و کارهای باز

- دسکتاپ v0.9.0: **فیدبک صوتی + پایش خودکار + لاگ نصب اکسل** — `sound.py` (۱۲ صدا؛ تاگل با setting `sound_enabled`)، `watcher.py` (پروب ۵ثانیه‌ای؛ شمارش معکوس ۱۰ثانیه‌ای با `auto_countdown_s`؛ اعمال خودکار پروفایل یارا — تشخیص با کلیدهای `yara` + معادل فارسی escape‌شده در `App.YARA_HINTS`؛ گارد ضد-حلقه سریال‌محور)، `xlsx.py` + `Storage.append_install_record` (اکسل `Documents/Configurator-Install-Log.xlsx` + JSON پشتیبان)، `Engine.parse_serial` (سریال از `display sn` + fallbackها) و فرم مودال آدرس نصب بعد از هر اعمال موفق (`App._ask_install_info`).
- دسکتاپ v0.8.3: **UI کاملاً انگلیسی** — جدول i18n تک‌زبانه انگلیسی (منوی «زبان» حذف)، همه پیام‌های engine/api/xmlmod انگلیسی، مترجم عبارت‌های فارسی سرور (`_SERVER_MSG_MAP`)، حذف کامل کلاس خطای cp1252 از منبع برنامه‌ها.
- دسکتاپ v0.8.2: **آی‌پی TFTP از مسیر مودم** — ماژول `cfglib/lanip.py` (probe/list/resolve/validate)، `Engine.resolve_wp_ip` (آورراید معتبر برنده، خودکار مودم‌محور، اعلام در لاگ)، پارامترهای `wp_ip`/`work_dir` اختیاری در prepare/verify/restore، ردیف «آی‌پی شبکه (TFTP)» در GUI (auto + فهرست زندهٔ IPها + دکمهٔ ↻ + ذخیرهٔ انتخاب در `settings.json` کلید `lan_ip`)، ایجنت `sys_info.lan_ip` مودم‌محور.
- دسکتاپ v0.7.5: همهٔ امکانات v0.7.4 + **پشتیبانی فرمت native کانفیگ** (بعد از بوت‌های متوالی هر دو فایل hw_ctree/hw_ctree_bak در قالب باینری دستگاه با هدر `01 00 00 00` + AES می‌روند): بکاپ خام فرمت-آگنوستیک هر دو فایل (داخل باندل `raw-0/raw-1`)، ادامهٔ اعمال با baseline باندل‌شدهٔ دستگاه (`cfglib/baselines/hg8120c_v3r018.xml.gz`)، خودترمیمی مسیر خواندن پس از بوت (bak دوباره gzip) و verify مقاوم با ۳ تلاش.
- دسکتاپ v0.7.4: sync، ذخیره کلید، اعمال محلی کامل (تست‌شده روی HG8120C)، بکاپ محلی باندل بعد از هر اعمال، لایسنس ماهانه با قفل نرم + پنجره تمدید، آپلود اختیاری بکاپ روی سایت، دوزبانه، کلیپ‌بورد کامل (Ctrl+C/X/V/A + راست‌کلیک)، کد اتصال تک‌رشته‌ای `api_base#key`، حل خودکار چالش آنتی‌بات هاست‌های رایگان + پیام‌های خطای خوانا، دکمه تشخیص اتصال (گزارش مرحله‌به‌مرحله) + پارس مقاوم کد اتصال + نمایش نسخه در عنوان، **رفع قفل دکمه‌ها (busy همیشه ریست می‌شود) + مقاوم‌سازی اعمال پروفایل (retry TFTP، فایروال ویندوز، انتظار ریبوت با پروب TCP و فیدبک زنده ۴۲۰s)**.
- تست: `tests/test_core.py` = ۱۹۴ چک (به‌روز 0.9.0 — بخش ۱۶: parse_serial/model_matches/guard سریال/WAV/xlsx/لاگ نصب) + smoke GUI `tests/smoke_gui_090.py` (۹ مرحله زیر Xvfb) (۱۵ بخش: XML واقعی، رِسیپی، mock API + storage، کد اتصال، یارا، مهاجرت، ماشین وضعیت لایسنس، چک‌این/آپلود، آفلاین‌محوری، حل چالش آنتی‌بات، پارس مقاوم + تشخیص اتصال، busy-flag + wait_for_reboot + retry/friendly-TFTP + فایروال + کلیدهای i18n اعمال، نردبان SSL، **تشخیص آی‌پی مودم‌محور lanip/Engine.resolve_wp_ip/settings**).
- باز: بکاپ فریمور در اپ (منطق در پلاگین موجود است — پورت به engine.py)، استریم لاگ، نصب‌پکنر (pyinstaller) برای exe، اندروید، نمایش بکاپ‌های ریموت در پنل سایت.

## v0.12.0 — پروفایل‌های کامل + ریبوت/بکاپ فریمور
چهار گروه voice/lan/time/system در XmlMod + recipe_from_profile عمومی؛ نردبان ریبوت (reboot → OEM reset در SU_WAP> → busybox reboot -f) با تأیید خاموش‌شدن؛ fw-backup اعتبارسنجی gzip + حجم سمت مودم؛ fw-restore هم‌صفحهٔ UBI + md5-verify. اثبات میدانی کامل روی ZG1200-E1 (بخش ۵ RELEASE-NOTES-0.12.0).

## v0.11.0 — مدل دوم ZG1200-E1
baseline اختصاصی + گارد پارتیشن کانفیگ (`ensure_config_partition`) + verify() مقاوم در برابر native-read (کشف‌های میدانی از کالبدشکافی ZG1200-E1 از طریق پل — `research/ZG1200-E1-RESEARCH.md`). اثبات end-to-end روی مودم واقعی: چرخهٔ کامل سبز.

## v0.10.0 — Batch (Excel) + جستجو + پروفایل‌سازی سینک‌شونده + بکاپ سریالی + فریمور

* **Batch (Excel)**: «Make template…» قالبی از فیلدهای همهٔ مدل‌های سینک‌شده می‌سازد (شیت Batch + شیت Fields)؛ «Load batch…» فایل کار را بارگذاری می‌کند؛ با اتصال ترتیبی مودم‌ها، ردیف در انتظار بعدی به‌طور خودکار اعمال و سریال/مدل/وضعیت داخل همان فایل نوشته می‌شود (خانهٔ خالی = حفظ تنظیم فعلی مودم؛ ستون‌های غیر از اسکیمای مدل نادیده گرفته می‌شوند). «Browse / search…» جستجوی همهٔ ستون‌ها و اعمال ردیف منتخب روی مودم فعلی.
* **Profiles**: تعریف پروفایل برای مدل با فرم داینامیک اسکیما؛ ذخیره روی پنل با کلید API (`POST /user-profile`) و بازگشت با sync به‌عنوان پروفایل «My profiles».
* **Backups**: فهرست باندل‌های محلی بر اساس سریال مودم + بازگردانی روی مودم (اول بکاپِ وضعیت فعلی، بعد نوشتن و ریبوت با پایش) + حذف + باز کردن پوشه.
* **Firmware backup / restore**: بایگانی همهٔ پارتیشن‌های امن فلش (dd+gzip روی مودم؛ بانک فعال هرگز خوانده/نوشته نمی‌شود؛ خروجی `firmware-<model>-<sw>[-serial].zip`) و بازگردانی پیشرفته با گیت‌های ایمنی.
* **رفع باگ‌ها**: «خطای انتخاب مدل مودم» پلاگین (نوع رشته‌ای شناسه‌ها در SQLite/PDO) و نادیده‌گرفتن کلیدهای `acs_*` در `set_management_server` برنامهٔ دسکتاپ (TR-069 واقعاً نوشته نمی‌شد).

