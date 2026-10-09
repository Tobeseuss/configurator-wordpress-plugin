# پژوهش میدانی: Huawei HG8245H (پنجمین مدل پشتیبانی‌شده) — v0.15.0

**تاریخ کالبدشکافی:** ۲۰۲۶-۱۰-۰۹ (کاملاً از طریق پل میدانی tpptc.ir — بدون دخالت فیزیکی کاربر)
**واحد آزمایش:** سریال `485754435E05255F` (پیشوند HWTC)
**منشأ دانش:** پروب‌های `scripts/probe_0150_stage1..24*.py` + تست‌های زندهٔ `py.exec`

---

## ۱) شناسنامهٔ دستگاه (خروجی واقعی CLI)

| فیلد | مقدار |
|---|---|
| Manufacturer | Huawei Technologies Co., Ltd |
| ManufacturerOUI | 00259E |
| ModelName | HG8245 |
| ProductClass | **HG8245H** |
| Description | EchoLife HG8245H GPON Terminal (CLASS B+/PRODUCT ID:21500818353GD3005785) |
| hardware version | 130DC472 |
| main software version | **V3R016C10S138** (mini هم‌نسخه) |
| uboot | 1.1.4-2 |
| هسته | EchoLife_WAP 3.10.53-HULK2، BusyBox 1.18.4 |
| **وایفای** | **دارد — رادیو ath0 (Atheros)، فقط باند 2.4GHz** (IEEE 802.11ng / X_HW_Standard 11bgn)، تا ۴ نمونه WLAN در CLI، پنل وب SsidNum=1 |
| صوت | پورت POTS دارد (پروسهٔ vspa_sip فعال) |
| وب | برند اپراتور «Internet Box 1000»، CfgMode=COMMON |

این مدل **اولین مدل WiFiدار** خانوادهٔ پشتیبانی‌شده است (چهار مدل قبلی — HG8120C، ZG1200-E1، NZT-8120C، HG8585L — همگی بدون وایفای بودند).

## ۲) نردبان دسترسی و **su چالش-پاسخ** (مهم‌ترین تفاوت تلنت)

```
Login: root / Password: admin        → WAP>
su                                   → Challenge:15JB51EI
Please input password:*n(I;9>e       → success! → SU_WAP>
shell                                → BusyBox v1.18.4 → WAP(Dopra Linux) #
```

- برخلاف V3R017+ (su بی‌رمز)، این فریمور **چالش-پاسخ** می‌خواهد. الگوریتم (community، منبع `z3rg/Huawei-HG8245-su-command-challenge-password-generator` — adiaz_32):
  1. `pre[i] = (ord(c) << 1) if ord(c) <= 0x47 else (ord(c) >> 1)` برای ۸ کاراکتر چالش
  2. `h = md5(pre)`
  3. برای هر بایت: `t2 = ((b>>1) * 0xB60B60B7) >> 37`، `t1 = (t2<<3) - (t2<<1)`، `t3 = (t1<<4) - t1`، `t0 = (b - t3 + 0x21) & 0xFF`، `0x3F → 0x3E`
  4. خروجی = رمز ۸کاراکتری چاپی
- تأیید زنده: `15JB51EI → *n(I;9>e` ✓ (چالش در هر نشست جدید تغییر می‌کند)
- پیاده‌سازی: `cfglib/telnet.py` (اپ) و `agentlib/telnet.py` (ایجنت) — `enter_su()` به‌صورت خودکار چالش را می‌خواند و پاسخ می‌سازد؛ مسیر su_pass ثابت برای فریمورهای قدیمی حفظ شده است.
- رمزهای ثابت شناخته‌شده (empty/admin/root/HWtc@2016/hwctree/…) روی این فریمور **کار نمی‌کنند**.

## ۳) شل whitelist (تفاوت ساختاری با V3R017+)

فرمان `shell` به `WAP(Dopra Linux) #` می‌رسد اما مفسر آن‌جا **ash کامل نیست** — یک whitelist دیباگ است:

- کار می‌کند: `ls، ll، ifconfig، ps، netstat، top، free، ping، traceroute، dmesg، iwconfig， brctl showmacs، reboot، setconsole، show text، wap.ssp.ps، restorehwmode.sh، …` (+ دامنهٔ کامل فرمان‌های داخلی مثل `omcicmd`، `get route`)
- **کار نمی‌کند:** `cat، cp، rm， tftp， echo， sh، /bin/sh， uname， id` → `ERROR::Command is not existed`
- تزریق فرمان (`;`) هم بسته است (`ERROR::Input para is not right`)
- **نتیجه:** مسیر نوشتن کانفیگ خانواده (push gzip + cp در /mnt/jffs2) روی این مدل **غیرممکن** است؛ مسیر نوشتن باید از وب برود (بخش ۷ و ۸).

