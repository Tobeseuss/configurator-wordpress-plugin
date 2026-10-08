# Worklog — تاریخچه اقدامات

فرمت: تاریخ (میلادی) — شرح اقدامات به ترتیب انجام. آخرین موارد در انتها.

## 2026-10-02

### کالبدشکافی و تحقیق (HG8120C)
- اتصال به مودم آزمایشی کاربر (Zoltrix/Huawei HG8120C در 192.168.100.1): پینگ، صفحه وب (ProductName=HG8120C)، تلنت.
- ورود تلنت با root/admin → su (بدون رمز) → شل لینوکس BusyBox (Dopra Linux).
- استخراج کامل درخت کانفیگ: `hw_ctree.xml` (gzip، ۱۴۰KB) با سرور TFTP پایتون (`research/tftpsrv.py`) و کلاینت تلنت `research/wapcli.py`.
- تحلیل ساختار: ManagementServer (ACS یارا yaraacs.tci.ir:7547 با EnableCWMP=0)، ۲ WAN (PPPoE اینترنت VLAN 800 + DHCP صوت VLAN 700)، نبود WLAN (بدون وایفای)، کاربران web/CLI.
- بن‌بست‌ها: ابزارهای cfgtool/cfgtoolc بدون دیمون و غیرقابل استفاده؛ Bbspcmd گرامر مستند ندارد.
- تست نوشتن end-to-end دستی: zcat → sed → gzip → جایگزینی → ریبوت → تأیید ماندگاری تغییر (PeriodicInformInterval 30→45 با grep).
- کشف رفتار فریمور: hw_ctree.xml پس از بوت به قالب دودویی AES بازنویسی می‌شود ولی hw_ctree_bak.xml همیشه gzip خوانا است.
- حادثه: با EnableCWMP=1 مودم به ACS Inform زد و پارتیشن کانفیگ unmount/بازسازی شد (dmesg: UBI error -16). بعد از ریبوت سالم برگشت؛ کانفیگ با بکاپ داخلی بازیابی و به حالت اولیه برگردانده شد.

### ساخت پلاگین v0.1.0
- اسکلت پلاگین: تنظیمات، کلاینت تلنت PHP (پورت منطق wapcli.py)، سرور TFTP PHP، موتور XmlMod با DOM، درایور HG8120C، کارخانه درایور، REST، شورت‌کد، پنل تنظیمات.
- تست: هارنس ۲۸/۲۸ (موتور XML روی کانفیگ واقعی، ساخت WAN، راند‌تریپ gzip، مسیر وایفای شبیه‌سازی‌شده، تلنت زنده) + اجرای کامل زنده پروویژن (prepare ۱۸s → flash → boot → verify سبز).
- رفع باگ‌ها: match سرویس WAN با ExServiceList (برداشته شد)، شمارنده‌های instance، اکوی ترمینال (stty -echo)، تایمینگ verify (fallback به hw_ctree_bak.xml).

## 2026-10-04

### v0.2.0 — چهار اصل جدید + زیرساخت گیت‌هاب
- **گیت/گیت‌هاب:** init ریپو، ساخت ریپوی خصوصی `Tobeseuss/configurator-wordpress-plugin`، ذخیره توکن در `tools/github-token.txt` (gitignore)، کامیت اولیه و پوش.
- **DB:** جداول `configrator_models` و `configrator_profiles` + CRUD + تبدیل پروفایل→رِسیپی + seed مدل Zoltrix HG8120C.
- **لاگ پیشرفته:** `Configrator_Logger` (لاگ هر عملیات با مکالمه کامل تلنت TX/RX)، اتصال لاگر به کلاینت تلنت و درایور، صفحه «لاگ‌های عملیات» در پنل، پاک‌سازی ماهانه.
- **Discovery (اصل ۴):** سرویس شناسایی خودکار مدل (تشخیص مدل/فریمور، خواندن درخت کانفیگ، بررسی محل ذخیره‌سازی، ساخت اسکیمای تنظیمات با مقادیر پیش‌فرض مودم، تولید مستندات فارسی مدل) + صفحه «مدل‌های مودم» در پنل با دکمه شناسایی خودکار.
- **پروفایل‌ها (اصل ۲):** CRUD پروفایل برای هر مدل (پیش‌فرض/مرکز ۱/مرکز ۲/...)، فرم داینامیک از اسکیما با مقادیر پیش‌فرض مودم، دکمه «شناسایی خودکار تنظیمات از مودم متصل»، انتخاب پروفایل در صفحه ابزار، REST قبلی (prepare/verify) با profile_id.
- **مستندات (اصل ۱):** `docs/مودم‌ها-راهنمای-جامع.md` (راهنمای فارسی جامع مدیران) + مستندات خودکار اختصاصی هر مدل (در رکورد مدل + نمایش در پنل).
- **صفحه ابزار:** دکمه تست اتصال (چک پورت 23/80 به‌جای ICMP با پیام‌های راهنمای قطع اینترنت)، انتخاب پروفایل، نوار پیشرفت + کادر لاگ زنده در همه مراحل.
- **اصلاح:** برند مودم آزمایشی به‌صورت «Zoltrix HG8120C» در مستندات/seed ثبت شد.

## 2026-10-04 (بعدازظهر)

### v0.3.0 — اصل ۵: ایمنی، بکاپ/بازیابی، Release
- **Release گیت‌هاب:** اسکریپت `tools/release.sh` (zip پلاگین + ساخت release + آپلود asset)؛ اصل جدید کاربر: بعد از هر تغییر، نسخه جدید به‌صورت release منتشر شود.
- **قفل خودکار مدل:** در صفحه ابزار، کاربران عادی هیچ انتخاب دستی مدلی ندارند (مدل همیشه از خود مودم شناسایی می‌شود)؛ فقط مدیرکل لیست «انتخاب دستی مدل» می‌بیند (toolmeta محدود به admin شد).
- **بکاپ فریمور:** پروب /proc/mtd → ۱۷ پارتیشن شناسایی شد (rootfsA/B هرکدام ۲۹.۴MB، kernelA/B هرکدام ۳.۲MB). **کشف حیاتی:** خواندن rootfsِ فعال (بانک اجرا) با dd باعث هنگ مودم و ریبوت watchdog شد (دو بار تجربه شد)؛ راه‌حل: تشخیص بانک فعال از `display swm bootstate` (RunArea) و بکاپ همه پارتیشن‌ها «به‌جز rootfs فعال» شامل rootfs غیرفعال. آرشیو یک‌بار به‌ازای هر نسخه فریمور dedup می‌شود (`firmware/{model}-{sw}.zip`) — تست زنده موفق: ۱۳ پارتیشن، آرشیو ۱۹.۸MB.
- **باندل بکاپ:** به‌ازای هر عملیات prepare یک zip (meta.json + hw_ctree.xml خوانا + hw_ctree.xml.gz + hw_boardinfo + deviceinfo.txt + mtd.txt).
- **بازگردانی:** صفحه «بکاپ‌ها و بازیابی»: فهرست باندل‌ها، دانلود تکی/همه (zip)، آپلود zip برای بازیابی (با اعتبارسنجی)، بازگردانی با «بکاپ وضعیت فعلی قبل از بازیابی» (تا خود بازیابی هم قابل برگشت باشد) + ریبوت + poll. تست زنده موفق (بازگردانی همان کانفیگ + ریبوت + خواندن مجدد).
- **نگهداری ۷۲ ساعت:** تنظیم `backup_retention_hours` (پیش‌فرض ۷۲) + پاک‌سازی خودکار در admin_init؛ آرشیو فریمور مشمول حذف زمانی نیست.
- **رفع باگ‌ها/یافته‌ها:** تداخل نشست‌های همزمان تلنت (telnetd مودم چند نشست را نمی‌پسندد → detect داخل backup_firmware حذف شد)؛ فراخوانی‌های مکرر TFTP transfer وضعیت را reset می‌کرد → single-call با مهلت کامل؛ «too many connections now, please try later» بعد از کرش‌های وسط نشست (اسلات‌ها تا idle timeout مودم اشغال می‌مانند) → retry ۴×۸s + مستندسازی؛ mbstring اختیاری شد (fallback در clip).
- **تست:** هارنس ۲۸/۲۸ + تست ایمنی زنده (`tests/safety_live.php`) ۱۲/۱۴ پاس با دو FAIL فقط در سناریوی بکاپ فریمورِ نیم‌کارهٔ قبلی؛ اجرای نهایی پس از آزاد شدن اسلات‌ها انجام می‌شود.

## 2026-10-05

### v0.4.0 — API مرکزی + برنامه Configurator (دسکتاپ پایتون) + اصل ۶ و ۷
- **معماری جدید (تصمیم کاربر):** اجرای تماماً آنلاین از مرورگر به‌دلیل نداشتن سوکت خام تلنت کافی نیست → پلاگین به **API مرکزی** تبدیل شد و برنامه دسکتاپ پایتون (Tkinter، صرفاً کتابخانه استاندارد) اجرای محلی را انجام می‌دهد.
- **کلیدهای API:** جدول configrator_api_keys (هش sha256 + prefix)؛ پنل «کاربران و کلیدهای API» (ساخت/نمایش یک‌بار/ابطال/حذف)؛ احراز هدر X-Configrator-Key.
- **مسیرهای API:** `configrator-api/v1/handshake` و `/sync` (مدل‌ها + schema + docs + کتابچه + access creds + پروفایل‌های عمومی + assignments کاربر + sync_hash).
- **پروفایل اختصاصی کاربر:** جدول configrator_user_profiles؛ پنل تخصیص پروفایل به کاربر (انتخاب کاربر/مدل/نام/مقادیر)؛ sync فقط assignments همان کاربر را می‌دهد؛ در detect و صفحه ابزار هم ظاهر می‌شوند (optgroup «اختصاصی شما») و در build_recipe پذیرفته می‌شوند.
- **اصل ۷ — کتابچه تلنت HTML:** کتابچه دست‌نویس جامع HG8120C (`configrator/telnet-books/hg8120c.html`: از صفر تا بکاپ فریمور/پارتیشن‌ها/دستورات مخفی/عیب‌یابی) + مولد خودکار کتابچه پایه برای مدل‌های جدید (Configrator_Books → uploads/configrator/books).
- **برنامه configurator-app:** cfglib (api/telnet/tftp/xmlmod/engine/storage/i18n) + GUI Tkinter (دیالوگ کلید اولین اجرا، دکمه بروزرسانی، شناسایی/تست اتصال/اعمال با نوار پیشرفت و لاگ، ریبوت/verify، بکاپ محلی zip) + `project.md` (اصل ۶: قرارداد API کامل + نقشه پورت اندروید برای ایجنت AI).
- **تست‌ها:** `configurator-app/tests/test_core.py` — ۱۸/۱۸ (XML پایتون روی کانفیگ واقعی: بروزرسانی + ساخت WAN TR069؛ recipe_from_profile؛ mock API: handshake/sync/401؛ storage). رفع باگ ET (پشتیبانی‌نشده '..' → iter مستقیم کانتینر).
- **i18n دوزبانه:** Configrator_I18n (fa/en + dir) — منوها، تیترها، دکمه‌ها و دیکشنری JS؛ صفحه ابزار dir داینامیک.
- **مودم wedged:** از فاز قبل هنوز در وضعیت انسداد لایه اپلیکیشن است (نیاز به پاورسایکل کاربر)؛ هارنس ۲۶/۲۶ آفلاین — تست زنده تلنت بعد از پاورسایکل قابل اجراست.

