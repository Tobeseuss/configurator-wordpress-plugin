# project.md — برنامه Configurator (نسخه دسکتاپ و نقشه اندروید)

> **این فایل برای ایجنت هوش مصنوعی / توسعه‌دهنده بعدی است.** هر آنچه برای ادامه توسعه — از جمله ساخت نسخه اندروید — لازم است اینجاست. این فایل باید با هر تغییر در برنامه به‌روز شود (اصل اساسی ۶ مالک پروژه).

## ۱) هدف و معماری کلی

Configurator برنامه‌ای است که تکنسین روی موبایل/کامپیوتر خودش اجرا می‌کند تا **مستقیماً و آفلاین** مودم فیبر نوری متصل به همان دستگاه را پیکربندی کند. سرور (پلاگین وردپرس Configrator) فقط «منبع دانش» است: مدل‌ها، دستورات، اسکیمای تنظیمات و پروفایل‌ها را از طریق REST API می‌دهد؛ اجرای تلنت/TFTP کاملاً محلی است.

```
[سرور وردپرس: API مرکزی]        ← مدل‌ها، پروفایل‌ها، مستندات (REST + کلید API)
        ↑ (HTTP — فقط برای sync)
[برنامه Configurator]           ← کلید ذخیره‌شده، دیتابیس محلی، موتور اجرا
        ↓ (تلنت 23 + TFTP UDP — محلی، آفلاین)
[مودم 192.168.100.1]
```

## ۲) قرارداد API سرور (نسخه protocol = 1)

- احراز: هدر `X-Configrator-Key: <کلید>` (کلیدها از پنل وردپرس «کاربران و کلیدهای API» ساخته می‌شوند؛ هر کاربر کلید خودش).
- `GET /wp-json/configrator-api/v1/handshake` → `{ok, protocol, plugin_version, site{name,url}, user{login,display_name}}`
- `GET /wp-json/configrator-api/v1/sync` → `{ok, sync:{...}}` با این ساختار:
  - `models[]`: {id, slug, brand, base_model, display_name, wifi, engine, config{main,backup}, sw_hint, schema{groups:[{id,title,description,service?,map?,field_types?,fields:[{id,label,type(bool/text/number/secret/select),options?,value,hint?}]}]}, docs(markdown فارسی), book_url(HTML کتابچه تلنت), access{telnet_user,telnet_pass,su_pass,tftp_port}}
  - `profiles[]`: پروفایل‌های عمومی هر مدل {id, model_id, name, is_default, scope:"global", data{کلید نقطه‌دار مثل tr069.enable یا wan_internet.vlan}}
  - `assignments[]`: پروفایل‌های اختصاصی همین کاربر (همان ساختار، scope:"user")
  - `sync_hash`، `generated_at`
- خطاها: HTTP 401 با `{code:"configrator_api_auth", message}` برای کلید نامعتبر.

## ۳) موتور محلی (آنچه در cfglib/ پیاده شده — مرجع پورت اندروید)

| ماژول | نقش | نکات کلیدی |
| --- | --- | --- |
| telnet.py | کلاینت تلنت هوآوی WAP | پاسخ IAC (WONT/DONT همه گزینه‌ها)، لاگین root/admin، `su` → `SU_WAP>` → `shell` → `stty -echo`، read-until-prompt |
| tftp.py | سرور TFTP درون-پردازش (UDP) | WRQ (مودم→اپ) و RRQ (اپ→مودم)، بلاک ۵۱۲، پورت دلخواه (پیش‌فرض ۱۰۶۹)؛ **هرگز transfer() را وسط انتقال reset نکنید** |
| xmlmod.py | ویرایش درخت کانفیگ (ET) | فقط attributeهای موجود؛ set_management_server؛ WAN: match فقط با X_HW_SERVICELIST؛ ساخت instance با شمارنده‌ها (NumberOfInstances، WANConnectionNumberOfEntries، X_HW_MacId یکتا)؛ WiFi فقط attributeهای موجود |
| engine.py | خط لوله کامل | detect → pull (اول hw_ctree.xml، fallback hw_ctree_bak.xml که همیشه gzip خواناست) → ویرایش → gzip → push → بکاپ داخلی → cp → sync → اعتبارسنجی zcat → reboot → poll → verify؛ بکاپ محلی باندل zip |
| storage.py | ~/.configurator/ | credentials.json (کلید — فقط حذف دستی)، db.json (sync)، books/، backups/ |
| api.py | کلاینت REST | هدر کلید، handshake/sync |

## ۴) نقشه نسخه اندروید (برای ایجنت آینده)

- **زبان/UI:** Kotlin + Jetpack Compose؛ RTL بومی؛ دو زبانه (fa/en) — رشته‌ها از `values-fa/strings.xml`.
- **نقشه ماژول‌ها:** telnet.py → کلاس TelnetClient با `Socket` خام (همان منطق IAC — بایت‌به‌بایت قابل پورت)؛ tftp.py → DatagramSocket روی پورت ۱۰۶۹ (نیاز به `setSoTimeout`)؛ xmlmod.py → XmlPullParser/DocumentBuilder (محدودیت‌های attribute فقط-موجود حفظ شود)؛ engine.py → UseCase های suspend با WorkManager برای prepare/flash/poll؛ storage.py → DataStore (credentials رمزشده با Android Keystore + EncryptedSharedPreferences) و Room برای db.json؛ api.py → Retrofit/OkHttp با Interceptor هدر کلید.
- **نکات سخت‌افزاری:** تتراژ اتصال موبایل به مودم (Wi-Fi بدون اینترنت) → کاربر باید در Android 10+ اتصال را از «Network & internet → VPN & private network» یا با `ConnectivityManager.bindProcessToNetwork(network)` به برنامه وصل نگه دارد — پیاده‌سازی bindProcessToNetwork الزامی است (وگرنه اندروید ترافیک را به موبایل‌دیتا می‌فرستد).
- **امنیت:** کلید API در Keystore؛ ارتباط sync فقط HTTPS؛ هشدار کاربر درباره تلنت روی شبکه محلی.
- **قابلیت‌های فاز ۲ اندروید:** اسکن خودکار رنج 192.168.100.x برای یافتن مودم، بارکد/QR برای ورود کلید، کش آفلاین کامل کتابچه‌ها، نوتیفیکیشن پیشرفت.
- **تست پذیرش:** همان سناریوهای `tests/` دسکتاپ (sync با فیکسچر + اعمال پروفایل روی مودم واقعی).

## ۵) وضعیت فعلی و کارهای باز

- دسکتاپ v0.4.0: sync، ذخیره کلید، اعمال محلی کامل (تست‌شده روی HG8120C)، بکاپ محلی باندل، دوزبانه.
- باز: بکاپ فریمور در اپ (منطق در پلاگین موجود است — پورت به engine.py)، استریم لاگ، نصب‌پکنر (pyinstaller) برای exe، اندروید.
