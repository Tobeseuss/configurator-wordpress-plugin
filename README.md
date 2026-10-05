# Configrator — پلاگین وردپرس پیکربندی خودکار مودم‌های فیبر نوری

پلاگین وردپرس برای پیکربندی خودکار مودم‌های فیبر نوری از طریق تلنت: شناسایی خودکار مدل، اعمال پروفایل تنظیمات (TR-069 یارا، WANها، وایفای رندوم)، بکاپ و راستی‌آزمایی — همه بدون نیاز به اینترنت، روی شبکه محلی.

> **جدید در 0.7.0 (پل توسعه):** ایجنت پایتونی `cfg-agent` روی سیستمِ متصل به مودم اجرا می‌شود و توسعه‌دهنده از راه دور (صف فرمان GitHub یا REST پلاگین) تلنت/HTTP/TFTP/shell/file را روی سیستم و مودم واقعی اجرا و نتیجه می‌گیرد — صف کارها، heartbeat و صفحه «پل توسعه» در پنل؛ فرمت کامنت‌های صف: `!job` / `!result` / `!status`.
>
> **0.6.0 (اصل اساسی ۸):** برنامه Configurator کاملاً آفلاین‌محور شد — بعد از یک سینک، همه‌چیز بدون اینترنت کار می‌کند؛ کلید API نقش لایسنس ماهانه گرفت (چک‌این هر ۳۰ روز؛ ۷ روز هشدار؛ پس از انقضا فقط پنجره تمدید) + آپلود اختیاری بکاپ روی سایت + بکاپ محلی خودکار بعد از هر اعمال + مسیرهای REST جدید `GET /license` و `POST /backup`.

> 📖 **راهنمای جامع فارسی برای مدیران** (طراحی سیستم، دستورات، نحوه کار): [`docs/مودم‌ها-راهنمای-جامع.md`](docs/مودم‌ها-راهنمای-جامع.md)
> 🗂 سایر مستندات پروژه: [`project.md`](project.md) | [`worklog.md`](worklog.md) | [`projecthistory.md`](projecthistory.md)

## معماری در یک نگاه

```
مرورگر تکنسین → REST وردپرس → PHP (تلنت + TFTP + ویرایش XML) → مودم 192.168.100.1
```

- مرورگر به دلایل امنیتی نمی‌تواند تلنت بزند؛ اجرای دستورات سمت PHP است و سایت باید روی شبکه مودم اجرا شود (XAMPP/LocalWP روی لپ‌تاپ تکنسین).
- روش نوشتن کانفیگ: خواندن `hw_ctree.xml` (درخت TR-069 به فرمت gzip) از مودم → ویرایش با DOM → بازگرداندن با TFTP → ریبوت. **روی مودم واقعی به‌طور کامل تست شده.**

## ساختار پروژه