## ۴) وایفای (۲.۴GHz) — خواندن/نوشتن

- رادیو زنده: `iwconfig ath0 → IEEE 802.11ng، Mode:Master، SSID "WirelessNet"، 2.437GHz (کانال ۶)، Tx-Power 18dBm`؛ daemon: `hostapd -B /var/secath0.conf`
- خواندن کامل در سطح WAP>/SU_WAP> (بدون پارامتر → `ErrCode=0xf760300b`):

```
get wlan basic laninst 1 wlaninst 1        ← SSID/Enable/Standard/Channel/BeaconType/WPA*/BSSID/…
get wlan psk laninst 1 wlaninst 1 pskinst 1 ← PSK (در CLI ماسک می‌شود: *******)
get wlan advance laninst 1 wlaninst 1      ← DTIM/Beacon/RTS/Frag
```

- مقادیر زندهٔ واحد آزمایش (از CLI + صفحهٔ wlan.asp): SSID `WirelessNet`، کانال ۶، auto-channel، `BeaconType=Basic` (شبکهٔ باز!)، WPA/11i modes TKIP/AES/PSK، `PreSharedKey=eeeeeeee` (از وب)، RegulatoryDomain=CN، تا ۴ نمونه wlaninst (پنل: ۱ SSID)
- **درخت پارامتر** (برای set.cgi و baseline): `InternetGatewayDevice.LANDevice.1.WLANConfiguration.1` + `.PreSharedKey.1` + `.WEPKey.1..4` + `X_HW_AdvanceConf` + `WPS` — ساختار کامل در baseline `cfglib/baselines/hg8245h_v3r016.xml.gz` (ساخته‌شده از درخت خانوادهٔ nzt8120c + بلوک WLAN با مقادیر زندهٔ همین دستگاه + `X_HW_WlanEnable=1`).

## ۵) بکاپ کانفیگ: `backup cfg` (فقط پورت ۶۹!)

در سطح SU_WAP> (Usage واقعی: `backup cfg [by {tftp/ftp}] [svrip {ip}] [remotefile {file}] [user] [pwd] [port]`):

```
backup cfg by tftp svrip 192.168.100.56 remotefile cfg.bin     ← success!
```

- **پورت سفارشی (مثلاً 1069) جواب نمی‌دهد** → `Backup Faild!RetCode=0xf7204042` — کلاینت TFTP این فریمور فقط با **پورت ۶۹** حرف می‌زند (bind شدن روی ۶۹ در ویندوز = دسترسی Administrator). بدون `by tftp` → `ERROR::[SWM]WRONG CHANNEL NAME!`
- خروجی = کانفیگ در **فرمت بومی** `01 00 00 00 + AES` (۲۹۶۹۶ بایت — ذخیره‌شده: `research/hg8245h/backup_cfg_native.bin`)
- فایل‌های فلش (زنده، `ll /mnt/jffs2/`): `hw_ctree.xml` و `hw_ctree_bak.xml` (هر دو ۱۵۸۳۲ بایت، native)، `hw_boardinfo.xml` (۸۰۸B)، `hw_bootcfg.xml`، `xmlcfgerrorcode` (۰ = بدون خطای لود)، `CfgFile_Backup/V100R003C01SPC205B226.xml` (۷۹۳۸۳B — XML کامل پیش‌فرض که هر بوت نوشته می‌شود)
- مسیر دوم خواندن: وب `cfgfiledownload.cgi?RequestToken=<token>` (خروجی = همان hw_ctree.xml بومی، ۱۵۸۳۲B)

## ۶) وب V3R016 — لاگین و API

- لاگین (کشف از JS صفحهٔ ورود):
  ```
  cnt = GetRandCnt()  ← در HTML
  cookie: tid = md5(cnt) + md5(user+cnt) + md5(md5(pass)+cnt) + ":Language:english:id=-1"
  سپس GET /login.cgi → سشن sid
  ```
- اعتبارنامهٔ unitهای یارا: **telecomadmin / admintelecom** (AdminInfo در صفحه = `md5('telecomadmin')` — crack محلی + ورود زندهٔ موفق ✓)
- منو از `asp/getMenuArray.asp` — صفحات کلیدی: `html/network/wan.asp`، `html/network/wlan.asp`، `html/network/e8c_tr069.asp`، `html/voip/voipinterface.asp`، `html/management/cfgfile.asp`، `html/management/firmware.asp`، `html/management/reset.asp`
- مقادیر پیکربندی به‌صورت JS embed در صفحات می‌آید (مثلاً `WlanArr = new Array(new stWan("InternetGatewayDevice.LANDevice.1.WLANConfiguration.1",...))`) — منبع عالی برای verify بدون فایل کانفیگ
- فرم آپلود (فقط برای هشدار — استفاده نکنید): `cfgfileupload.cgi?RequestFile=…&FileType=config&RequestToken=<token>` multipart با فیلد `browse`
- توکن‌ها: `onttoken` (hidden input در صفحات) برای `set.cgi`/DBSave؛ `RequestToken` برای آپلود/دانلود

