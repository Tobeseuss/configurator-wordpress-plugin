# نتایج کالبدشکافی Huawei HG8585L — مرجع مدل چهارم پلاگین Configrator

تاریخ: 2026-10-08 — مودم آزمایشی: HG8585L در 192.168.100.1 (متصل مستقیم به PC کاربر، IP کاربر 192.168.100.56)
روش تحقیق: **پل میدانی فعال (tpptc.ir، کلید پل جدید cfgb_)** — همه دستورات از راه دور روی PC کاربر اجرا شد (telnet.run / py.exec / http.request / tftp از طریق cfg-agent).

## 1. مشخصات دستگاه (همه از خروجی واقعی)
- مدل: **HG8585L** — `ModelName = HG8585L`، `ProductClass = HG8585L`
- توضیح کارخانه: `EchoLife HG8585L GPON/EPON Terminal (CLASS B+/PX20+/PRODUCT ID:2150085117LDP6000500/CHIP:00070020160511)`
- سازنده: `Manufacturer = Technologies Co., Ltd` (نام برند در فیلد حذف شده) + OUI `00259E` (هوآوی)
- **هوآوی خالص است** — بنر تلنت `Welcome Visiting Huawei Home Gateway / Copyright by Huawei Technologies Co., Ltd.`؛ فقط وب با برند اپراتور **«Internet Box 1000»** عرضه می‌شود (مشترک با ZG1200-E1/NZT)
- سخت‌افزار: **1746.A** از `display version` (فایل `hard_version` = `9F6.A` — دو شناسه متفاوت؛ هر دو مستند شد) — `board_type = 5`
- فریمور: **V3R017C10S120** اصلی (ReleaseTime 2017-03-19) + standby **V3R016C10S138**؛ uboot 2010.03؛ BusyBox 1.18.4
- هسته: `Linux EchoLife_WAP 3.10.53-HULK2 #1 SMP Fri May 13 14:34:53 UTC 2016 armv7l` — Cortex-A9
- سریال GPON نمونه: **48575443FF361763** (پیشوند `48575443` hex = `HWTC`)
- ماژول اپتیکال نمونه: VendorPN `HW-BOB-0012`، VendorName HUAWEI (GPON/EPON دو-مد؛ xpon_mode=1)
- MAC پایه (hw_boardinfo obj 0x0a): `9C:52:F8:51:56:E3`
- **وایفای ندارد** (تأیید: صفحه وب بدون هیچ رشته wlan/wifi/wireless + تأیید کاربر + wifi_param بلااستفاده)
- پورت صوت (POTS) دارد — فرآیند `voice_h248sip` فعال (بند ۹)

## 2. دسترسی‌ها (تأیید عملی از طریق پل)
- تلنت (پورت 23): `root` / `admin` → پرامپت `WAP>` + هشدار «Password is default value» (بی‌خطر)
- `su` در WAP> → `SU_WAP>` **بدون رمز**؛ `shell` → BusyBox شل کامل `WAP(Dopra Linux) #`
- زنجیره دقیقاً هم‌ساخت HG8120C/ZG1200-E1/NZT-8120C است
- ⚠️ در شل، دستور `display` وجود ندارد (`/bin/sh: display: not found`) — display فقط در WAP/SU_WAP
- وب (پورت 80): `ProductName = 'HG8585L'` + `ProductName = "Internet Box 1000"`
- فهرست CLI فقط با `؟` (help خطا می‌دهد — مثل NZT)؛ ۵٬۱۷۴ کاراکتر فهرست کامل در `research/hg8585l/wap_cli_help_full.txt`

## 3. معماری پیکربندی
- مسیرها: `/mnt/jffs2/hw_ctree.xml` (21,800B) + `hw_ctree_bak.xml` (21,784B) + `hw_default_ctree.xml` (16,968B) — **هر سه فرمت بومی 01 00 00 00 + AES** (مثل ZG1200-E1/NZT؛ برخلاف HG8120C که bak خوانا می‌ماند)
- پارتیشن: `/dev/ubi0_13` روی `/mnt/jffs2` (ubifs rw) — هم‌ساخت خانواده
- `hw_boardinfo` **متن ساده** (سریال/MAC/شناسه برد)؛ `hw_bootcfg.xml` متن ساده ۸۹ بایتی
- 🔑 **یافته جدید v0.14.0**: کلید رمز در `/etc/wap/aes_string` = `hex:13395537D2730554` (۸ بایت). مشتق‌سازی ساده (zero-pad، تکرار، md5/sha256، ECB/CBC با آفست‌های 4..64) بدنه را باز نکرد — الگوریتم کامل همچنان **باز** است؛ برای مسیر نوشتن (gzip) لازم نیست
- ابزار `cfgtool`/`cfgtoolc`/`cfgtools` در `/bin` موجودند و Usage چاپ می‌کنند (get/gettofile/set/add/del/batch/create) — مثل بقیه خانواده عملاً غیرفعال؛ اتکا ممنوع

## 4. جدول پارتیشن فلش (خروجی واقعی cat /proc/mtd)
```
mtd0  startcode (1MB)      mtd9/10  kernelA/kernelB (3.03MB هرکدام)
mtd1  ubifs (127MB!)       mtd11/12 rootfsA/rootfsB (28.03MB هرکدام)
mtd2  reserved             mtd13/14 wifi_paramA/B (بلااستفاده در این مدل)
mtd3/4  ubootA/B           mtd15    system_param (UBI: type=ubi writesize=2048)
mtd5/6  flash_configA/B    mtd16    file_system
mtd7/8  slave_paramA/B
```
- بوت دو بانکی A/B — `display swm bootstate` این نمونه: `StartArea: 1`، `RunArea: 1` (بانک A فعال؛ standby روی بانک B فریمور قدیمی‌تر)
- قوانین ایمنی بکاپ/بازگردانی فریمور اپ (FW_SKIP_NAMES + گیت بانک فعال + dd هم‌صفحه UBI) با همین جدول سازگار است — بدون تغییر کد

