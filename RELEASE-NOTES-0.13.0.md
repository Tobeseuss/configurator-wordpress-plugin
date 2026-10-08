# Release v0.13.0 — مدل سوم: NZT-8120C (بازبرند NZT از HG8120C / «Internet Box 1000»)

تاریخ: ۲۰۲۶-۱۰-۰۸ · سه جزء (پلاگین 0.13.0 + برنامهٔ دسکتاپ 0.13.0 + ایجنت 0.13.0)

## ۱) کالبدشکافی زندهٔ مدل سوم از طریق پل میدانی

کاربر یک مودم جدید به سیستم وصل کرد؛ کل شناخت از طریق پل (tpptc.ir → PC کاربر →
telnet/TFTP مودم) و بدون دخالت فیزیکی انجام شد (آرتیفکت‌های خام: `research/nzt8120c/`):

* **هویت:** ModelName = `NZT-8120C` — Description = «EchoLife NZT-8120C GPON/EPON
  Terminal (CLASS B+/PX20+…)» — OUI `00259E` (هوآوی) — سریال نمونهٔ آزمایشی
  `48575443308EF8AD` (پیشوند HWTC) — سخت‌افزار `1746.A` — فریمور فعال
  `V3R017C10S120` (Standby `V3R017C10S150`) — boardItem `023MKUAGH1140356` —
  board_type `5` — هستهٔ `EchoLife_WAP 3.10.53-HULK2` (Dopra)، Hisilicon A9.
* **هویت پنهان:** این مدل **بازبرند NZT از سخت‌افزار معروف هوآوی HG8120C** است —
  بنر تلنت «Welcome Visiting Huawei Home Gateway» و `boardtype.cfg` خود دستگاه همین
  برد را product="HG8120C" ثبت کرده. وب: `ProductName = 'NZT-8120C'` و برند خانوادگی
  **«Internet Box 1000»** (مشترک با ZG1200-E1).
* **بدون وایفای، با صوت:** رادیو/WLANConfiguration ندارد (فیلدهای وایفای در پلاگین
  و اکسل خودکار حذف می‌شوند) اما فرآیند `voice_h248sip` فعال است (پورت POTS) و
  بلوک Voice/SIP خانواده معتبر است.
* **کانفیگ:** هر سه فایل `hw_ctree.xml` (۲۰,۴۰۸B)، `hw_ctree_bak.xml` و حتی
  `hw_default_ctree.xml` در **فرمت بومی `01 00 00 00` + AES** هستند (مثل ZG1200-E1؛
  برخلاف HG8120C کلاسیک که bak خوانا می‌ماند) — مسیر نوشتن gzip سادهٔ همان خانواده.
* **CLI:** فهرست دستورات با `?` (نه help!)؛ `display deviceInfo/version/sn/inner
  version/boardItem/access mode/optic` همه تأیید شدند؛ `display lanmac/wanmac all`
  در این بیلد پشتیبانی نمی‌شوند.
* **جریان detect() برنامه** عیناً روی مودم واقعی بازتولید شد: model/serial/hw/sw
  درست parse شدند.

مستندات کامل: [`research/NZT-8120C-RESEARCH.md`](research/NZT-8120C-RESEARCH.md)

## ۲) پلاگین (configrator 0.13.0)

* درایور جدید `Configrator_Driver_NZT8120C` (زیرکلاس HG8120C) — `detect` هویت
  درایور `nzt8120c` و `wifi=false` برمی‌گرداند.
* مسیریابی Factory: مدل‌های شامل `NZT-8120`/`NZT8120` به درایور جدید می‌روند.
* `upsert_nzt8120c_model`: seed در نصب تازه + **مهاجرت نصب‌های موجود** (idempotent،
  همراه ساخت فوری پروفایل یارا) — مدل با اسکیمای کامل (TR-069/WAN/voice/lan/time/
  system) و wifi=0 ثبت می‌شود.
* کتابچهٔ تلنت دست‌نویس `telnet-books/nzt-8120c.html` (۱۲ بخش، بر پایهٔ خروجی‌های
  واقعی همین مودم).
* readme.txt: Stable tag 0.13.0 + changelog + معرفی خانوادهٔ سه‌مدلی.

## ۳) برنامهٔ دسکتاپ (configurator-app 0.13.0)

* baseline جدید `cfglib/baselines/nzt8120c_v3r017.xml.gz` (درخت خانواده با
  `X_HW_WlanEnable="0"` — بدون WLAN، با بلوک صوت) + ثبت در `Engine.BASELINES`
  (کلید `NZT-8120C`)؛ `BASELINE_FAMILY_DEFAULT` حفظ شد.
* بقیهٔ پایپ‌لاین (detect/prepare/flash/verify/batch/اکسل/صوت/bکاپ) عمومی است و
  از اسکیما/درخت می‌آید — هیچ تغییر دیگری لازم نداشت.
* نسخهٔ ایجنت هم به 0.13.0 bump شد (بدون تغییر رفتار).

## ۴) اثبات نهایی میدانی روی خود NZT-8120C (E2E از طریق پل)

چرخهٔ کامل روی مودم واقعی (serial `48575443308EF8AD`) سبز شد — `e2e-0130-result.json`:

1. **detect:** NZT-8120C / 1746.A / V3R017C10S120 / 48575443308EF8AD
2. **prepare** از baseline جدید (`base_source: bundled-baseline`) با رسیپی یارا+صوت
3. **بکاپ سریالی** محلی: `bundle-48575443308EF8AD-20261008-032720.zip`
4. **flash** با نردبان ریبوت (پایش واقعی خاموش‌شدن) → **بازگشت در ۵۵ ثانیه**
5. **verify از درخت واقعی دستگاه:** TR-069 = `http://yaraacs.tci.ir:7547` ✓ —
   ۲ WAN ✓ — **voice: proxy=10.123.101.84، Enabled** ✓
6. **بکاپ فریمور ۱۲/۱۲ پارتیشن** (شامل system_param با خروجی ۴۷۲ بایتی — فیکس
   0.12.0 درست کار می‌کند) → آرشیو
   `firmware-NZT-8120C-V3R017C10S120-48575443308EF8AD.zip`
7. **آپلود آنلاین** بکاپ روی tpptc.ir: `remote-48575443308EF8AD-20261008-033303.zip`

نکتهٔ محیطی: در زمان آزمایش سیگنال نوری وصل نبود (`display optic → LinkStatus: nok`)
؛ WANها تا اتصال فیبر UP نمی‌شوند — غیرمرتبط با کانفیگ.

## ۵) استقرار و تست‌ها

* استقرار از طریق پل روی PC کاربر: `engine.py` + `cfglib/__init__.py` + baseline
  (b64) — compile + verify سبز (version=0.13.0، سه baseline، درخت NZT سالم).
* تست‌ها: core **284/284** (بخش ۲۰ — ۱۴ چک جدید NZT)، agent **73/73**،
  e2e سندباکس NZT **29/29**، e2e رگرسیون 0.12.0 **39/39**، e2e ZG1200 «ALL GREEN»،
  php -l سبز، py_compile همه، smoke GUI Xvfb **7/7** (`tests/smoke_gui_0130.py`).