## ۷) مسیر نوشتن صحیح: `set.cgi` شیء-به-شیء (پیاده‌سازی v0.15.0)

الگوی واقعی وب (از JS صفحات): `POST set.cgi?x=<object path>&RequestFile=<page>` با بدنهٔ urlencoded `x.<attr>=<value>&…&x.X_HW_Token=<onttoken>`. مسیرهای شیء این مدل:

- TR-069: `InternetGatewayDevice.ManagementServer` (URL، Username، Password، PeriodicInformInterval، …)
- صوت: `InternetGatewayDevice.Services.VoiceService.1.VoiceProfile.1.SIP` (+ `.RTP`، `Line.1.SIP`)
- وایفای: `InternetGatewayDevice.LANDevice.1.WLANConfiguration.1` + `.PreSharedKey.1`
- WAN: `InternetGatewayDevice.WANDevice.1.WANConnectionDevice.<n>.WANPPPConnection.1` / `WANIPConnection.1`

پیاده‌سازی: `cfglib/webcfg.py` (اپ) — `HuaweiWebClient`: login خودکار tid→sid، استخراج onttoken، `set_object()`، `reboot()`. موتور: `Engine._prepare_web_set` (بکاپ بومی + baseline + وب-پلن) → `Engine._apply_web_plan` (اجرا هنگام flash) → نردبان ریبوت v0.12 (شل `reboot` این مدل در whitelist تأیید شد).

## ۸) یافتهٔ ایمنی: آپلود فایل کانفیگ ممنوع!

در تست زندهٔ roundtrip، بازگذاری **همان فایلی که وب دانلود کرده بود** (native ۱۵۸۳۲B از `cfgfiledownload.cgi`) از طریق `cfgfileupload.cgi` این نتیجه را داد:

- مودم فایل را پذیرفت (`success!`) و **خودش ریبوت شد** (پورت ۲۳: پایین +۲s، برگشت +۳۶s)
- پس از بوت، فایل‌های فلش سالم بودند (`xmlcfgerrorcode` صفر؛ hw_ctree ۱۵۸۳۲B) اما **کل لایهٔ داینامیک وب 404 شد** (همهٔ `html/*.asp`، `asp/getMenuArray.asp`، حتی `cfgfiledownload.cgi` و `cfgfileupload.cgi`؛ فقط `/`، `login.cgi`، `index.asp`، فایل‌های استاتیک css/js زنده ماندند)
- علت: `hw_ctree.xml` بخش‌های «DB-only» را ندارد و لود آن، جدول URLهای وب را از بین می‌برد
- بازیابی‌های امتحان‌شده: ۴ ریبوت گرم (شل `reboot`)، `system rollback` (→ «rollback to mini area!»)، آپلود بازگردانی (CGI مرده)، شبیه‌سازی دکمهٔ ریست (`test button start/end` فقط وضعیت الکتریکی کلیدها را گزارش می‌کند: fail) — **هیچ‌کدام وب را برنگرداند**
- فیبر به OLT وصل نیست (`display optic → LinkStatus: nok`) پس ACS هم نمی‌تواند بازپروویژن کند
- **بازیابی نهایی (دستی/کاربر):** قطع/وصل برق، نگه‌داشتن دکمهٔ ریست فیزیکی (۱۰s)، یا وصل فیبر (بازپروویژن ACS). دستگاه از نظر سرویس سالم است (وایفای/تلنت/کانفیگ فعال).
- **تصمیم طراحی:** مسیر نوشتن این مدل فقط و فقط `set.cgi` است؛ آپلود فایل در اپ/پلاگین ارائه نمی‌شود و در کتابچهٔ تلنت هشدار داده می‌شود.

## ۹) وضعیت پشتیبانی v0.15.0