## 5. رابط‌های شناسایی برای برنامه (تأیید parse)
- `display deviceInfo` → `ModelName = HG8585L` (رجکس `ModelName\s*=\s*(\S+)` اپ و PHP عیناً کار می‌کند)
- `display version` → `hardware version = 1746.A`، `main software version = V3R017C10S120`
- `display sn` → `sn = 48575443FF361763`
- دستورات موجود مهم: `display optic`، `display swm bootstate/state`، `display wan layer all`، `display wanmac` (**در این فریمور پشتیبانی می‌شود** — برخلاف NZT)، `reset`، `restore manufactory`، `save data`
- `display boardInfo` → «Command is not existed» (گرامرش نیست — دستور درست `display boardItem` است)

## 6. وضعیت نوری و شبکه (مهم برای تفسیر تست میدانی)
- `display optic` در زمان آزمایش: `LinkStatus: nok`، RxPower/TxPower = `--` — **فیبر متصل نیست**
- یعنی WANها تا اتصال فیبر بالا نمی‌آیند؛ اعتبار چرخهٔ کانفیگ باید از وضعیت درخت/فایل‌ها سنجیده شود نه لینک WAN (همان ملاک ZG1200-E1)
- `display wan layer all` ساختار لایه‌ای استاندارد (IPV4IF/IPV6IF/ETHLINK) — نمونه دارای IP مدیریت قبلی 10.173.162.247 روی wan1

## 7. ریبوت — اسکریپت شل (نردبان v0.12.0 لازم و کافی)
- `/sbin/reboot` اسکریپت شل **۱۷۱ بایتی**:
  ```sh
  #! /bin/sh
  umount -f /mnt/jffs2 > /dev/null
  release.sh 1> /dev/null 2> /dev/null
  sleep 2
  if [ $# -eq 0 ]; then busybox reboot -f; else busybox reboot $* -f; fi
  ```
  (کمی کوتاه‌تر از ZG1200-E1: بدون خط `killall -12 ctrg_m`)
- همان ریسک شناخته‌شده: اگر `/mnt/jffs2` از قبل unmount باشد، `umount -f` می‌شکند و ریبوت بی‌اثر می‌شود → نردبان `reboot` (شل) → `reset` (SU_WAP>) → `busybox reboot -f` با پایش پورت — در اپ و درایور PHP همین پیاده‌سازی شده و روی این مدل هم فعال است
- ریست کارخانه جداگانه: `restore manufactory` (موجود در CLI)

## 8. پشتیبانی پیاده‌شده در این نسخه (v0.14.0)
- **اپ دسکتاپ**: baseline جدید `cfglib/baselines/hg8585l_v3r017.xml.gz` (درخت خانواده C10؛ WlanEnable=0؛ بلوک صوت سالم) + ثبت در `Engine.BASELINES["HG8585L"]` + پیش‌فرض خانواده حفظ شد
- **پلاگین**: درایور اختصاصی `Configrator_Driver_HG8585L extends Configrator_Driver_HG8120C` (detect: driver=hg8585l، wifi=false) + Factory (HG8585) + **seed خودکار مدل** در DB (نصب تازه + مهاجرت نصب‌های موجود، idempotent): slug `hg8585l`، brand «Huawei»، display_name «Huawei HG8585L (Internet Box)»، wifi=0، engine `huawei_igd_xml`، sw_hint V3R017C10S120 + schema/docs + پروفایل یارای فوری
- **کتابچه تلنت**: `telnet-books/hg8585l.html`
- هر سه مسیر (اپ / پلاگین / پل) به یک پایپ‌لاین مشترک می‌روند: telnet→su→shell، بکاپ خام، ویرایش IGD XML، push gzip، sync، validate، reboot (نردبان)، verify

## 9. صوت (Voice/SIP)
- فرآیند `voice_h248sip` فعال (POTS) — بلوک VoiceService/VoiceProfile/SIP/Line/RTP در درخت خانواده معتبر است
- پروفایل یارا: پروکسی 10.123.101.84/.79، پورت 5060 UDP، ناحیه IR، DSCP 26/46، کدک G.711ALaw، RFC2833 (گروه voice کامل v0.12.0 — بدون تغییر)

## 10. باز و بسته‌های تحقیق
- باز: الگوریتم دقیق رمزگشایی فرمت بومی (کلید ۸ بایتی aes_string یافت شد ولی مشتق‌سازی ساده کافی نبود — فقط برای خواندن لازم است؛ نوشتن مستقل از آن)
- باز: رفتار دقیق ACS اپراتور قبلی (دستگاه IP مدیریت 10.173.162.247 داشت — احتمالاً provision شده؛ CWMP باید در اولین پروفایل‌دهی بازتخصیص داده شود)
- بسته: روش شناسایی (سه دستور استاندارد)، معماری فایل‌ها، مسیر نوشتن، نقشه پارتیشن‌ها، وضعیت cfgtool، وضعیت وایفای/صوت، مکانیزم ریبوت، بانک فعال بوت

## 11. تایید نهایی میدانی
- اعمال end-to-end پروفایل یارا روی همین مودم از طریق پل: بند «Stage Summary» worklog Task 22 — detect/prepare/flash/verify سبز
- آرتیفکت‌های خام: `research/hg8585l/` (کانفیگ‌های pulled، فهرست CLI کامل، وب، boardinfo، bootcfg، متادیتای مراحل)
