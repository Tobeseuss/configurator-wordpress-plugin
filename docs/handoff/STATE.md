# STATE.md — وضعیت لحظه‌ای پروژه (نقطهٔ انتقال: 2026-11-25، پایان Task 41 / v0.22.0)

> این فایل «عکس فوری» است و با هر تغییر مهم باید به‌روز شود (اصل صفر). تاریخچهٔ کامل: `worklog.md` (تسک ۱–۴۲) و `../../projecthistory.md`. تصمیم‌ها و دلیل‌ها: `DECISIONS.md`.

## ۱) ماتریس نسخه‌ها و استقرار (لحظهٔ انتقال)

| جزء | نسخه | کجا | چطور تأیید شده |
|---|---|---|---|
| پلاگین (کد ریپو) | **0.22.0** | `configrator/` | core 738/738، php -l، Release v0.22.0 (سه asset، وریفای API) |
| پلاگین (سایت تولید **tpptc.ir**) | **0.21.0** ⚠️ | وردپرس کاربر | handshake/sync زنده در Task 41 — **کاربر هنوز zip 0.22.0 را نصب نکرده** |
| اپ دسکتاپ (کد ریپو) | **0.22.0** | `configurator-app/` | core 738/738 + ZIP SANITY |
| اپ روی PC اصلی کاربر | **0.22.0** | `C:\Users\Admin\Desktop\configurator-app` | دیپلوی اتمی Task 41 (۷ فایل، manifest 22/22، کامپایل+MD5 ریموت) |
| ایجنت پل | 0.22.0 | همان PC (و لپ‌تاپ دوم M-GUHCDGPS9B) | test_agent 75/75؛ heartbeat زنده در Task 41 |

⚠️ یعنی: تا نصب zip 0.22.0 روی tpptc.ir، مسیر API دانلود باندل (`/bundle/<id>`) و گروه device (Custom Info TPPTC) روی سایت فعال نیستند — اپ 0.22.0 برای باندل به fallback آدرس مستقیم می‌رود (که روی همین هاست 403 است) و TPPTC از پروفایل نمی‌آید. **اولین گام بعد از انتقال: یادآوری/پیگیری نصب پلاگین 0.22.0 و سپس آزمون اعمال مدل آزمایشی + TPPTC از مسیر GUI.**

## ۲) وضعیت سخت‌افزار و میدان

- مودم متصل به PC کاربر: **RMD-11H** (سریال 485754437E3A9A6C، V3R017C10S120، hw 1746.A؛ بازبرند HG8585L؛ بدون WiFi، تک POTS؛ shell کامل tftp/cp؛ **busybox بدون md5sum**).
- وضعیت فعلی مودم (پایان Task 41): `customInfo="TPPTC"` + `customInfoDetail="tpptc"`؛ هر چهار `ProxyServer=""` (خنثی)؛ `LineInstance 1 Enable="Disabled"` — یعنی هر دو قانون v0.21/v0.22 زنده اعمال شده‌اند.
- مدل آزمایشی روی سایت: **«RMD-11H #آزمایشی»** (engine=huawei_config_bundle، فایل `uploads/configrator/bundles/rmd-11h.xml`، آپلود توسط کاربر در 0.21.0).
- پل زنده است؛ کلید پل در `.secrets/bridge_code.txt` سندباکس (هرگز کامیت نشود).

## ۳) وضعیت به تفکیک لایه

### فرانت‌اند (GUI اپ — `configurator.py` + `cfglib/i18n.py`)
- همهٔ جریان‌ها فعال: اتصال/تشخیص، اعمال پروفایل (دو مسیر)، بچ اکسل، پروفایل‌ها، بکاپ‌ها/فریمور، پنجرهٔ هویت (خواندن/نوشتن SN+MAC+استخر + دکمه‌های Random + Custom Info)، پل ادغام‌شده (منوی Dev bridge + machine ID)، لاگ نشست ماندگار + EVIDENCE شکست، خودآزمایی `app_manifest.json`.
- v0.22.0: `_apply_bundle_model` اول از مسیر API کلیددار می‌گیرد؛ بعد از ریبوت Custom Info پروفایل (best-effort) وریفای می‌شود.