```
configrator/                    ← پلاگین وردپرس (نصب مستقیم در wp-content/plugins)
├── configrator.php             ← بوت‌استرپ (نسخه 0.7.0)
├── includes/
│   ├── class-cfg-settings.php  ← تنظیمات سراسری (wp_options)
│   ├── class-cfg-db.php        ← جداول مدل‌ها و پروفایل‌ها + تبدیل پروفایل→رِسیپی
│   ├── class-cfg-logger.php    ← لاگ پیشرفته هر عملیات (TX/RX تلنت + خطاها)
│   ├── class-cfg-backup.php    ← باندل بکاپ zip (۷۲h قابل تنظیم) + آرشیو فریمور + prune
│   ├── class-cfg-discovery.php ← شناسایی خودکار مدل + ساخت اسکیما و مستندات فارسی
│   ├── class-cfg-telnet.php    ← کلاینت تلنت هوآوی (IAC، لاگین، su/shell، stty -echo)
│   ├── class-cfg-tftp.php      ← سرور TFTP درون‌درخواستی (WRQ/RRQ)
│   ├── class-cfg-xmlmod.php    ← موتور ویرایش درخت کانفیگ (TR-069/WAN/WiFi + فیلدهای یارا)
│   ├── class-cfg-yara.php      ← تنظیمات پیش‌فرض یارا (منبع واحد) + پروفایل خودکار هر مدل
│   ├── class-cfg-driver.php    ← رابط درایور + کارخانه انتخاب درایور بر اساس مدل
│   ├── class-cfg-driver-hg8120c.php ← درایور HG8120C (خانواده WAP Dopra) + بکاپ فریمور + بازگردانی
│   ├── class-cfg-api.php       ← API مرکزی (handshake/sync/license/backup) با کلید X-Configrator-Key
│   ├── class-cfg-agent.php     ← پل توسعه: صف فرمان‌های ایجنت (poll/results/heartbeat/jobs)
│   └── class-cfg-ajax.php      ← همه مسیرهای REST (detect/ping/prepare/flash/verify/discover/models/profiles/backups/logs/toolmeta)
├── admin/                      ← پنل: مدل‌های مودم، پروفایل‌ها، لاگ‌ها، پل توسعه، تنظیمات
├── public/                     ← شورت‌کد [configrator_tool]
└── assets/                     ← CSS (RTL) + JS ابزار و پنل
configurator-agent/             ← پل توسعه (cfg-agent): ایجنت پایتونی روی سیستمِ متصل به مودم — README کامل داخل پوشه
docs/مودم‌ها-راهنمای-جامع.md     ← مستند راهنمای فارسی (اصل ۱ — با هر تغییر به‌روز می‌شود)
tests/harness.php               ← ۲۸ تست (موتور XML روی کانفیگ واقعی + تلنت زنده)
tests/provision_live.php        ← تست کامل زنده پروویژن
research/                       ← یافته‌های کالبدشکافی + ابزارهای تست پایتون + بکاپ کانفیگ
tools/                          ← PHP پرتابل برای تست (gitignore) + توکن گیت‌هاب (gitignore)
```

## نصب سریع

1. پوشه `configrator` → `wp-content/plugins`، فعال‌سازی افزونه.
2. **Configrator → تنظیمات**: IP مودم، اعتبارنامه تلنت، «IP این ماشین» (برای TFTP).
3. برگه با `[configrator_tool]` بسازید.
4. جریان تکنسین: «تست اتصال» → «شناسایی مودم» → انتخاب پروفایل → «انجام تنظیمات» → مشاهده پیشرفت و گزارش.

## توسعه

```bash
# ویندوز (PHP پرتابل در tools/php):
tools/php/php.exe -l <file.php>          # لینت سینتکس
tools/php/php.exe tests/harness.php      # هارنس ۲۸ تستی (خارج از وردپرس)

# لینوکس/سرور (محیط ابری — ببینید docs/DEV-ENVIRONMENT.md):
bash /home/z/my-project/scripts/dev.sh test    # هارنس + تست‌های پایتون اپ
bash /home/z/my-project/scripts/dev.sh lint    # php -l همه فایل‌ها
bash /home/z/my-project/scripts/dev-server.sh start   # وردپرس محلی :8080 (SQLite)
```

- محیط لینوکس: PHP استاتیک 8.3 + WP-CLI + وردپرس 7.1.2 fa_IR با SQLite (بدون sudo) — جزئیات کامل: [`docs/DEV-ENVIRONMENT.md`](docs/DEV-ENVIRONMENT.md)
- استانداردها: PHP 7.4+، بدون وابستگی خارجی، رشته‌های فارسی، لایه درایورمحور برای افزودن مدل/برند جدید.
- قانون پروژه: **بعد از هر تغییر کد**، فایل راهنمای جامع، مستندات مدل، و چهار فایل md ریپو به‌روز و کامیت/پوش شوند.
- پل توسعه (0.7.0): برای تست روی مودم واقعی، کاربر `configurator-agent/README.md` را می‌خواند و ایجنت را اجرا می‌کند؛ توسعه‌دهنده با `scripts/cfgctl.py` (سمت سندباکس) فرمان می‌فرستد و نتیجه می‌خواند.