| قابلیت | وضعیت روی HG8245H |
|---|---|
| تشخیص مدل (detect) | ✅ (ModelName HG8245 → درایور hg8245h، wifi=true) |
| پروفایل کامل (TR-069/WAN/صوت/LAN/زمان/سیستم) | ✅ + گروه وایفای فعال (applies_if=wifi) |
| بکاپ سریالی | ✅ بومی `backup cfg` (TFTP/69) + raw native |
| اعمال تنظیمات | ✅ وب set.cgi شیء-به-شیء (webcfg.py) — اثبات نهایی پس از بازگشایی وب واحد |
| ریبوت | ✅ نردبان v0.12 (شل reboot تأیید زنده) |
| verify | ✅ CLI (get wlan …) + وب (TR-069 page) — بدون مقایسهٔ درخت |
| فریمور بکاپ/بازگردانی | ✅ همان پایپ‌لاین v0.12 (UBI/dd) |
| batch/اکسل | ✅ عمومی؛ گروه wifi → ستون‌های wifi برای این مدل |
| کتابچهٔ تلنت | ✅ `telnet-books/hg8245h.html` |
| سینک/REST | ✅ عمومی (seed + مهاجرت v0.15.0) |

## ۱۰) آرتیفکت‌ها

- `research/hg8245h/backup_cfg_native.bin` — بکاپ بومی ۲۹۶۹۶B (TFTP/69)
- `scripts/probe_0150_stage*.py`، `probe_0150_*.py` — کل پروب‌های میدانی
- `scripts/build_hg8245h_baseline.py` — سازندهٔ baseline
- `scripts/e2e_hg8245h_0150.php` — e2e سندباکس (۳۶ چک)
- `cfglib/baselines/hg8245h_v3r016.xml.gz` — baseline باندل‌شدهٔ اپ

## ۱۱) فیکس‌های میدانی v0.15.1/v0.16.0 و کالیبراسیون set.cgi (۲۰۲۶-۱۰-۰۹)

* **کوکی وب بعد از ریست:** این فریمور سشن را با `Set-Cookie: Cookie=sid=...:Language:english:id=1;path=/` می‌دهد (نام کوکی literally «Cookie») — لاگین موفق بود ولی چک سشن رد می‌شد؛ هر دو شکل پذیرفته شد.
* **بدنه‌های chunked نصفه:** httpd این فریمور گاهی اتصال را قبل از کامل‌شدن بدنه می‌بندد (`IncompleteRead` روی redirect-stubهای ۴۷بایتی) — `_tolerant_read` پاسخ ناقص را می‌پذیرد.
* **apply وب بدون ریبوت:** نوشتن‌های set.cgi فوری‌اند و از بوت رد می‌شوند (اثبات: WiFi بعد از ریبوت سالم ماند)؛ ریبوت گرم لایهٔ داینامیک وب را می‌اندازد تا قطع/وصل برق — پس مسیر وب خودش ریبوت نمی‌کند.
* **TR-069 از وب:** صفحهٔ واقعی مقدار CWMP را در آرایهٔ JS `new stCWMP("InternetGatewayDevice.ManagementServer","1","43200","", "http://acs","cpe",...)` نگه می‌دارد — فیلدها: [domain، Enable، Interval، Time، URL، Username، ...]. پارس قدیمی input-based هرگز match نمی‌شد.
* **پروکسی صوت در vspa:** مقدار CONFIGURED در `Home DomainName : <ip>` است؛ `PriProxy IP` وضعیت runtime ثبت است (با فیبر قطع `255.255.255.255`). **تعداد پورت‌های فیزیکی صوت = تعداد `Port Number :` در خروجی vspa — واحد واقعی: 2 (پورت 0 و 1).**
* **کالیبراسیون ErrCode فرم set.cgi (v0.16.0):** نوشتن هر شیء با «فرم صفحهٔ RequestFile» اعتبارسنجی می‌شود:
  - `RequestFile=html/management/reset.asp` → `ManagementServer` و `VoiceProfile.1.SIP` پذیرفته شد (زنده).
  - اشیاء WAN (`WANDevice.1.WANConnectionDevice.n.*`) و `Line.1/2` با لایهٔ رندر مرده: `0xf710e028` / `0x1` — حتی `ManagementServer` با `RequestFile=html/network/wan.asp` (صفحه مرده) → `0x1`.
  - نتیجه: apply وب فقط ManagementServer را الزامی می‌داند؛ بقیه best-effort با هشدار — بازپروویژن کامل WANها وظیفهٔ ACS یاراست. با وب سالم (ریبوت سرد) همهٔ فرم‌ها در دسترس‌اند (v0.15.0: نوشتن WiFi زنده اثبات شد).
* **E2E نهایی (v0.16.0):** detect → اثبات دو پورت vspa → بکاپ بومی ۱۶۰۴۰B + باندل سریالی → prepare(یارا+TEL2) → apply (ManagementServer ✓ / SIP ✓ / بقیه skip با هشدار) → verify (proxy=10.123.101.84 ✓، WiFi ✓، url_ok=true ✓) → ریبوت گرم ۲۶s → ماندگاری ✓ → `e2e-0160-result.json (ok:true)`.