### بک‌اند (پلاگین — `configrator/`)
- REST: `configrator-api/v1` با `X-Configrator-Key`: handshake/sync/license/backup/user-profile(+list/delete)/**bundle/<model_id> (0.22.0 جدید)**؛ پل: `/agent/*` (poll/results/heartbeat/jobs + GET /agent/bridge)؛ رجیستری ماشین‌ها + هدف‌گیری target.
- ۶ مدل seed شده + پروفایل یارا هر کدام؛ اسکیما گروه‌ها: tr069 / wan_* / voice(۲۸+۹ فیلد TEL2) / lan / time / system / **device (0.22.0: custom_info=TPPTC)**.
- مهاجرت‌های نسخه‌ای زنجیره‌ای در `seed_default_models` اجرا می‌شوند (آخرین: `migrate_v022_device`).
- مدل آزمایشی: آپلود فایل کانفیگ از پنل (`Configrator_Bundles`) + سرو فقط از مسیر کلیددار.

### دیتابیس
- MySQL سایت (جداول `configrator_*`: models/profiles/user_profiles/api_keys/agent_jobs/logs/backups…) — بدون تغییر اخیر جدول به‌جز ستون `bundle_file` (0.21.0).
- وردپرس سندباکس: SQLite (فقط توسعه/تست).
- اپ: `~/.configurator/` روی PC کاربر (db.json سینک، credentials.json، settings.json، backups/، logs/، install-log.json) — سینک خودکار در استارتاپ.

### API / قراردادها
- قرارداد کامل: `configurator-app/project.md`. نکات پایدار: recipe کانونیک (acs_*, wans[], wifi_*, voice/lan/time/system/device به‌صورت زیر-دیکشنری)، معنای «گروه پاک‌شده = دست‌نخورده»، sync_hash، لایسنس ۳۰/۷ روز.

### دیپلوی / انتشار
- الگوی هر نسخه (در سندباکس، `/home/z/my-project/scripts/`): `build_zips_XXXX.py` → `deploy_XXXX.py` (اتمی + manifest + وریفای) → `release_XXXX.py` (Release با سه zip).
- نصب پلاگین روی tpptc.ir همیشه **دستی توسط کاربر**.

## ۴) کارهای تمام‌شدهٔ اخیر (خلاصه — جزئیات در worklog)

- **v0.22.0 (Task 41):** رفع 403 دانلود باندل (مسیر REST کلیددار + fallback + حفظ bundle_file در save_model)؛ Custom Info پیش‌فرض TPPTC از پروفایل‌ها (گروه device + مهاجرت + درخت اعمالی + وریفای). اثبات زنده روی RMD-11H.
- **v0.21.0 (Task 40):** ریشهٔ «Custom Info همیشه COMMON» (مدل sync نبود → سنجش قابلیت از مدل اشتباه) + فارسی Custom Info + همراهی با Apply هویت؛ خنثی‌سازی صوت یارا در baselineها؛ مدل‌های آزمایشی #آزمایشی با فایل کانفیگ.
- **v0.20.x (37–39):** Custom Info به‌عنوان قابلیت مستقل؛ فیکس گیت‌های Apply هویت؛ فیکس IP دستی مرده (settings.json)؛ تست عملی کامل تغییر SN/MAC از GUI واقعی.
- **v0.19.0 (36):** دکمه‌های Random valid serial/MAC + مدل ششم RMD-11H.
- **v0.17–0.18 (34–35):** ادغام پل در اپ + machine ID/هدف‌گیری؛ مسیر نوشتن هویت (SN/MAC/استخر) با اثبات ۵ مرحله‌ای روی RMD-11H.

## ۵) نیمه‌تمام / باز (با مرجع دقیق)

- **تنها مورد باز قطعی: نصب پلاگین 0.22.0 روی tpptc.ir** (دست کاربر) و پس از آن: آزمون GUI «اعمال مدل #آزمایشی» (مسیر API جدید) و «اعمال پروفایل یارا» (باید TPPTC + پراکسی خالی بیندازد).
- نقشهٔ راه باز (از `project.md` §۷، هنوز درخواست نشده): درایور برندهای دیگر (ZTE، TP-Link، …)، خواندن کانفیگ از مسیر وب به‌جای TFTP، تغییر رمز telecomadmin از تلنت، SSE به‌جای پیشرفت تقریبی، ویزارد تکنسین تازه‌کار، نمایش remote-backups در پنل، صفحهٔ وضعیت کلیدها در پنل.
- HG8245H (مسیر وب): تغییر SN/MAC و Custom Info از نرم‌افزار پشتیبانی نمی‌شود (فقط ACS/وب‌محور) — نیازمند پژوهش مسیر وب اگر کاربر بخواهد.
- تست واقعی وایفای روی مدل‌های WiFiدار بعدی (HG8247 و…).

## ۶) محیط سندباکس (بیرون از این ریپو — `/home/z/my-project/`)

- `.secrets/` (PAT گیت‌هاب، کد پل)، `.env`، `tools/php/` (PHP استاتیک)، `wordpress/` (وردپرس SQLite)، `scripts/` (اسکریپت‌های build/deploy/release/تست هر نسخه + لاگ‌های میدانی)، `worklog.md` (کپی مرجع؛ نسخهٔ ریپو همین حالا sync شده). مخزن بیرونی ریموت ندارد (زیرساخت سندباکس)؛ **ریپوی واقعی همین پوشهٔ `configurator-wordpress-plugin` است.**
- ریموت گیت این ریپو در `.git/config` توکن دارد (محلی) — هرگز در فایل‌ها تکثیر نشود.

## ۷) گام بعدی پیشنهادی برای مدل بعدی

1. این فایل + `AGENTS.md` + `DECISIONS.md` + `CHAT_DIGEST.md` + `worklog.md` (تسک ۳۵–۴۲) و `skills/modem-onboarding/SKILL.md` را بخوان.
2. در اولین پاسخ: وضعیت را بازگو کن، تناقض‌های احتمالی مستندات با کد را چک کن (مثلاً با اجرای دو تست و یک handshake/sync زنده) و پیشنهاد گام اول را بده.
3. منتظر خواستهٔ کاربر بمان — طبق خط قرمز ۱ و ۲، هیچ نوشتن روی مودم/سایت بدون درخواست صریح.
