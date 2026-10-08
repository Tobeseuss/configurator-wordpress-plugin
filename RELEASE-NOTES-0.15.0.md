# RELEASE NOTES — v0.15.0

**Huawei HG8245H — پنجمین مدل پشتیبانی‌شده و اولین مدل WiFiدار خانواده**

## مدل جدید: Huawei HG8245H (Internet Box)

- شناسنامهٔ واحد واقعی (کالبدشکافی کامل از طریق پل میدانی، ۲۰۲۶-۱۰-۰۹):
  - ModelName `HG8245` / ProductClass `HG8245H` — EchoLife HG8245H GPON Terminal (CLASS B+)
  - OUI `00259E`، سریال نمونه `485754435E05255F`، hw `130DC472`
  - فریمور `V3R016C10S138` (mini هم‌نسخه)، uboot 1.1.4-2، هستهٔ EchoLife_WAP 3.10.53-HULK2، BusyBox 1.18.4
  - وب برند «Internet Box 1000»، CfgMode COMMON
- **وایفای: دارد — رادیو `ath0` (Atheros) فقط باند 2.4GHz** (IEEE 802.11ng)، تا ۴ نمونهٔ WLAN در CLI؛ پنل وب این build یک SSID نشان می‌دهد. واحد آزمایش: SSID `WirelessNet`، کانال ۶، auto-channel.
- پورت صوت (POTS) دارد — پروسهٔ `vspa_sip` فعال.

## سه یافتهٔ پژوهشی بزرگ

1. **su چالش-پاسخ (V3R016):** `su` به‌جای رمز ثابت، `Challenge:XXXXXXXX` می‌دهد؛ رمز ۸کاراکتری از چالش محاسبه می‌شود (الگوریتم adiaz_32؛ زنده تأیید شد: `15JB51EI → *n(I;9>e`). اپ/ایجنت v0.15.0 به‌صورت خودکار پاسخ را می‌سازند — `enter_su()` در `cfglib/telnet.py` و `agentlib/telnet.py`؛ مسیر su_pass ثابت فریمورهای قدیمی دست‌نخورده ماند.
2. **شل whitelist:** فرمان `shell` به یک مفسر محدود می‌رسد — فقط `ls/ll/ifconfig/ps/netstat/top/free/ping/dmesg/iwconfig/reboot/…`؛ `cat/cp/rm/tftp/echo/sh` وجود ندارند و تزریق فرمان هم بسته است. مسیر نوشتن کانفیگ خانواده (push gzip + cp) روی این مدل غیرممکن است.
3. **بکاپ کانفیگ = فرمان OEM `backup cfg` (فقط پورت ۶۹!):** در سطح SU_WAP>؛ پورت سفارشی → `RetCode=0xf7204042`؛ بدون `by tftp` → `[SWM]WRONG CHANNEL NAME!`. خروجی = کانفیگ بومی `01 00 00 00`+AES (۲۹۶۹۶B — نمونه در `research/hg8245h/`).

## مسیر نوشتن جدید: API وب خود مودم (`set.cgi`)

- **یافتهٔ ایمنی:** در تست زندهٔ roundtrip، آپلود همان فایلی که وب دانلود می‌کند (`cfgfileupload.cgi`) باعث شد پس از ریبوت **کل لایهٔ داینامیک وب 404 شود** (۴ ریبوت گرم و `system rollback` هم برنگرداند؛ بازیابی نهایی: ریست فیزیکی/قطع برق/بازپروویژن ACS). فایل `hw_ctree.xml` بخش‌های DB-only را ندارد.
- **تصمیم:** نوشتن روی این مدل فقط با `set.cgi` شیء-به-شیء (همان API خود وب): `POST set.cgi?x=<object>&RequestFile=<page>` + `x.X_HW_Token` — ماژول جدید **`cfglib/webcfg.py`** (`HuaweiWebClient`: لاگین tid→sid خودکار، استخراج توکن، set_object، reboot). مسیرهای شیء: ManagementServer / VoiceProfile.1.SIP / LANDevice.1.WLANConfiguration.1(+PreSharedKey.1) / WANConnectionDevice.<n>.WANxxxConnection.1.
- وب V3R016: لاگین با کوکی `tid = md5(cnt)+md5(user+cnt)+md5(md5(pass)+cnt)` → `login.cgi` → sid. کاربر پیش‌فرض unitهای یارا: `telecomadmin/admintelecom` (تأیید زنده).