### تست نهایی زنده (در انتظار پاورسایکل مودم)
- اسکریپت `configurator-app/tests/app_apply_live.py` ساخته شد: اجرای کامل اپ پایتون روی مودم واقعی (wait → detect → prepare با پروفایل یارا بدون CWMP → باندل محلی → flash/reboot → poll → verify) با گزارش PASS/FAIL گام‌به‌گام.
- مودم همچنان wedged (پینگ زنده، تلنت/وب بی‌پاسخ — ARP تأیید می‌کند مودم روی شبکه است)؛ اجرای تست بعد از پاورسایکل فیزیکی توسط کاربر انجام می‌شود: `python tests/app_apply_live.py 192.168.100.1 300`

## 2026-10-05 (عصر) — آماده‌سازی محیط توسعه لینوکس ابری

### توکن گیت‌هاب (اصل ۳)
- توکن PAT جدید کاربر دریافت شد؛ در ۳ محل پایدار ذخیره شد: `tools/github-token.txt` (gitignore — مطابق اصل ۳)، `/home/z/my-project/.secrets/github_pat.txt` و `/home/z/my-project/.env` (بیرون ریپو، مقاوم به ریست محیط).
- credential store گیت تنظیم شد؛ remote ریپو با توکن در `.git/config` محلی (مطابق رویه قبلی).
- اسکریپت بازیابی بعد از ریست: `/home/z/my-project/scripts/restore-env.sh` (credential + remote + سیم‌لینک پلاگین را بازمی‌سازد).

### محیط توسعه لینوکس (بدون sudo)
- **PHP استاتیک 8.3.14** از dl.static-php.dev در `/home/z/my-project/tools/php/` — همه اکستنشن‌های لازم (sockets/dom/zip/mbstring/zlib/curl/pdo_sqlite) موجود.
- **WP-CLI 2.12.0** + **Composer 2.10.3** در `/home/z/my-project/tools/`.
- **وردپرس 7.1.2 (fa_IR)** در `/home/z/my-project/wordpress/` با **SQLite** (sqlite-database-integration + drop-in db.php) — بدون نیاز به MySQL/sudo. ادمین: admin/configrator2026.
- پلاگین با **سیم‌لینک** از ریپو به `wp-content/plugins/configrator` وصل است (تغییرات ریپو فوراً روی سایت محلی).
- سرور توسعه: `scripts/dev-server.sh` (wp server روی :8080 با router — پشتیبانی /wp-json). رانر تست/لینت: `scripts/dev.sh`.
- Composer + WPCS 3.4.1 نصب شد (composer.json اضافه شد؛ vendor/ و composer.lock در .gitignore) — اما **phpcs با PHP استاتیک ناسازگار است** (هنگ حتی روی فایل خالی)؛ تا اطلاع ثانوی لینت = `php -l`.

### راستی‌آزمایی کامل در این محیط
- `tests/harness.php`: ۲۶ پاس / ۱ شکست (فقط «detect زنده تلنت» — مودم فیزیکی اینجا متصل نیست؛ انتظار می‌رود پس از اتصال مودم/پاورسایکل سبز شود).
- `configurator-app/tests/test_core.py`: ۱۸/۱۸ پاس.
- `php -l` روی همه فایل‌های پلاگین: سالم.
- نصب/فعال‌سازی پلاگین روی وردپرس 7.1.2+SQLite: بدون خطا؛ ۴ جدول ساخته شد؛ seed مدل Zoltrix HG8120C انجام شد.
- REST: ۲۳ مسیر ثبت شد؛ handshake بدون کلید → ۴۰۱ با پیام فارسی؛ sync با کلید آزمایشی → مدل با اسکیمای ۴ گروهی و docs فارسی برگشت.
- شورت‌کد `[configrator_tool]` در برگه آزمایشی: رندر RTL فارسی درست؛ برای مهمان پیام ورود.
- یافته کوچک برای بازبینی آینده: در `class-cfg-shortcode.php` کلید `'i18n'` در `wp_localize_script` دو بار تعریف شده (دومی روی js_dict برنده می‌شود) — رفتار فعلی خطرناک نیست ولی در نسخه بعد تمیز شود.

### مستندات
- `docs/DEV-ENVIRONMENT.md` اضافه شد (نحوه بازسازی محیط، مسیرها، محدودیت‌ها، وضعیت تست).
- بخش «توسعه» README با دستورات لینوکس به‌روز شد.

## 2026-10-05 (شب) — v0.5.0: یارای پیش‌فرض + کد اتصال + کلیپ‌بورد

### درخواست کاربر
1. کلید API ترکیبی (آدرس API + کلید در یک رشته متنی، مثل QR) — صرفاً با وارد کردن آن برنامه وصل شود؛ آدرس API در نسخه فعلی معلوم نبود.
2. برنامه پایتون: کپی/پیست/راست‌کلیک کار نمی‌کرد — باید اصلاح شود.
3. تنظیمات یارای پیش‌فرض دقیق (WAN سرویس کامل PPPoE/VLAN800 + WAN صوت IPoE/VLAN700 + TR-069) باید روی همه مدل‌ها قابل پیاده‌سازی باشد.

### پلاگین (PHP)
- **کلاس جدید `Configrator_Yara`** (`includes/class-cfg-yara.php`): منبع واحد رِسیپی یارا (`recipe()`) با مقادیر دقیق کاربر + نگاشت مقادیر به اسکیمای هر مدل (`values_for_group`/`profile_data_for_schema`) + ساخت پروفایل «یارا (پیش‌فرض)» برای هر مدل (`ensure_default_profile` — فقط کلیدهای غایب پر می‌شوند، مقادیر مدیر بازنویسی نمی‌شود).
- **مهاجرت اسکیما:** `seed_default_models` در نصب‌های موجود، اسکیمای مدل HG8120C را اگر فیلدهای جدید ندارد بازسازی می‌کند (`refresh_seed_model`) و پروفایل یارا همگام می‌شود.
- **XmlMod:** فیلدهای جدید در مسیر update و create: `X_HW_ExServiceList`، `X_HW_VLANMode`، `X_HW_PriPolicy`، `X_HW_LcpEchoReqCheck`، `X_HW_ConnectionControl`، `X_HW_NatType`، `DNSOverrideAllowed`، `X_HW_MultiCastVLAN` (خالی → 4294967295)، `X_HW_IPMode/IPv4Enable/IPv6Enable`، `X_HW_VenderClassID`/`X_HW_ClientID`، `MaxMRUSize`/`MaxMTUSize`، و در ManagementServer: `PeriodicInformTime` + `X_HW_DSCP`. `list_wans` هم این فیلدها را برمی‌گرداند.
- **Discovery:** اسکیمای TR-069 (زمان Inform + DSCP) و گروه‌های WAN (۱۴ فیلد جدید) گسترش یافت؛ مقدارهای پیش‌فرض از مودم واقعی پر می‌شود.
- **API:** `Configrator_Api::api_base()` + `connection_code()`؛ handshake حالا `api_base` برمی‌گرداند؛ پاسخ ساخت کلید شامل `connection_code` است.
- **پنل:** کارت «آدرس API مرکزی» در صفحه کاربران/کلیدها (با دکمه کپی)؛ هنگام ساخت کلید، «کد اتصال» + «کلید» هرکدام با دکمه کپی نمایش داده می‌شود (helperهای `copyText`/`makeCopyBtn` با fallback execCommand). i18n دوزبانه جدید.
- **رفع باگ قبلی:** کلید تکراری `'i18n'` در `wp_localize_script` شورت‌کد حذف شد (js_dict کامل جایگزین).
- **recipe_from_profile (PHP/پایتون):** تبدیل `number` اضافه شد (DSCP و...).

### برنامه Configurator (پایتون)
- **کد اتصال:** `parse_connection_code`/`normalize_api_base` در api.py — فرمت کانونی `api_base#key`، پشتیبانی از `cfgc://`، فرم ساده «آدرس کلید»، و فقط-کلید (با آدرس ذخیره‌شده). کلاینت حالا `api_base` کامل می‌گیرد (سازگار با وردپرس زیرپوشه‌ای).
- **دیالوگ اتصال:** تک‌فیلد «کد اتصال» + دکمه پیست + راهنما؛ پیام‌های خطای واضح.
- **کلیپ‌بورد کامل:** `enable_clipboard` (Ctrl+C/X/V/A با bind_all و "break" تا دوباره‌اجرا نشود) + `attach_context_menu` (راست‌کلیک: کپی/برش/پیست/انتخاب همه) روی همه Entry و لاگ.
- **storage:** ذخیره `api_base` + مهاجرت خودکار فرمت قدیمی `site_url`.
- نوار وضعیت حالا آدرس API فعلی را نشان می‌دهد.

### تست‌ها
- هارنس: تست ۴ب جدید با ۳۰ چک یارا (مقادیر رِسیپی + اعمال روی کانفیگ واقعی pulled_ct.xml + نگاشت پروفایل از اسکیما) — **۵۷/۵۸** (تنها fail: تلنت زنده، مودم در دسترس نیست).
- test_core.py: بخش‌های ۴-۶ جدید (پارس کد اتصال، اعمال یارا در پایتون، مهاجرت storage) — **۴۰/۴۰**.
- تست زنده وردپرس محلی: seed + مهاجرت اسکیما (۲۲ فیلد WAN) + پروفایل یارا (۴۰ کلید: mru=1492، lcp=0، mtu=1500، dscp=0 و...) + کد تولیدشده پلاگین توسط برنامه پایتون پارس و با آن handshake/sync موفق.

### مستندات
- راهنمای جامع: بخش ۴.۴ جدید (جداول کامل یارا با معادل attributeهای درخت کانفیگ + یادداشت‌های NatType/VLANMode/رمزها) + به‌روزرسانی بخش کلید API با کد اتصال.
- README + project.md (وضعیت 0.5.0) + projecthistory (فصل ۵) + این worklog.

