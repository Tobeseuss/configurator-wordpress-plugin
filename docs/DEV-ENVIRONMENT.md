# مستند محیط توسعه (Linux / سرور ابری)

این سند نحوه بازسازی و استفاده از محیط توسعه فعلی (محیط لینوکس بدون دسترسی root / sudo) را توضیح می‌دهد. معادل محیط ویندوزی قبلی (XAMPP + PHP پرتابل در `tools/php/php.exe`) است.

## ۱) اجزای نصب‌شده

| ابزار | نسخه | محل نصب | توضیح |
|---|---|---|---|
| PHP (استاتیک) | 8.3.14 | `/home/z/my-project/tools/php/php` | باینری استاتیک از dl.static-php.dev — بدون نیاز به نصب سیستمی |
| WP-CLI | 2.12.0 | `/home/z/my-project/tools/wp-cli.phar` | اجرا با `php -d memory_limit=1024M wp-cli.phar` |
| Composer | 2.10.3 | `/home/z/my-project/tools/composer.phar` | فقط برای ابزار dev (WPCS) |
| وردپرس | 7.1.2 fa_IR | `/home/z/my-project/wordpress/` | با **SQLite** (افزونه sqlite-database-integration) — بدون نیاز به MySQL |
| پایتون | 3.12 | سیستم | برای برنامه `configurator-app` و تست‌ها |

اکستنشن‌های PHP موجود: sockets، dom، zip، mbstring، zlib، curl، pdo_sqlite، gd، openssl (همه نیازهای پلاگین پوشش داده می‌شود).

## ۲) نصب وردپرس محلی

- مسیر: `/home/z/my-project/wordpress/` — پیکربندی در `wp-config.php`
- دیتابیس: SQLite از طریق drop-in `wp-content/db.php` (کپی از `wp-content/plugins/sqlite-database-integration/db.copy`)
- ادمین: `admin` / `configrator2026`
- پلاگین به‌صورت **سیم‌لینک** متصل است: `wp-content/plugins/configrator → ریپو/configrator` (تغییرات ریپو بلافاصله روی سایت محلی اعمال می‌شود)
- زبان: فارسی (fa_IR فعال)

## ۳) اجرا و تست

```bash
# سرور توسعه (wp server با router — پشتیبانی کامل از /wp-json):
bash /home/z/my-project/scripts/dev-server.sh start|stop|status
# → http://localhost:8080  (ادمین: /wp-admin)

# تست‌ها و لینت:
bash /home/z/my-project/scripts/dev.sh test    # هارنس PHP + تست‌های پایتون
bash /home/z/my-project/scripts/dev.sh lint    # php -l همه فایل‌ها
bash /home/z/my-project/scripts/dev.sh all     # هر دو
bash /home/z/my-project/scripts/dev.sh wp plugin list   # مثال wp-cli

# تست زنده مودم (نیاز به مودم واقعی روی شبکه):
/home/z/my-project/tools/php/php tests/provision_live.php
python3 configurator-app/tests/app_apply_live.py 192.168.100.1 300
```

## ۴) نکات و محدودیت‌های این محیط

- **sudo نیست** — هیچ نصب apt انجام نمی‌شود؛ همه ابزارها «پرتابل» داخل `/home/z/my-project/tools/` هستند.
- **phpcs/WPCS ناسازگار است** — باینری استاتیک PHP با PHP_CodeSniffer هنگ می‌کند (حتی روی فایل خالی). تا زمان نصب PHP سیستمی، لینت با `php -l` انجام می‌شود؛ composer.json + WPCS نصب‌اند تا بعداً استفاده شوند. `vendor/` و `composer.lock` در .gitignore هستند.
- **سرور** باید با `dev-server.sh` (setsid) اجرا شود تا با پایان سشن ترمینال نکشد.
- **REST:** مسیرها با permalink زیبا تست شده‌اند (`/%postname%/`)؛ بدون router فقط فرم `/?rest_route=/...` کار می‌کند.
- **تلنت/TFTP واقعی** از این محیط به مودم فقط اگر مودم همان شبکه باشد کار می‌کند؛ تست‌های آفلاین (هارنس) مستقل از مودم‌اند.
- **توکن گیت‌هاب:** طبق اصل ۳ در `tools/github-token.txt` (gitignore) + نسخه‌های پایدار بیرون ریپو در `/home/z/my-project/.secrets/github_pat.txt` و `/home/z/my-project/.env`. اسکریپت `scripts/restore-env.sh` پس از ریست محیط، credential گیت را بازسازی می‌کند.

## ۵) وضعیت تست در این محیط (2026-10-05)

| تست | نتیجه |
|---|---|
| `tests/harness.php` | ۲۶ پاس / ۱ شکست (فقط تست تلنت زنده — مودم فیزیکی در دسترس نیست) |
| `configurator-app/tests/test_core.py` | ۱۸/۱۸ پاس |
| `php -l` همه فایل‌ها | سالم |
| نصب/فعال‌سازی پلاگین روی وردپرس 7.1.2 + SQLite | بدون خطا؛ ۴ جدول ساخته شد؛ seed مدل Zoltrix HG8120C ✓ |
| REST پلاگین | ۲۳ مسیر ثبت شد؛ handshake بدون کلید → ۴۰۱ فارسی ✓؛ sync با کلید → مدل + اسکیما (۴ گروه) + docs ✓ |
| شورت‌کد `[configrator_tool]` | رندر RTL فارسی؛ برای مهمان پیام «وارد شوید» ✓ |