## پلاگین (0.15.0)

- درایور اختصاصی `Configrator_Driver_HG8245H` (زیرکلاس HG8120C؛ detect → driver=hg8245h، **wifi=true**) + Factory routing (`HG8245`/`HG8245H`) + require.
- `upsert_hg8245h_model`: seed + **مهاجرت خودکار نصب‌های موجود** (idempotent) + پروفایل یارای فوری.
- پروفایل یارا برای مدل‌های WiFiدار حالا **گروه وایفای فعال** دارد (`wifi.apply=1` + prefix/طول رمز) — مدل‌های بدون وایفای unchanged.
- کتابچهٔ تلنت `telnet-books/hg8245h.html` (شامل هشدار آپلود و جدول فرمان‌های وایفای/بکاپ).
- readme.txt: Stable tag 0.15.0 + changelog.

## برنامهٔ دسکتاپ (0.15.0)

- baseline اختصاصی **`cfglib/baselines/hg8245h_v3r016.xml.gz`** — درخت خانواده + **بلوک WLAN واقعی** (مقادیر زندهٔ دستگاه) + `X_HW_WlanEnable=1` — اولین baseline WiFiدار؛ `apply_wifi` تک‌بانده روی آن تست شد.
- `Engine.BASELINES["HG8245H"]` — نقشهٔ پنج‌مدلی + family default دست‌نخورده.
- مسیر apply جدید برای مدل‌های شل-whitelist: `_prepare_web_set` (بکاپ بومی TFTP/69 + baseline + وب-پلن) → `_apply_web_plan` (set.cgi ها هنگام flash) → نردبان ریبوت v0.12 (شل `reboot` این مدل در whitelist تأیید شد).
- verify جدید `_verify_web_set`: CLI (get wlan basic/psk، vspa) + وب (صفحهٔ TR-069) — بدون مقایسهٔ درخت (فایل کانفیگ native است).
- `Engine._cli_backup_tftp69`: بند کردن سرور TFTP روی پورت ۶۹ + `backup cfg` در سطح SU_WAP>.

## تست‌ها

- core: **365/365** (بخش ۲۳ — ۲۷ چک HG8245H: baseline/WLAN/web-plan/su-challenge/کوکی وب)
- agent: **73/73**
- e2e سندباکس HG8245H: **36/36** (seed/مهاجرت، wifi=1، اسکیما، یارا+صوت+wifi، routing، کتابچه، idempotency) + رگرسیون: v0120 55/55، NZT 29/29، HG8585L 32/32
- smoke GUI Xvfb: **9/9** (`tests/smoke_gui_0150.py`)
- php -l / py_compile: سبز

## استقرار میدانی

- موتور/baseline/webcfg/telnet جدید از طریق پل روی PC کاربر دیپلوی و راستی‌آزمایی شد (version=0.15.0، پنج baseline، HG8245H-LOAD: OK، WEBSET-DETECT: True).
- فایل telnet.py ایجنت هم به‌روز شد (فعال‌سازی پس از ری‌استارت بعدی ایجنت).

## یادداشت عملیاتی برای واحد آزمایش

- واحد آزمایش (`485754435E05255F`) در جریان کالبدشکافی، لایهٔ وبش با تست آپلود از کار افتاد (بخش ۸ سند پژوهش)؛ سرویس و وایفای و تلنت سالم است. بازیابی: قطع/وصل برق، دکمهٔ ریست فیزیکی (۱۰ ثانیه)، یا وصل فیبر تا ACS بازپروویژن کند. پس از بازیابی، apply پروفایل یارا با اپ 0.15.0 کاملاً سبز خواهد بود و مسیر set.cgi هم روی همان واحد قابل اثبات نهایی است.