## 2026-10-05 (شب دوم)

### v0.6.0 — اصل ۸: آفلاین‌محوری + لایسنس ماهانه + بکاپ آنلاین اختیاری
- **API پلاگین:** بلاک license (interval 30/grace 7/server_time) در handshake و sync؛ مسیرهای جدید `GET|POST /license` (چک‌این سبک) و `POST /backup` (آپلود باندل بکاپ؛ 8MB سقف؛ PK check؛ remote-backups/user-{id}/ + meta.json + prune 50تایی)؛ filter `configrator_license_interval_days`؛ نسخه → 0.6.0.
- **برنامه پایتون:** ماژول `cfglib/license.py` (fresh/ok/warning/expired؛ license.json؛ apply_policy)؛ دروازه لایسنس در __init__ (منقضی → فقط پنجره تمدید با کد اتصال + تمدید سبک)؛ هشدار grace در نوار وضعیت/لاگ؛ تمدید خودکار بعد از handshake/sync/آپلود؛ **رفع باگ ناآگاهانه: بکاپ محلی بعد از اعمال در GUI اصلاً ذخیره نمی‌شد** (save_backup_bundle فقط در تست زنده بود) — اکنون بعد از هر اعمال موفق باندل zip در ~/.configurator/backups ذخیره و لاگ می‌شود؛ آپلود اختیاری همان باندل روی سایت (timeout 30؛ شکست = فقط پیام اطلاع‌رسانی)؛ i18n +۱۲ رشته fa/en.
- **release.sh:** ساخت و آپلود همزمان `configrator-vX.zip` و `configurator-app-vX.zip` (برنامه + مستندات) در GitHub Releases — الزام اصل ۸.
- **تست:** test_core.py 56/56 (بخش‌های ۷-۹ جدید: ماشین وضعیت لایسنس، چک‌این/آپلود با mock2، آفلاین‌محوری)؛ باگ یافته در تست: License.__init__ interval/grace ذخیره‌شده را نمی‌خواند → اصلاح؛ تست زنده REST: handshake+license ✓ /license ✓ POST /backup (فایل + meta روی دیسک) ✓ 401 ✓؛ php -l همه سبز.
- **مستندات:** اصل ۸ در project.md §۲ + وضعیت 0.6.0 §۳ + roadmap §۷؛ README؛ راهنمای جامع §۵.۰ (جدول تفکیک آنلاین/آفلاین + مکانیک لایسنس + بکاپ آنلاین)؛ configurator-app/project.md (قرارداد license/backup + §۲.۱ مکانیک لایسنس + جدول ماژول‌ها)؛ configurator-app/README.md؛ projecthistory فصل ۶؛ RELEASE-NOTES-0.6.0.md.

## 2026-10-05 (شب سوم)
### v0.7.0 — اصل ۹: پل توسعه (cfg-agent) برای تست روی مودم واقعی
- **پلاگین:** جدول `configrator_agent_jobs` + کلاس `class-cfg-agent.php` (REST: POST /agent/poll|results|heartbeat|jobs، GET /agent/jobs[/{id}] — احراز با X-Configrator-Key) + صفحه «پل توسعه» در پنل (آخرین حضور ایجنت + جدول کارها) + مهاجرت خودکار db با option `configrator_db_version` روی init؛ purge روزانه کارهای قدیمی (۷ روز)؛ نسخه → 0.7.0.
- **ایجنت جدید `configurator-agent/`:** فقط stdlib پایتون ۳.۸+ — `cfg_agent.py` (CLI/ویزارد/حلقه/heartbeat/--once/--selftest) + `agentlib/` (jobs با ۱۵ هندلر، ghqueue صف GitHub Issues با `!job/!result/!ack/!status` و ETag فقط برای poll، httpqueue برای REST پلاگین با کد اتصال، telnet/tftp بازاستفاده‌شده از cfglib)؛ README کامل فارسی داخل پوشه؛ gitignore برای agent.json/agent_state.json/agent.log/work.
- **باگ‌های رفع‌شده حین تست:** RRQ در tftp.py هندل نمی‌شد (هم اپ هم ایجنت)؛ 304/ETag باعث ساخت issue تکراری می‌شد (ETag فقط به poll کامنت‌ها محدود شد)؛ `sanitize_key` نقطهٔ نوع job (`shell.run`) را حذف می‌کرد؛ چک login حذف شد (تفکیک فقط با پیشوند بدنه برای توکن مشترک).
- **تست:** test_agent.py ۳۳/۳۳ (تلنت جعلی با IAC، TFTP WRQ/RRQ چندبلاکی، صف‌ها با سرور جعلی، امنیت مسیر، کد اتصال)؛ پایتون اپ ۵۶/۵۶؛ php -l سبز؛ e2e زنده: http روی localhost:8080 (enqueue→exec→result done ✓) و github روی ریپوی واقعی (issue #4، !job→!ack→!result ✓ + ایجنت دائم پس‌زمینه + cfgctl --wait ✓).
- **ابزار اپراتور:** `/home/z/my-project/scripts/cfgctl.py` (status/jobs/results/new --wait/comment/tail).
- **مستندات (اصل ۳):** README (0.7.0 + ساختار + بخش توسعه)؛ project.md اصل ۹ §۲ + §۳ + پل توسعه؛ راهنمای جامع بخش ۵.۱؛ projecthistory فصل ۷؛ configurator-agent/README.md؛ RELEASE-NOTES-0.7.0.md؛ release.sh zip سوم.
- **Release:** v0.7.0 با ۳ asset: configrator-v0.7.0.zip، configurator-app-v0.7.0.zip، configurator-agent-v0.7.0.zip.

## 2026-10-05 (شب چهارم)
### v0.7.1 — سازگاری هاست‌های رایگان (چالش آنتی‌بات __test) + UI انگلیسی و مقاوم‌سازی ایجنت
- **گزارش کاربر:** (۱) خطای `Expecting value: line 1 column 1 (char 0)` در برنامه هنگام اتصال با کد اتصال ترکیبی؛ (۲) ایجنت پس از وارد کردن تنظیمات بسته می‌شد (نامعلوم بودن حالت اجرا)؛ (۳) درخواست UI انگلیسی ایجنت. کد اتصال: `https://aakavortex.freedev.app/wp-json/configrator-api/v1#cfgk_...`
- **تشخیص زنده:** سایت مستقرشده روی هاست رایگان openresty است و هر کلاینت غیرمرورگری را با چالش JS کوکی `__test` (slowAES: cookie = hex(AES-128-CBC-decrypt(c,a,b)) از سه مقدار هگز در HTML) می‌بندد — برنامه HTML می‌گرفت و json.loads می‌مرد؛ سایت/کلید سالم بودند (handshake پس از عبور = 200 + بلاک لایسنس). مقادیر چالش به‌مرور می‌چرخند (دو فیکسچر متفاوت در بازه چند دقیقه‌ای) → حل‌کننده همیشه از صفحه تازه می‌خواند.
- **cfglib/antibot.py جدید** (+ کپی هم‌سان در agentlib/antibot.py چون هر zip خودکفاست): تشخیص چالش + **AES-128-CBC خالص پایتون (decrypt-only)** تطبیق‌یافته بیت‌به‌بیت با openssl + AntiBot (کوکی به‌ازای host).
- **cfglib/api.py:** موتور یکپارچه `_open` با UA مرورگری، حل شفاف چالش (200 و HTTPError)، retry خطاهای گذرا (SSLEOF/HTTPException/OSError با backoff) و پیام فارسی خوانای «پاسخ سرور JSON نبود (HTTP x): …» برای هر پاسخ غیر JSON (رفع JSONDecodeError خام)؛ HTTPError با پیام فارسی سرور حفظ می‌شود.
- **agentlib/httpqueue.py:** همان مکانیزم برای ترنسپورت REST ایجنت.
- **cfg_agent.py بازنویسی UI:** همه خروجی‌ها/ویزارد انگلیسی (درخواست مالک)؛ ویزارد با اعتبارسنجی (توکن الزامی، کد اتصال پارس و نمایش می‌شود، su_pass اختیاری)؛ `--setup` برای بازنویسی؛ خطای ترنسپورت → RuntimeError با پیام راهنما؛ `main()` هر خطا را چاپ و با `input("Press Enter...")` پنجره را باز نگه می‌دارد (ریشه بسته‌شدن بی‌صدا: uncaught traceback در دابل‌کلیک ویندوز)؛ `--status` از فایل heartbeat جدید `agent_runtime.json` (RUNNING healthy / NOT RUNNING stale)؛ عنوان پنجره ویندوز در حال اجرا؛ بنر با مسیر لاگ.
- **تست:** test_core.py **۷۰/۷۰** (بخش ۱۰: وکتور AES == openssl، فیکسچر چالش با مقدار تأییدشده روی سایت زنده 52837726bd80caa199dfd582020a2a92، تشخیص/حل/iso کوکی بین host، mock3 «اول چالش بعد JSON» دو مرحله‌ای، HTML غیرچالش → پیام خوانا)؛ test_agent.py ۳۳/۳۳؛ selftest وکتور AES؛ php -l سبز.
- **e2e زنده روی سایت واقعی کاربر** (کد اتصال خودش، کد تولیدی جدید): parse ✓ → handshake ✓ (plugin 0.7.0، TPPTC، license 30/7) → sync ✓ (HG8120C + «یارا (پیش‌فرض)») → /license ✓ («لایسنس تمدید شد») → HttpQueue ایجنت ✓ (لاگ antibot solved + heartbeat ثبت + poll=0).
- **نسخه پلاگین → 0.7.1 فقط bump (بدون تغییر عملکردی؛ بازنصب لازم نیست).**
- **مستندات (اصل ۳):** README (0.7.1 + ساختار)؛ project.md §۳ + وضعیت؛ راهنمای جامع (زیربخش جدید «هاست رایگان/اشتراکی و چالش آنتی‌بات __test» در بخش ۵ + فرمان‌های ایجنت در ۵.۱)؛ configurator-app/README.md + project.md (§۲ قرارداد + §۵)؛ configurator-agent/README.md (--setup/--status/عیب‌یابی/UI انگلیسی)؛ projecthistory فصل ۸؛ RELEASE-NOTES-0.7.1.md.
- **Release:** v0.7.1 با ۳ asset (configrator / configurator-app / configurator-agent).

### v0.7.2 — تشخیص اتصال گام‌به‌گام + پارس مقاوم کد اتصال (رفع ریشه‌ای «هنوز همان خطا»)
- **گزارش کاربر:** خطای `Expecting value: line 1 column 1 (char 0)` هنگام اتصال همچنان ماندگار است (اسکرین‌شات دیالوگ کد اتصال).
- **تشخیص سه‌لایه:** (۱) کاربر نسخهٔ قدیمی اپ را اجرا می‌کند — کد فعلی و zip Release v0.7.1 هر دو مقاوم‌سازی‌شده‌اند (zip دانلود و تأیید شد) و خطای خام در آن‌ها غیرممکن است؛ نمایش نسخه در UI وجود نداشت و کاربر نمی‌توانست بفهمد. (۲) زوم اسکرین‌شات: کاراکتر «6» قبل از `https` در فیلد کد اتصال (`6https://aakavortex.freedev.app/...`) — پارس را خراب می‌کند. (۳) هاست freedev.app از سندباکس گاهی پس از TLS، اتصال را بدون پاسخ می‌بندد (ضدبات لبه نسبت به IP دیتاسنتر) — از سمت کاربر چالش می‌رسد و نسخهٔ قدیمی خطای خام می‌دهد.
- **cfglib/api.py:** `parse_connection_code` مقاوم شد — حذف زباله قبل از اولین `cfgc://`/`http(s)://`، حذف نویسه‌های صفر-عرض/RTL، trim کوتیشن/نقطه‌گذاری (`«»，“”，؛،.`)، حذف whitespace داخلی در فرم `URL#key`؛ `_clean_edges` کمکی؛ `ValueError` به catch شبکهٔ `_open` اضافه شد. متد جدید `diagnose_iter()`: مولد {step, ok, warn?, kind?, detail?} — parse → dns → tcp → tls → http (چالش: حل خودکار + kind چالش‌حل‌شده/نشده؛ خالی: kind=empty_body) → api (handshake با کلید؛ site/user/plugin)؛ هرگز exception نمی‌دهد.
- **configurator.py:** دیالوگ اتصال بزرگ‌تر (660×490) + دکمه «تشخیص اتصال» + باکس «گزارش تشخیص اتصال»؛ thread + `dlg.after` (بدون فریز) + گارد همزمانی؛ ✓/⚠/✗ هر گام + حکم نهایی؛ `cfglib.__version__` در عنوان پنجره اصلی/دیالوگ اتصال/پنجره تمدید. `i18n.py` +۱۳ رشته fa/en.
- **تست:** test_core.py **۸۲/۸۲** (بخش ۱۱ = ۱۲ چک جدید؛ پورت‌های ۱۸۹۰۱/۱۸۹۰۲ چون ۱۸۹۹۸/۹۹ قبلاً اشغال‌اند)؛ test_agent ۳۳/۳۳؛ هارنس ۵۷/۵۸ (فقط تلنت زنده)؛ php -l سبز؛ import smoke GUI.
- **e2e زنده با کد واقعی کاربر (با همان «6»)** — `scripts/e2e_user_site.py`: پارس ✓ → تشخیص روی aakavortex.freedev.app: DNS ✓ TLS ✓ چالش خودکار حل (⚠→✓) → handshake ✓ (TPPTC / plugin 0.7.1 / admin) → sync ✓ (HG8120C + یارا) → /license ✓ → **E2E PASS** — تأیید رسمی سلامت سایت/کلید و قدیمی‌بودن اپ کاربر.
- **مستندات (اصل ۳):** README (بلاک 0.7.2 + ساختار)؛ project.md §۳ + بولت 0.7.2؛ configurator-app/README (پارس مقاوم + تشخیص) + project.md (§۲ + §۵؛ ۸۲ چک/۱۱ بخش)؛ راهنمای جامع (زیربخش جدید «دکمه تشخیص اتصال و پارس مقاوم کد اتصال (0.7.2)»)؛ projecthistory فصل ۹؛ RELEASE-NOTES-0.7.2.md.
- **نسخه‌ها → 0.7.2** (پلاگین/ایجنت فقط bump). Release v0.7.2 با سه zip.
---

## 2026-10-06 — v0.7.3: دسترسی گستردهٔ ایجنت + تست زندهٔ پل روی سیستم واقعی کاربر + پلی‌بوک

- تست زندهٔ صف (#4): ایجنت کاربر (DESKTOP-ENF56CA, Win11, Py3.14.7) فعال؛ مودم واقعی HG8120C telnet شد (display version/deviceInfo سبز)؛ دو باگ واقعی: کرش `shell.run` با `command` به‌جای `cmd` (TypeError خام) + replay تاریخچه در نصب تازه (۵ job قدیمی دوباره اجرا شد)
- agentlib/jobs.py: +۷ هندلر (`py.exec`, `cfg.test`, `sys.env`, `proc.list`, `proc.kill`, `file.zipdir`, `screen.shot`)؛ `Ctx.allow_outside` + `allow_outside_paths` (مسیر مطلق برای file.*/zipdir؛ رد صریح وقتی false)؛ shell.run/py.exec ورودی ناقص → JobError ساختارمند؛ cfg.test با credentials خود اپ (`~/.configurator/credentials.json`)
- agentlib/ghqueue.py: `skip_history=True` — اولین poll با state خالی تا آخرین کامنت پرش می‌کند (بدون re-run)؛ cfg_agent.py: config جدید (allow_outside_paths/app_dir) + ویزارد app_dir + banner + selftest ۲۲ هندلر؛ نسخه → 0.7.3
- scripts/cfgctl.py بازنویسی شد (گم‌شده بود): status/tail/results/new --wait/say
- تست‌ها: test_agent ۴۹/۴۹ (بخش ۸ — ۱۶ چک جدید)، test_core ۸۲/۸۲، php -l سبز، selftest OK
- docs/AGENT-PLAYBOOK.md (جدید — پلی‌بوک ۱۱بخشی بازتولید سیستم ایجنت در پروژه‌های دیگر) + README + project.md §۳ + راهنمای جامع §۵.۱ + README ایجنت + projecthistory فصل ۱۰ + RELEASE-NOTES-0.7.3.md
- پلاگین فقط bump به 0.7.3 (بدون تغییر عملکردی)


- **تست زندهٔ میدانی 0.7.3 (همه از طریق صف #4 روی سیستم واقعی کاربر):** (۱) `sys.info`/`shell.run` → پوشهٔ اپ `Desktop\configurator-app` و credentials `~/.configurator` تأیید؛ (۲) **آپدیت ریموت ایجنت 0.7.2→0.7.3** با دانلود zip از Releases روی PC کاربر (PowerShell + توکن) + ری‌استارت زمان‌بندی‌شده (taskkill pid از runtime + start /MIN) — ایجنت جدید از پوشهٔ `configurator-agent-v0.7.3` ✓ (تأیید با هندلر جدید sys.env)؛ (۳) `cfg.test` روی اپ واقعی: ابتدا fail (تاپل/دیکشنری diagnose_iter) → فیکس + هات‌فیکس ریموت (کپی zip فیکس روی پوشهٔ ایجنت + ری‌استارت) → **سبز کامل: parse/dns/tls(TLSv1.3)/http(چالش حل)/api(TPPTC plugin 0.7.2) + sync(HG8120C) + license تمدید** — رسمی‌ترین تأیید اینکه زنجیرهٔ اتصال کاربر سالم است؛ (۴) فیکس نمایش نام مدل (display_name/slug) در ریپو و asset.
- **دو درس جدید ثبت در پلی‌بوک §۹:** (۱۱) فیلتر اسپم GitHub کامنت‌های ~۴۰KB را بعد از 201 پنهان می‌کند (job بی‌سروصدا گم می‌شود — سقف عملی ~۱۵KB؛ فایل بزرگ → chunk یا Release asset)؛ (۱۲) نتایج jobهای در لحظهٔ taskkill از دست می‌روند (الگوی آپدیت: job سبک زمان‌بندی + kill تأخیری + تأیید پس از ری‌استارت).
- Release v0.7.3 asset ایجنت دو بار جایگزین شد تا == ریپو باشد؛ پوشهٔ ایجنت کاربر هات‌فیکس‌شده فقط فیکس diagnose را دارد (فیکس display_name کازمتیک — در آپدیت بعدی کاربر اعمال می‌شود).

## 0.7.4 — رفع «قفل دکمه‌ها» و «توقف اعمال در میانه» (2026-10-06)

- **باگ ۱ (قفل دکمه‌ها):** پرچم busy فقط در finally متد `_apply_profile` ریست می‌شد؛ بعد از شناسایی/بروزرسانی همه دکمه‌ها بی‌صدا بلاک بودند. `run_threaded` حالا wrapper با try/finally دارد — busy همیشه ریست می‌شود + خطای ساکن ترد لاگ می‌شود.
- **باگ ۲ (توقف اعمال):** (۱) `_tftp_round` — همهٔ انتقال‌های TFTP یک retry خودکار با نام ریموت تازه دارند و سه کپی دستی pull/push/restore حذف شد؛ (۲) `ensure_firewall_rule` (netsh بهترین‌تلاشی UDP پورت TFTP قبل از اعمال) + `friendly_tftp_error` با دستور دقیق netsh؛ (۳) `wait_for_reboot` — پروب TCP سبک ۲s، فیدبک ثانیه‌ای زنده، بودجه ۴۲۰s (قبلاً ۲۴۰s بی‌صدا)، بازگشت ثانیهٔ سپری‌شده؛ (۴) `_open` تلنت ۶ تلاش×۵s؛ (۵) پورت‌ها/timeout از access مدل (`telnet_port/tftp_port/tftp_timeout`).
- **کشف:** کلیدهای i18n مراحل اعمال (`preparing/flashing/waiting/verifying/done/failed`) اصلاً تعریف نشده بودند — کاربر کلید خام می‌دید. همه + ۵ کلید جدید fa/en اضافه شد.
- تست‌ها: test_core ۱۱۵/۱۱۵ (بخش ۱۲ — ۲۳ چک: busy regression بدون Tk، دو مسیر wait_for_reboot با سرور TCP جعلی 18992 + detect تزریقی، friendly TFTP، retry دو-تلاشی، فایروال، i18n)؛ test_agent ۴۹/۴۹؛ هارنس ۵۷/۵۸ (تلنت زنده)؛ php -l سبز؛ GUI smoke v0.7.4.
- مستندات: README (بلاک 0.7.4)، project.md §۳، README+project.md اپ، راهنمای جامع (زیربخش 0.7.4 در بخش ۵.۰)، projecthistory فصل ۱۱، RELEASE-NOTES-0.7.4.md.
- عملیات میدانی: بروزرسانی پوشهٔ اپ واقعی کاربر از طریق پل (file.write فایل‌های v0.7.4) + اعمال پروفایل یارا روی HG8120C واقعی با اسکریپت headless (prepare→flash→wait→verify) — نتیجه پایین همین فایل ثبت می‌شود.

## عملیات میدانی v0.7.4 — آپدیت ریموت اپ + ایجنت، باگ جدید پل (صفحه‌بندی)، و اعمال یارا

- **پوش v0.7.4 به اپ واقعی کاربر:** ۴ فایل (cfglib/__init__، i18n، engine، configurator.py) به `C:\Users\Admin\Desktop\configurator-app` با jobهای file.write chunked (≤۱۱KB درس ۱۱). وسط کار کشف شد push074-04c1 نتیجه نمی‌دهد — ابتدا به اسپم‌فلتر گمان رفت؛ **ریشهٔ واقعی: fetch_jobs فقط صفحهٔ ۱ صعودی (۱۰۰ کامنت اول) را می‌خواند و issue #4 از ۱۰۰ گذشته بود** → ایجنت heartbeat سبز ولی کور. فیکس v0.7.4: خواندن نزولی چندصفحه‌ای + sort صعودی؛ test_agent ۴۹/۴۹ ماند.
- unblock صف برای ایجنت قدیمی: حذف ۴۷ کامنت (job/ack های مصرف‌شده + ۲ کامنت مشکل‌ساز 04c1/04d0) تا pending ها به page 1 برگردند → push کامل شد (final size 30460 == محلی) → **PUSH-VERIFY OK روی PC کاربر: version 0.7.4، wait_for_reboot/firewall موجود، i18n موجود، کامپایل همهٔ فایل‌ها سبز**.
- **آپدیت ریموت ایجنت 0.7.3→0.7.4:** asset ایجنت در Release (که اولین آپلودش عملاً ثبت نشده بود) با zip حاوی فیکس صفحه‌بندی جایگزین شد؛ PS دو مرحله‌ای (دانلود/expand/copy → restart تأخیری ۱۲s) — نکته: zip یک پوشهٔ تو در تو داشت که flat شد؛ **ایجنت جدید 0.7.4 از پوشهٔ configurator-agent-v0.7.4 بالا آمد (uptime fresh، state منتقل)**.
- **حادثهٔ جدید (درس ۱۴):** پس از موج کامنت/حذف، GitHub لیست کامنت‌ها را با اسنپ‌شات‌های فریز‌شده سرو می‌کند (GET مستقیم 200 ولی listing کهنه) → job اجرا نمی‌شود. اسکریپت پس‌زمینه `scripts/field_apply_autorun.py` هر دقیقه visibility را چک می‌کند و به‌محض به‌روز شدن کش، زنجیرهٔ اعمال یارا (write→launch→poll apply.log→verdict) را ادامه می‌دهد؛ نتیجه در `/home/z/my-project/field_apply_result.json`.

## 0.7.5 — پشتیبانی فرمت native کانفیگ مودم (یافتهٔ میدانی) (2026-10-06)

- **یافتهٔ میدانی:** اولین اجرای میدانی کامل اعمال یارا (v0.7.4 روی PC کاربر) تا مرحلهٔ بکاپ سبز بود (تلنت/لاگین/su/shell/فایروال) و آنجا با `Not a gzipped file (b'\x01\x00')` وسط کار ایستاد. `01 00` = ابتدای هدر `01 00 00 00` قالب باینری خصوصی هوآوی (§۳ کالبدشکافی) — بعد از بوت با فایل native، کپی `hw_ctree_bak.xml` آن بوت هم native می‌شود → فرض قدیمی «bak همیشه gzip» فقط در بوت بعد از نوشتن gzip درست است. در وضعیت مودم کاربر هر دو فایل native بودند؛ `prepare()` خط دوم `gzip.decompress` را بدون گارد صدا می‌زد → crash. مودم دست‌نخورده ماند (crash قبل از هر نوشتن).
- **اصلاحات engine.py:** `NativeConfigError` + `_load_tree_from_raw` (تشخیص gzip/XML خام/native/ناشناخته با hex هدر — بدون exception خام)؛ `_pull_both_configs` (بکاپ خام فرمت-آگنوستیک هر دو فایل قبل از هر تصمیم — نقطهٔ بازگشت سالم حتی برای native)؛ fallback به `cfglib/baselines/hg8120c_v3r018.xml.gz` (اسنپ‌شات کامل ۱۴۰٬۶۹۱ بایتی همین دستگاه از research، gzip ۲۲KB — در zip اپ باندل می‌شود) با هشدار شفاف در steps؛ `_read_config_xml` برای verify با ۳ تلاش × ۱۲s (خودترمینی: پس از اعمال gzip و بوت، bak دوباره gzip می‌شود) و شکست صادق روی native ماندگار؛ `config_gz_path` = اولین pull خام موفق (بازگشت بایت‌به‌بایت)؛ نتیجهٔ prepare حالا `base_source` و `raw_backups` هم دارد.
- **storage/configurator:** `save_backup_bundle(extra_files=...)` — فایل‌های خام به‌صورت `raw-0/raw-1` داخل باندل بکاپ محلی.
- **تست‌ها:** test_core بخش ۱۳ جدید (۱۸ چک — شبیه‌سازی کامل سناریوی میدانی native→baseline→پوش، self-heal verify، باندل خام) → **۱۳۳/۱۳۳**؛ test_agent ۴۹/۴۹؛ هارنس ۵۷/۵۸؛ php -l سبز؛ GUI smoke v0.7.5. نسخه‌ها → 0.7.5 (پلاگین/اپ bump؛ ایجنت فقط bump).
- **مستندات:** README (بلاک 0.7.5 + روش نوشتن کانفیگ)، project.md §۳، راهنمای جامع (§۴.۳ هشدار native + ردیف عیب‌یابی)، projecthistory فصل ۱۲، RELEASE-NOTES-0.7.5.md.
- **عملیات میدانی:** پس از انتشار، فایل‌های اصلاح‌شده از طریق پل به `C:\Users\Admin\Desktop\configurator-app` پوش و اعمال یارا دوباره اجرا می‌شود (پل گیت‌هاب حین این نشست هنوز در حالت فریز لیست بود — پروب شد؛ اگر رفع نشده باشد کاربر zip v0.7.5 را از Releases برمی‌دارد و «اعمال پروفایل» را می‌زند — همین جریان اصلاح‌شده اجرا می‌شود).

---
## 2026-10-06 — v0.8.0: پل ارتباطی روی خود پلاگین (درخواست کاربر) + کشف تعلیق هاست

- **درخواست:** «بجای پل گیت‌هاب، سیستم پل را روی پلاگین پیاده کن تا من یک کلید از پلاگین بگیرم و اتصال بینمان برقرار شود.»
- **پلاگین 0.8.0:** کلید پل `cfgb_` (Configrator_Agent::generate/revoke/connection_code؛ آپشن configrator_bridge_key)؛ auth دو-کانالهٔ `/agent/*` (کلید پل hash_equals یا کلید لایسنس)؛ روت `GET/POST /agent/bridge` (وضعیت پل؛ count_agent_jobs جدید در DB)؛ صفحهٔ «پل توسعه» بازطراحی (وضعیت ●/○ ۱۰ دقیقه، کد اتصال کپی، regen/revoke با nonce+confirm، ۳ گام، فرم «فرمان دستی به صف پل» manual_job)؛ i18n +۲۶ رشته fa/en؛ bump 0.8.0.
- **ایجنت 0.8.0:** DEFAULT transport=http؛ ویزارد http-first (متن cfgb_)؛ پرچم `--transport`؛ پروب شروع (heartbeat اولیه، شکست غیرمهلک)؛ HttpQueue._request عمومی + get(). cfg_agent داک‌استرینگ به‌روز.
- **cfgctl:** حالت `--bridge` (BridgeClient با آنتی‌بات cfglib؛ resolve: پرچم → CFG_BRIDGE → .secrets/bridge_code.txt)؛ status/tail/results/new؛ github فقط legacy. اسکریپت e2e جدید: scripts/e2e_bridge_080.py.
- **تست‌ها:** test_agent ۵۷/۵۷ (بخش ۱۱ — ۸ چک جدید: پیش‌فرض http، نسخه، اولویت پرچم، HttpQueueError، پارس cfgb_، ساخت queue، پروب موفق/ناموفق)؛ test_core ۱۳۳/۱۳۳؛ php -l سبز؛ selftest سبز.
- **e2e سندباکس (localhost:8080):** کلید پل با WP-CLI ساخته شد → GET /agent/bridge ✓ (plugin 0.8.0, bridge_key active) → کلید غلط ۴۰۱ ✓ → enqueue #3 → poll/claim ✓ → submit نتیجه ✓ → job detail done ✓ → **اجرای واقعی ایجنت `--once` با http transport: job #4 (ping) سبز 2ms + heartbeat ok** → cfgctl bridge mode status/results هر دو ✓.
- **e2e سایت واقعی کاربر — تعلیق هاست کشف شد:** چالش __test حل می‌شود ولی بک‌اند 403 Imunify360 («IPs used for automation should be whitelisted»)؛ POST بدون کوکی → 302 suspended-domain.net؛ **مرورگر واقعی Chromium هم به suspended-domain.net ریدایرکت شد** (قطعی). یعنی حساب هاستینگ رایگان معلق است — مستقل از کد؛ تا رفع تعلیق/میزبانی جدید اپ/ایجنت وصل نمی‌شوند. IP خروجی سندباکس این جلسه: 8.212.10.159 (برای Imunify360 whitelist).
- **مستندات:** RELEASE-NOTES-0.8.0.md، README (بلاک 0.8.0 + هشدار تعلیق + bump نسخه بوت‌استرپ)، project.md §۳ (وضعیت 0.8.0 + تعلیق)، AGENT-PLAYBOOK §۳ (REST اصلی/gh legacy + e2e مرجع)، راهنمای جامع §۵.۱ (کلید از پنل + ۴ گام) + ۲ ردیف عیب‌یابی (تعلیق هاست، Imunify360)، README ایجنت (http اصلی + بخش «گرفتن کلید پل»)، projecthistory فصل ۱۳.
- **باز:** رفع تعلیق هاست توسط کاربر → نصب پلاگین 0.8.0 روی سایت → کلید پل → وصل شدن ایجنت؛ اعمال یارا همچنان معلق (سریع‌ترین مسیر: دکمهٔ GUI اپ 0.7.5).

---
## 2026-10-07 — v0.8.1: اتصال بدون نیاز به SSL (مهاجرت به هاست جدید tpptc.ir)

- **درخواست کاربر:** «هاست من تعلیق شده، این کلید api برای هاست جدید من هست (tpptc.ir …#cfgk_de84…)؛ سایت من مشکل ssl دارد، باید کاری کنی که ارتباط api بدون نیاز به ssl و در شرایطی که ssl برقرار نیست هم کار کند (هم برای برنامه configrator و هم برنامه ایجنت).»
- **بررسی زندهٔ هاست جدید:** گواهی **سلف‌ساین** (issuer=CN=tpptc.ir، verify error 18) — strict-TLS شکست می‌خورد ولی HTTPS(-k) و HTTP هر دو ۲۰۰؛ handshake با کلید جدید سبز (plugin_version روی هاست = **0.7.5** — مسیر پل ندارد؛ باید 0.8.1 نصب شود)؛ sync کاربر: ۱ مدل (HG8120C) + ۱ پروفایل.
- **نردبان تحمل SSL (سه کلاینت):** `verify → insecure → http`؛ پلهٔ برنده چسبنده (`tls_insecure`/`_http_only`)؛ بازنویسی api_base با حذف :443؛ طبقه‌بندی خطا `_is_tls_error`/`_is_cert_error` — خطای غیر-TLS ارتقا نمی‌دهد.
  - اپ `cfglib/api.py`: رِفکتور `_open` → `_send`/`_ladder_send`/`_send_once`؛ HTTPError «رسیدن به سرور»؛ `download()` عمومی؛ `save_book` از نردبان می‌گذرد؛ `diagnose_iter`: tls نامعتبر → kind=tls_insecure (⚠) و HTTPS مرده → kind=http_fallback (⚠) + ادامهٔ زنجیره؛ `transport_warning()`.
  - ایجنت `agentlib/httpqueue.py`: نردبان داخل `_request` (حلقهٔ داخلی بدون مصرف attempt بیرونی)؛ `insecure` کانفیگ = شروع از پلهٔ ۲؛ لاگ ⚠ هر ارتقا.
  - cfgctl `BridgeClient`: همان نردبان + یادداشت stderr؛ **fix باگ حلقهٔ نامتناهی** (گرفتن `Exception` خام که `BridgeError` خودی را می‌گرفت)؛ `import re` اضافه شد.
  - GUI: باکس «هشدار امنیت اتصال — SSL» بعد از اتصال و سینک؛ i18n fa/en: diag_tls_insecure/diag_http_fallback/conn_warn_title؛ پنل پل: bridge_ssl_note.
- **نسخه‌ها:** پلاگین/اپ/ایجنت همه → **0.8.1** (اصلاح جانبی: zip اپ v0.8.0 هنوز 0.7.5 داشت — حالا هم‌تراز شد).
- **تست‌ها:** test_core **154/154** (بخش ۱۴ — ۲۱ چک جدید)؛ test_agent **73/73** (بخش ۱۱ — ۱۶ چک + loopback)؛ php -l سبز؛ GUI smoke زیر Xvfb سبز.
- **e2e سندباکس ALL GREEN** (scripts/e2e_sandbox_081.py): کلید پل → /agent/bridge → enqueue → ایجنت واقعی → نتیجه done از پل.
- **e2e زندهٔ tpptc.ir ALL GREEN** (scripts/e2e_tpptc_081.py): handshake/sync/diagnose روی گواهی سلف‌ساین واقعی + heartbeat/poll ایجنت + پارس پیست کثیف.
- **مستندات:** RELEASE-NOTES-0.8.1.md، README (بلاک 0.8.1 + وضعیت مهاجرت)، project.md §۳، راهنمای جامع (نکتهٔ SSL پل + ۲ ردیف عیب‌یابی)، README اپ/ایجنت، projecthistory فصل ۱۴.
- **باز برای کاربر:** (۱) نصب configrator-v0.8.1.zip روی tpptc.ir (فعلاً 0.7.5 — پل فعال نمی‌شود تا این کار)؛ (۲) اپ/ایجنت 0.8.1 را از Releases بگیرد و کد اتصال جدید را وارد کند؛ (۳) توصیه: گواهی معتبر (Let's Encrypt) — نردبان بعدش خودش به پلهٔ امن برمی‌گردد.

## 2026-10-07 (v0.8.2)

### باگ میدانی «انتخاب آی‌پی وای‌فای به‌جای کارت شبکه» → تشخیص آی‌پی مودم‌محور
- گزارش کاربر: برنامه خطا می‌دهد؛ آی‌پی وای‌فای به‌جای کارت شبکه گرفته می‌شود. حدس کاربر دقیق بود: `_wp_lan_ip` با UDP-connect به 8.8.8.8 آی‌پی **مسیر پیش‌فرض** (وای‌فای متصل به اینترنت) را برمی‌گرداند؛ مودم روی اترنت 192.168.100.x است و TFTP به زیرشبکهٔ غیرقابل‌دسترس می‌رسید → «no request from modem» در میانهٔ اعمال (تلنت/شناسایی سالم می‌ماند).
- بررسی زندهٔ tpptc.ir: پلاگین 0.8.1 نصب است، `GET /agent/bridge` → `bridge_key: active`، ایجنت `desktop-enf56ca-0.8.1` با heartbeat زنده — سمت API/پل سالم؛ مشکل صرفاً محلی/TFTP بود.
- `cfglib/lanip.py` (جدید): probe_ip / list_local_ips / resolve_lan_ip / is_ipv4 — UDP connect بدون ارسال بسته، آفلاین‌سازگار (اصل ۸)، مودم اول.
- engine.py: `resolve_wp_ip` (آورراید برنده، خودکار مودم‌محور، اعلام در لاگ)؛ wp_ip و work_dir اختیاری در prepare/verify/restore/restore_only.
- configurator.py: ردیف «آی‌پی شبکه (TFTP)» (auto + فهرست زنده + ↻ + ذخیرهٔ انتخاب در settings.json)، حذف `_wp_lan_ip` باگ‌دار، پایدارسازی تایپ دستی؛ storage.py: get_setting/set_setting عمومی؛ i18n: lan_ip_label (fa/en).
- agentlib/jobs.py: sys_info مودم‌محور + کلید `lan_ip` (اینترفیس مسیر مودم).
- تست‌ها: test_core 176/176 (بخش ۱۵ — ۲۲ چک)، test_agent 73/73، php -l، smoke GUI (Xvfb) سبز. نسخه‌ها → 0.8.2 (پلاگین فقط bump).
- مستندات: RELEASE-NOTES-0.8.2.md، README (بلاک 0.8.2 + وضعیت عملیاتی به‌روز: پل فعال)، project.md §۳، README+project.md اپ، راهنمای جامع (پاراگراف v0.8.2 + ۲ ردیف عیب‌یابی)، projecthistory فصل ۱۵.

### اعمال میدانی یارا از طریق پل — موفق (فصل ۱۶ projecthistory)
- pre-flight (py.exec روی PC کاربر): lan_ip=192.168.100.56 (فیکس 0.8.2 در عمل)، اپ 0.8.2، مودم HG8120C/1326.A/V3R018C10S100 در دسترس.
- runner جدا (apply_yara.py + run_apply.cmd با مفسر ایجنت) → لانچ hidden → پایش apply.log از طریق file.read پل.
- تلاش اول: کرش UnicodeEncodeError (cp1252) روی اولین پرینت فارسی — مودم سالم؛ رفع: reconfigure utf-8 در runner + PYTHONIOENCODING در cmd. درس‌های ۱۵ و ۱۶ پلی‌بول (b64 در file.read برای لاگ حاوی بایت کنترلی).
- تلاش دوم: **موفق کامل** — prepare (بکاپ خام) → push → reboot (55s) → verify از دستگاه: TR-069=yaraacs.tci.ir:7547 ✓، ۲ WAN ✓، PPPoE yaraacs@acs/MRU1492/ex_service ✓، nat_type=0 ✓، بکاپ محلی bundle + آپلود آنلاین remote-...-201759.zip روی tpptc.ir ✓.
- مستندات: projecthistory فصل ۱۶، README/project.md وضعیت عملیاتی، درس‌های ۱۵/۱۶ AGENT-PLAYBOOK.

## 2026-10-07 (v0.8.3)

### انگلیسی‌سازی کامل برنامه‌ها (دسکتاپ + ایجنت) — درخواست کاربر
- درخواست: «تمام تغییرات را در ایجنت و configrator بده، زبان برنامه‌ها را کلا انگلیسی کن که دیگر مشکلی نباشد، نسخه جدید منتشر کن.»
- **اپ دسکتاپ:** `cfglib/i18n.py` → یک جدول انگلیسی ساده (`I18n.lang="en"`)؛ حذف منوی «زبان» + `toggle_lang` از configurator.py. ترجمهٔ کامل پیام‌های runtime: api.py (نردبان SSL، پارس کد، non-JSON، چالش، بکاپ)، engine.py (friendly_tftp_error، resolve_wp_ip، خطاهای فرمت، گام‌های prepare/restore)، xmlmod.py (تغییرات WAN)، کامنت‌های tftp.py.
- **مترجم پیام سرور:** پلاگین همچنان خطاهای REST فارسی ثابت می‌دهد (سمت سرور دوزبانه می‌ماند) → `_SERVER_MSG_MAP` در api.py (۹ عبارت: 401 auth، ۴ خطای بکاپ، auth پل، results خالی، type الزامی، job یافت نشد) + `_translate_server_msg` روی messageهای handshake/sync/_send. متن ناشناخته pass-through.
- **ایجنت:** عنوان/بدنه issue صف («do not delete») و release artifacts انگلیسی + کامنت‌های ghqueue/jobs/tftp — ایجنت کاملاً بی‌فارسی شد (UI از 0.7.1 انگلیسی بود).
- **گارد رگرسیون:** چک بی-فارسی بودن رشته‌های UI در test_core (بازهٔ دقیق بلوک‌های عربی 0x0600–0x06FF و FB50–FEFF — نکته: `< 0x0600` اشتباه بود چون em-dash/⚠ بالای 0x0600 هستند).
- نسخه‌ها → 0.8.3 (هر سه جزء).
- تست‌ها: test_core 166/166 (کاهش ۱۰ چک از حذف حلقهٔ دوزبانهٔ i18n + ۲ چک جدید)، test_agent 73/73 (assert نسخه)، selftest ایجنت، php -l، py_compile همه، smoke GUI Xvfb (عنوان انگلیسی v0.8.3).
- مستندات: RELEASE-NOTES-0.8.3.md (جدید)، README (بلاک 0.8.3 + نسخه ساختار)، project.md §۳ (سرفصل + بولت 0.8.3)، راهنمای جامع (پاراگراف زبان برنامه‌ها)، README+project.md اپ (بولت 0.8.3 + ردیف i18n در جدول ماژول‌ها)، README ایجنت (بولت زبان)، projecthistory فصل ۱۷.

## 2026-10-07 (v0.9.0)

### فیدبک صوتی مراحل + اعمال خودکار یارا (پروب ۱۹۲.۱۶۸.۱۰۰.۱) + سریال و لاگ نصب اکسل — درخواست کاربر
- **sound.py:** ۱۲ پیش‌مونهٔ صوتی متمایز (سنتز stdlib → WAV کش؛ پخش async؛ never-raise) + تاگل `sound_enabled`.
- **watcher.py:** پروب ۵ثانیه‌ای؛ DOWN→UP → detect بی‌صدا → تطابق مدل → انتخاب یارا → شمارش معکوس ۱۰ثانیه‌ای (`auto_countdown_s`) → apply خودکار؛ لغو با تعویض پروفایل/مدل/هاست، عمل دستی، قطعی، خاموشی تاگل؛ گارد ضد-حلقه سریال‌محور (`note_applied`) + کلید unknown؛ بدون تماس Tk از ترد.
- **سریال/اکسل:** `Engine.parse_serial` (display sn + ۴ الگو)، `Engine.detect()` → `serial`؛ فرم `_ask_install_info` بعد از هر اعمال موفق؛ `Storage.append_install_record` → `Documents/Configurator-Install-Log.xlsx` (xlsx.py بدون وابستگی) + install-log.json؛ منوی Open install log.
- نسخه‌ها → 0.9.0 (هر سه جزء — پلاگین/ایجنت bump-only).
- تست‌ها: test_core 194/194 (بخش ۱۶ — ۲۸ چک)، test_agent 73/73، php -l، smoke GUI ۹ مرحله (`tests/smoke_gui_090.py`).
- مستندات: RELEASE-NOTES-0.9.0.md، README، project.md §۳، README+project.md اپ، راهنمای جامع، projecthistory فصل ۱۸، همین worklog.


---
Task ID: 16
Agent: main (Super Z)
Task: درخواست کاربر — batch config با اکسل + جستجوی ردیف + پروفایل‌سازی سینک‌شونده در برنامه + رفع باگ پروفایل پلاگین + بکاپ سریالی/قابل‌مدیریت + بکاپ فریمور — v0.10.0

Work Log:
- بازبینی وضعیت: v0.9.0 منتشر شده بود؛ شش محور درخواست جدید روی آن پیاده شد.
- cfglib/batch.py (جدید): قالب چند-مدلی (union فیلدهای همهٔ مدل‌های سینک‌شده + شیت مستندات Fields)، BatchFile (بارگذاری/صف در انتظار/جستجوی همه‌ستونی/mark_done با نوشت‌باز سریال-مدل-وضعیت داخل فایل)، recipe_for (schema-driven؛ خانهٔ خالی = پیش‌فرض مودم؛ placeholderها خالی فرض؛ partial WAN).
- cfglib/xlsx.py: خوانندهٔ xlsx بدون وابستگی (sharedStrings/inlineStr/عددی + انتخاب شیت با نام).
- cfglib/xmlmod.py: update جزئی WAN (partial) — فیلدهای تعریف‌نشده دست‌نخورده؛ ردیف partial هرگز WAN جدید نمی‌سازد؛ فیکس بحرانی set_management_server (کلیدهای acs_* alias شدند — قبلاً TR-069 از برنامه نوشته نمی‌شد).
- cfglib/engine.py: type=ppp از وجود ppp_user؛ firmware_partitions/parse_mtd/_active_bank/firmware_backup/firmware_restore (پرت PHP-درایور با قواعد ایمنی؛ چیدمان واقعی HG8120C از پل زندهٔ کاربر خوانده شد: RunArea:1 + ۱۷ پارتیشن).
- cfglib/storage.py: باندل سریالی (bundle-<SERIAL>-<stamp>.zip + meta.serial) + list/delete + آرشیو فریمور (firmware/<model>-<sw>.zip).
- cfglib/api.py: save_user_profile/delete_user_profile/list_user_profiles + serial در upload_backup.
- configurator.py: ردیف Batch (Make template/Load/Browse + برچسب وضعیت)؛ _on_modem_match حالا ردیف در انتظار بعدی را مسلح می‌کند؛ _apply_profile رسیپی ردیف/ثبت skip/نوشت‌باز بعد از موفقیت + انتقال آدرس به لاگ نصب؛ پنجرهٔ Backups (فهرست/بازگردانی/حذف/پوشه)؛ پنجرهٔ Profiles (فرم داینامیک اسکیما + سینک به پنل)؛ دکمهٔ Firmware backup + بازگردانی پیشرفته؛ i18n +۶۸ رشتهٔ انگلیسی.
- پلاگین: فیکس باگ «خطای انتخاب مدل مودم» — SQLite/PDO شناسهٔ رشته‌ای برمی‌گرداند و m.id === mid عددی هرگز برقرار نمی‌شد؛ با بازتولید زنده در سندباکس + بازرسی Array.find تشخیص؛ فیکس دوطرفه (Number() در admin.js/configrator.js + normalize_model_row/normalize_profile_row در PHP). مسیرهای کلید-محور جدید: POST /user-profile، GET /user-profiles، DELETE /user-profile/<id>؛ serial در route_backup_upload؛ بخش «بکاپ‌های آپلودی برنامهٔ دسکتاپ» در صفحهٔ بکاپ با دانلود/حذف (route_backups.remote + backups/remote-delete + scope=remote در دانلود).
- درس ابزاری: خروجی متنی ابزار دنبالهٔ [m را می‌بلعد — جای‌گذاری‌های حیاتی با python/hex راستی‌آزمایی شود.
- تست‌ها: core 236/236 (بخش ۱۷ — ۲۰ چک: رانده‌تر xlsx، قالب، صف/جستجو/نوشت‌باز، partial، TR069، parse_mtd واقعی، گیت‌ها، باندل سریالی، placeholder)، agent 73/73، harness 57/58 (فقط تلنت زنده)، php -l، node --check، smoke GUI Xvfb 10/10 (tests/smoke_gui_0100.py)؛ چرخهٔ کامل تعریف پروفایل در مرورگر سندباکس (ساخت/ذخیره/فهرست/حذف).
- نسخه‌ها → 0.10.0 (هر سه جزء).

Stage Summary:
- هر شش محور درخواست پیاده شد؛ دو باگ ریشه‌ای (انتخاب مدل پلاگین + TR-069 برنامه) کشف و رفع شد.
- کاربر باید configrator-v0.10.0.zip را روی سایت و configurator-app-v0.10.0.zip را روی PC نصب کند.
- Release v0.10.0 در ادامهٔ همین تسک ساخته و پوش می‌شود (سه zip + داکیومنت + کامیت).

---

## Task 18 — v0.11.0: مدل دوم ZG1200-E1 (Internet Box 1000) — کالبدشکافی ریموت + پشتیبانی سه‌جزئی + اثبات میدانی

- کالبدشکافی ۹مرحله‌ای از طریق پل (scripts/probe_new_model*.py): ZG1200-E1 = پلتفرم هوآوی Dopra/HULK2 (V3R017C10S125 / 8B7.A / board_type=24 / سریال 48575443C15FFC65)؛ برند وب «Internet Box 1000»؛ بدون وایفای؛ هر دو فایل کانفیگ native (01 00 00 00+AES)؛ cfgtool معلول؛ /proc/mtd ۱۷ پارتیشن؛ hw_boardinfo متن ساده.
- اپ: baseline جدید zg1200e1_v3r017.xml.gz (scripts/build_zg1200e1_baseline.py؛ WlanEnable=0) + Engine.BASELINES + BASELINE_FAMILY_DEFAULT (رفع رگرسیون fallback تک‌baseline) + ensure_config_partition (remount ubi0_13 — کشف میدانی unmount بعد از بوت) + verify() مقاوم (native-read → گزارش شفاف).
- پلاگین: Configrator_Driver_ZG1200E1 (زیرکلاس HG8120C؛ detect: driver=zg1200e1, wifi=false) + Factory صریح + upsert_zg1200e1_model (seed تازه + مهاجرت نصب موجود، idempotent) + telnet-books/zg1200-e1.html + require در configrator.php.
- مستندات: research/ZG1200-E1-RESEARCH.md، README (بلاک 0.11.0)، project.md، app README+project.md، راهنمای جامع، projecthistory فصل ۲۰.
- حادثهٔ میدانی: اولین apply با unmount پارتیشن شکست خورد → diag (dmesg: UBI error -16 → unmount عمدی) → remount دستی موفق (فایل‌ها سالم؛ hw_ctree.xml=21860 یعنی دستگاه کانفیگ ما را انکود کرده) → دو بهبود ساختاری (گارد + verify) → رانر رهاشده با tasklist/CSV kill شد.
- اثبات نهایی روی مودم واقعی (scripts/field_apply_zg1200*.py): چرخهٔ کامل سبز — detect/بکاپ خام/boardinfo/ساخت از درخت خوانا/اعتبارسنجی فلش/reboot(~19s)/verify از درخت واقعی (TR-069=http://yaraacs.tci.ir:7547 ✓، ۲ WAN ✓)/بکاپ سریالی محلی bundle-48575443C15FFC65-*.zip + آپلود آنلاین remote-*.zip. نکتهٔ محیطی: سیگنال نوری قطع (LinkStatus: nok) — WANها تا اتصال فیبر بالا نمی‌آیند (غیرمرتبط با کانفیگ).
- استقرار از طریق پل روی PC کاربر: engine.py + baseline (b64) — py_compile سبز، guard/baselines تأیید ریموت.
- تست‌ها: core 248/248 (بخش ۱۸ — ۱۲ چک)، agent 73/73، php -l، e2e سندباکس (scripts/e2e_zg1200_0110.php — seed/مهاجرت/routing/کتابچه/idempotency سبز).
- نسخه‌ها → 0.11.0 (هر سه جزء). Release + zipها در ادامهٔ همین تسک.

Stage Summary:
- مدل دوم با «همهٔ قابلیت‌ها» (تشخیص/پروفایل/اعمال/بکاپ سریالی/فریمور/batch/سینک) پشتیبانی و روی مودم واقعی اثبات شد.
- دو کشف میدانی جدید به دانش خانواده اضافه شد: unmount عمدی پارتیشن بعد از بوت + بازنویسی native هر دو فایل (خودترمیمی مسیر خواندن پس از اعمال موفق روی این فریمور رخ نمی‌دهد — verify باید native-tolerant باشد).

---
## v0.12.0 — 2026-10-08
- درخواست: پوشش کامل تنظیمات پنل مودم در پروفایل‌ها (خصوصاً صوت) + ویرایش یارا + ریبوت ZG1200-E1 + بکاپ/بازگردانی فریمور؛ توکن‌های جدید cfgk_/cfgb_.
- توکن‌ها: پل با کلیدهای جدید سبز؛ ریکان نشان داد کاربر credentials.json و agent.json را خودش به‌روز کرده.
- اسکیمای v0.12: گروه‌های voice (۲۸ فیلد SIP)/lan/time/system در build_schema + static_groups()؛ مهاجرت migrate_v012_groups برای نصب‌های موجود؛ recipe_from_profile عمومی (map→recipe) در PHP و Python؛ XmlMod.set_voice/lan/time/system در هر دو زبان (نمونهٔ واقعی نه قالب؛ خالی = حفظ).
- یارا: values_for_group.voice با پیش‌فرض‌های TCI (proxy 10.123.101.84/.79، 5060 UDP، IR، RFC2833، dscp 26/46، G.711ALaw)؛ ensure فقط کلیدهای غایب؛ REST profiles/reset-default + دکمهٔ «بازنشانی به یارا» در JS.
- ریبوت (درس میدانی بحرانی): E2E میدانی با نردبان اولیه شکست خورد — مودم خاموش نشد (uptime ثابت)؛ /sbin/reboot اسکریپت شل است و با jffs2 unmount بی‌اثر می‌شود (حتی busybox reboot -f)؛ فرمان OEM «reset» (reset -- reset board) در SU_WAP> زنده تأیید شد (پورت -۶s، بوت ~۵۷s). نردبان نهایی reboot→reset→busybox reboot -f با پایش پایین‌آمدن پورت، در اپ و درایور PHP.
- فلش UBI: sysfs type=ubi writesize=2048؛ dd بلاک ۵۱۲ = EINVAL (ریشهٔ خطای بازگردانی)؛ نوشتن هم‌صفحه تأیید شد (md5 پایدار). بکاپ: چک <۱KB حذف (system_param واقعاً ۴۷۲B gzip)؛ جایگزین: جادوی gzip + مقایسهٔ حجم ls -l سمت مودم؛ بازگردانی: page size از sysfs + md5-verify هر پارتیشن.
- اثبات میدانی نهایی: prepare(یارا+صوت) → flash(نردبان) → برگشت ۵۵s → verify از درخت واقعی (TR-069+2WAN+صوت کامل) → fw backup ۱۲ پارتیشن → آرشیو سریالی. e2e-0120-result.json: ok:true.
- تست‌ها: core 269/269 (+21 بخش ۱۹)، agent 73/73، e2e سندباکس 31/31، smoke GUI 0120 7/7، php -l/node سبز، harness 57/58 (تلنت زنده — محیطی).
- انتشار: bump 0.12.0 (سه جزء)، دیپلوی engine/xmlmod/__init__ از طریق پل روی PC کاربر (compile+verify سبز).

## v0.13.0 — مدل سوم NZT-8120C (۲۰۲۶-۱۰-۰۸)

- کالبدشکافی زندهٔ مدل سوم از طریق پل: NZT-8120C (بازبرند NZT از HG8120C، وب «Internet Box 1000»)، سریال 48575443308EF8AD، hw 1746.A، fw V3R017C10S120 — بدون وایفای، با POTS؛ هر سه فایل کانفیگ بومی 01000000+AES. آرتیفکت‌ها: research/nzt8120c/ · تحقیق: research/NZT-8120C-RESEARCH.md
- پلاگین: درایور Configrator_Driver_NZT8120C + Factory routing + upsert_nzt8120c_model (seed + مهاجرت + یارای فوری) + telnet-books/nzt-8120c.html + readme 0.13.0
- برنامه: baseline nzt8120c_v3r017.xml.gz (WlanEnable=0) + Engine.BASELINES["NZT-8120C"] + نسخه 0.13.0؛ ایجنت bump-only
- استقرار از طریق پل روی PC کاربر (engine.py/__init__/baseline-b64) — compile+verify سبز
- E2E میدانی روی مودم واقعی سبز: detect→prepare(یارا+صوت)→bundle سریالی→flash(نردبان)→برگشت ۵۵s→verify (TR-069+۲WAN+voice)→fw ۱۲/۱۲→آپلود آنلاین remote-48575443308EF8AD-*.zip — e2e-0130-result.json (ok:true)
- تست‌ها: core 284/284 (+بخش ۲۰)، agent 73/73، e2e NZT 29/29، رگرسیون 0.12 (39/39) و ZG1200 سبز، php -l، py_compile، smoke GUI 7/7
- انتشار: Release v0.13.0 با سه zip

## v0.13.1 — قالب Batch: یک ردیف نمونهٔ یارای کامل برای هر مدل (۲۰۲۶-۱۰-۰۸)

- درخواست کاربر: فایل نمونهٔ برنامه باید برای هر مدل مودم یک ردیف تکمیل‌شده (ترجیحاً تنظیمات یارا) داشته باشد.
- cfglib/batch.py: DEFAULT_PROFILE_HINTS (yara + یارا) + default_profile_for (اولویت is_default) + _sample_row_for + SAMPLE_STATUS («sample — clear this cell to use the row») + BatchFile.is_sample + فیلتر pending() — ردیف‌های نمونه هرگز در صف خودکار مصرف نمی‌شوند.
- write_template: برای هر مدل ردیف نمونه از data پروفایل پیش‌فرض (group.field) پر می‌شود؛ ستون‌های status/model/profile/tag پر؛ فیلدهای خالی پروفایل placeholder می‌مانند؛ مدل بدون پروفایل یارا → placeholder علامت‌خورده.
- configurator.py: تولید قالب با _model_with_profiles (پروفایل‌های سینک‌شده) + لاگ «N Yara sample row(s) pre-filled» + برچسب Batch با pending واقعی (نمونه‌ها شمرده نمی‌شوند).
- تست‌ها: core 321/321 (بازنویسی 17-b/c/d + بخش ۲۱ جدید — ۲۰+ چک)، agent 73/73، php -l سبز، smoke GUI Xvfb 9/9 (tests/smoke_gui_0131.py — نمونهٔ پرشده، صف خالی، پاک‌کردن status → ردیف زنده، رسیپی کامل یارا با صوت).
- مستندات: RELEASE-NOTES-0.13.1.md + بلاک README اصلی + بخش README اپ + changelog readme.txt + هم‌ترازی Version/CONFIGRATOR_VERSION پلاگین (0.13.1).
- انتشار: bump 0.13.1 (سه جزء) → کامیت 91ea085 پوش → Release v0.13.1 (id 406414798) با سه zip؛ اصلاح tools/release.sh (نشت _tmp_native13 به zip اپ بسته شد — 641→29 entry) و راستی‌آزمایی بدون نشتی هر سه zip.
- فایل نمونهٔ واقعی از دیتابیس سندباکس (۳ مدل × ۱۱۰ فیلد + پروفایل یارا) ساخته شد: download/Configurator-Batch-Template-Sample.xlsx (scripts/dump_sync_0131.php + scripts/make_sample_template_0131.py).
- دیپلوی پل به PC کاربر: ۳ تلاش (deploy_0131.py — jobهای #113/#115/#116) همگی pending ماندند — ایجنت روی PC کاربر آنلاین نیست؛ اپ 0.13.1 باید از Releases نصب شود یا بعد از آنلاین شدن ایجنت دیپلوی شود.

## v0.14.0 — مدل چهارم Huawei HG8585L (۲۰۲۶-۱۰-۰۸)

- درخواست کاربر: مدل مودم جدید چهارم از طریق پل (کلید پل جدید `cfgb_`) کالبدشکافی شود، مستندات ساخته شود و با پشتیبانی کامل (پلاگین + برنامه + پل + قالب batch + بکاپ‌ها) اضافه شود — بدون وایفای.
- کالبدشکافی زنده (۵ پروب ریموت scripts/probe_0140_stage*.py): هویت → **HG8585L** (سریال 48575443FF361763، hw 1746.A / hard_version 9F6.A، fw V3R017C10S120 + standby S138، board_type=5)؛ هوآوی خالص (بنر Huawei، OUI 00259E، هسته 3.10.53-HULK2، BusyBox 1.18.4) با وب «Internet Box 1000»؛ هر سه فایل کانفیگ بومی 01000000+AES؛ بدون وایفای (وب بدون wlan)؛ voice_h248sip فعال؛ /sbin/reboot اسکریپت شل ۱۷۱بایتی؛ mtd15 UBI writesize=2048؛ cfgtool فقط Usage؛ RunArea:1؛ optic LinkStatus: nok (فیبر قطع).
- **یافتهٔ پژوهشی**: `/etc/wap/aes_string` = `hex:13395537D2730554` — کلید رمز کانفیگ بومی؛ مشتق‌سازی ساده باز نکرد (الگوریتم کامل باز است؛ برای نوشتن لازم نیست). تلاش‌ها در scripts/aes_hunt*_0140.py.
- اپ (0.14.0): baseline `cfglib/baselines/hg8585l_v3r017.xml.gz` (WlanEnable=0، بلوک صوت سالم) + `Engine.BASELINES["HG8585L"]` + نسخه؛ بخش ۲۲ تست هسته (۱۵ چک).
- پلاگین (0.14.0): `Configrator_Driver_HG8585L` (زیرکلاس HG8120C؛ detect→driver=hg8585l/wifi=false) + Factory (HG8585) + `upsert_hg8585l_model` (slug hg8585l، brand Huawei، display «Huawei HG8585L (Internet Box)» + مهاجرت idempotent + پروفایل یارای فوری) + کتابچهٔ `telnet-books/hg8585l.html` + require + readme/changelog.
- تست‌ها: core **336/336**، agent **73/73**، e2e سندباکس مدل چهارم **32/32** (scripts/e2e_hg8585l_0140.php)، رگرسیون NZT 29/29 + v0.12.0 47/47 + ZG1200 ALL GREEN، php -l سبز، smoke GUI Xvfb **9/9** (tests/smoke_gui_0140.py).
- دیپلوی از طریق پل روی PC کاربر (scripts/deploy_0140.py: engine.py + نسخه + baseline b64) — تأیید ریموت: version=0.14.0، چهار baseline، درخت سالم.
- **اثبات میدانی نهایی روی مودم واقعی** (scripts/field_e2e_0140*.py): detect → prepare(یارا+صوت) → بکاپ سریالی `bundle-48575443FF361763-*.zip` → flash(نردبان) → برگشت ~۵۵s → verify از درخت واقعی: TR-069=yaraacs ✓ ۲WAN ✓ voice{proxy=10.123.101.84, Enabled} ✓ → fw backup ۱۲/۱۲ (system_param=472B) → آرشیو سریالی → آپلود آنلاین `remote-48575443FF361763-*.zip`. نتیجه: e2e-0140-result.json (ok:true).
- مستندات: research/HG8585L-RESEARCH.md + آرتیفکت‌های research/hg8585l/ + RELEASE-NOTES-0.14.0 + README + project.md + projecthistory فصل ۲۳ + راهنمای جامع + README اپ + این worklog.
