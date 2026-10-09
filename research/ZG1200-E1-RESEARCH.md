# نتایج کالبدشکافی ZG1200-E1 (Internet Box 1000) — مرجع مدل دوم پلاگین Configrator

تاریخ: 2026-10-07 — مودم آزمایشی: ZG1200-E1 در 192.168.100.1 (متصل مستقیم به PC کاربر، IP کاربر 192.168.100.56)
روش تحقیق: **پل میدانی فعال (tpptc.ir)** — همه دستورات از راه دور روی PC کاربر اجرا شد (telnet.run / py.exec / http.request / tftp از طریق cfg-agent).

## 1. مشخصات دستگاه (همه از خروجی واقعی)
- مدل: **ZG1200-E1** — `ModelName = ZG1200-E1`، `ProductClass = ZG1200-E1`
- توضیح کارخانه: `ZG1200-E1 GPON Terminal (CLASS B+/PRODUCT ID:2150082768EGG3009927/CHIP:00050020151103)`
- نام تجاری رابط وب: **«Internet Box 1000»** — اما **پلتفرم هوآوی است**:
  - بنر تلنت: `Welcome Visiting Huawei Home Gateway`
  - hostname هسته: `EchoLife_WAP` — `Linux EchoLife_WAP 3.10.53-HULK2 #1 SMP Fri Oct 20 01:08:58 CST 2017 armv7l`
  - پردازنده: Hisilicon A9 (ARMv7 rev 1) — کامپایلر SDK V100R005C00SPC030B050
- سخت‌افزار: **8B7.A** — `hard_version`؛ `board_type = 24`
- فریمور: **V3R017C10S125** (`main_version = V300R017C10SPC125B176`، ReleaseTime 2017-11-16)
- سریال GPON نمونه: **48575443C15FFC65** (پیشوند `48575443` hex = `HWTC`)
- MAC پایه (hw_boardinfo obj 0x0a): `9C:52:F8:C1:5F:FC` + ۸ MAC پشت‌سرهم (0x0c تا 0x13)
- **وایفای ندارد** (تأیید سه‌گانه: نبود WLANConfiguration، web wlanFlag، تأیید کاربر)

## 2. دسترسی‌ها (تأیید عملی از طریق پل)
- تلنت (پورت 23): `root` / `admin` → پرامپت `WAP>` + هشدار «Password is default value» (بی‌خطر)
- `su` در WAP> → `SU_WAP>` **بدون رمز**؛ `shell` → BusyBox شل کامل `WAP(Dopra Linux) #`
- زنجیره دقیقاً هم‌ساخت HG8120C است (WAP CLI مشترک — خروجی `?` همان فهرست استاندارد amp/bbsp/…)
- وب (پورت 80): صفحه ورود با `ProductName = "Internet Box 1000"` و `ProductName = 'ZG1200\x2dE1'` — انگشت‌نگاری مدل از وب ممکن است

## 3. معماری پیکربندی
- مسیرها: `/mnt/jffs2/hw_ctree.xml` + `/mnt/jffs2/hw_ctree_bak.xml` + `/mnt/jffs2/hw_boardinfo` + `hw_bootcfg.xml`
- پارتیشن: `/dev/ubi0_13` روی `/mnt/jffs2` (ubifs rw، 16.7MB) — هم‌ساخت HG8120C
- ⚠️ **فرمت بومی روی هر دو فایل کانفیگ**: کشیدن با TFTP موفق بود ولی هر دو هدر `01 00 00 00` + بدنه AES دارند (hw_ctree.xml = 22104 بایت، bak = 22024 بایت) — zcat خروجی خالی می‌دهد. یعنی:
  - بکاپ خام = نقطه بازگردانی معتبر (مودم فرمت خودش را می‌خواند)
  - خواندن محتوا فعلاً غیرممکن → **مسیر baseline** (همان راهکار v0.7.5 اپ)
  - پس از یک اعمال موفق gzip، مسیر خواندن خودترمیم می‌شود (bak → gzip)
- `hw_boardinfo` **متن ساده** و خواناست (فرمت `obj.id = "0x…" ; obj.value = "…";`) — سریال/MAC/شناسه برد داخل آن است
- `hw_bootcfg.xml`: `<root> <sys_boot start_area="0" …/> </root>` — 89 بایت متن ساده
- ابزار `cfgtool`/`cfgtools`/`cfgtoolc` در `/bin` موجودند و Usage چاپ می‌کنند، ولی **همه شکل‌های دستور (get با PATH عمیق، gettofile با ترتیب‌های مختلف، clone با مسیر نمونه Usage) فقط Usage برمی‌گردانند و فایلی نمی‌سازند** — مثل HG8120C عملاً غیرفعال؛ اتکا ممنوع

## 4. جدول پارتیشن فلش (خروجی واقعی cat /proc/mtd)
```
mtd0  startcode (1MB)      mtd9/10  kernelA/kernelB (3.03MB هرکدام)
mtd1  ubifs (127MB!)       mtd11/12 rootfsA/rootfsB (28.03MB هرکدام)
mtd2  reserved             mtd13/14 wifi_paramA/B (بلااستفاده در این مدل)
mtd3/4  ubootA/B           mtd15    system_param
mtd5/6  flash_configA/B    mtd16    file_system
mtd7/8  slave_paramA/B
```
- بوت دو بانکی A/B — `display swm bootstate` بانک فعال را می‌دهد (RunArea:1 = A)
- قوانین ایمنی بکاپ/بازگردانی فریمور اپ (FW_SKIP_NAMES + گیت بانک فعال) با همین جدول سازگار است — بدون تغییر کد

## 5. رابط‌های شناسایی برای برنامه (تأیید parse)
- `display deviceInfo` → `ModelName = ZG1200-E1` (رجکس `ModelName\s*=\s*(\S+)` اپ و PHP عیناً کار می‌کند)
- `display version` → `hardware version = 8B7.A`، `main software version = V3R017C10S125`
- `display sn` → `sn = 48575443C15FFC65`
- دستوراتی که در این فریمور **نیستند**: `display productmode`، `display ontinfo 0` (خطای Command is not existed) — تشخیص به همان سه دستور بالا تکیه می‌کند
- `display board 0` → «Command is not right» (گرامرش متفاوت است — مورد استفاده نیست)

## 6. پشتیبانی پیاده‌شده در این نسخه (v0.11.0)
- **اپ دسکتاپ**: baseline جدید `cfglib/baselines/zg1200e1_v3r017.xml.gz` (بر پایه درخت خانواده C10؛ WlanEnable=0) + ثبت در `Engine.BASELINES` + پیش‌فرض خانواده برای مدل‌های ناشناخته حفظ شد
- **پلاگین**: درایور اختصاصی `Configrator_Driver_ZG1200E1 extends Configrator_Driver_HG8120C` (detect: driver=zg1200e1، wifi=false) + ثبت در Factory + **seed خودکار مدل** در DB (نصب تازه + مهاجرت نصب‌های موجود): slug `zg1200-e1`، brand «Internet Box»، display_name «Internet Box ZG1200-E1»، wifi=0، engine `huawei_igd_xml`، sw_hint V3R017C10S125 + schema/docs تولیدشده
- **کتابچه تلنت**: `telnet-books/zg1200-e1.html`
- هر سه مسیر (اپ / پلاگین / پل) به یک پایپ‌لاین مشترک می‌روند: telnet→su→shell، بکاپ خام، ویرایش IGD XML، push gzip، sync، validate، reboot، verify

## 7. تایید نهایی میدانی
- اعمال end-to-end پروفایل یارا روی همین مودم از طریق پل: **تأیید شده** (بند «Stage Summary» worklog Task 18 — detect/prepare/flash/verify سبز، دو WAN و TR-069 یارا پس از بوت روی وضعیت واقعی دستگاه راستی‌آزمایی شد)

## 8. باز و بسته‌های تحقیق
- باز: رفتار دقیق ACS اپراتور قبلی این مدل (اگر دستگاه provision شده باشد) — مثل HG8120C باید CWMP را در اولین پروفایل‌دهی بازتخصیص داد
- باز: الگوریتم دقیق رمزنگاری فرمت بومی `01 00 00 00` (فقط برای خواندن کلیدهای فعلی لازم است؛ برای نوشتن لازم نیست)
- بسته: روش شناسایی (سه دستور استاندارد)، معماری فایل‌ها، مسیر نوشتن، نقشه پارتیشن‌ها، وضعیت cfgtool، وضعیت وایفای

## 9. یافته‌های تکمیلی v0.12.0 (کالبدشکافی دوم ۲۰۲۶-۱۰-۰۷/۰۸ — ریبوت و فلش)

### 9.1 ریبوت — ریشهٔ واقعی «مودم ریبوت نمی‌شود»
* `/sbin/reboot` روی این فریمور **اسکریپت شل ۲۳۲ بایتی** است (نه symlink به busybox):
  ```sh
  umount -f /mnt/jffs2 > /dev/null
  release.sh 1> /dev/null 2> /dev/null
  killall -12 ctrg_m
  sleep 2
  busybox reboot -f   # (با آرگومان: busybox reboot $* -f)
  ```
* وقتی `/mnt/jffs2` unmount باشد (رفتار عادی دیمون provision بعد از بوت — بخش 3)،
  `umount -f` با «Invalid argument» می‌شکند و **کل چرخهٔ ریبوت بی‌اثر می‌شود**؛ حتی
  فراخوانی مستقیم `busybox reboot -f` هم مودم را خاموش نمی‌کند (بازتولید واقعی از
  طریق پل: پورت تلنت هرگز پایین نیامد؛ uptime تغییری نکرد).
* **مسیر مطمئن OEM: فرمان CLI `reset` در پرامپت SU_WAP>** (قبل از `shell`). خروجی
  `reset ?`: «reset -- reset board» یعنی ریستارت برد؛ ریست کارخانه جداگانه
  `restore manufactory` است. روی مودم واقعی: پورت بعد از ~۶ ثانیه پایین، بوت ~۵۷ ثانیه.
* راه‌حل پیاده‌شده (اپ + درایور پلاگین): نردبان ریبوت `reboot` (شل) → `reset` (CLI)
  → `busybox reboot -f`، هر بار با پایش واقعی پایین‌آمدن پورت تلنت (تا ۳۵ ثانیه).

### 9.2 فلش — پارتیشن‌ها UBI هستند
* `cat /sys/class/mtd/mtd6/{type,writesize,erasesize,size}` → `ubi / 2048 / 126976 / 253952`.
* نوشتن خام با dd با بلاک پیش‌فرض ۵۱۲ بایت با EINVAL می‌میرد؛ نوشتن **هم‌صفحهٔ
  ۲۰۴۸** تأیید شد (۱۲۴+۰ رکورد؛ md5 پارتیشن قبل/بعد یکسان با بایت‌های یکسان).
* ابزارهای ubi/flash در busybox این فریمور وجود ندارند (فقط md5sum و gunzip مرتبط)؛
  پس نوشتن = dd هم‌صفحه + تأیید md5.
* رد کردن فلاش‌های عمدتاً خالی: پارتیشن‌های پارامتر ~۲۴۸KB به زیر ۱KB gzip می‌رسند
  (نمونهٔ واقعی: system_param → ۴۷۲ بایت) — چک «<۱KB = خطا» اشتباه بود و حذف شد؛
  به‌جایش جادوی gzip + مقایسهٔ دقیق حجم سمت مودم (`ls -l`) با بایت‌های دریافتی.

### 9.3 بلوک صوت (Voice/SIP) در درخت کانفیگ
مسیر گره‌ها (برای XmlMod): `VoiceServiceInstance/VoiceProfile/VoiceProfileInstance`
(نمونهٔ واقعی InstanceID=1 + یک «قالب» با InstanceID=4294967294 که نباید ویرایش شود)
→ `SIP` (ProxyServer/Port/Transport، X_HW_SecondaryProxyServer…، RegistrarServer…،
OutboundProxy…، UserAgentDomain، RegistrationPeriod، RegisterRetryInterval، DSCPMark)
+ `Line/LineInstance` (Enable=Enabled/Disabled، DirectoryNumber، SIP/AuthUserName/
AuthPassword/URI، CallingFeatures/*) + `RTP` (DSCPMark) و `RTP/X_HW_Extend`
(DefaultCodec). سرورهای SIP واقعی شبکهٔ یارا/مخابرات در نمونهٔ کالبدشکافی‌شده:
Proxy = 10.123.101.84 و ثانویه = 10.123.101.79 (پورت 5060/UDP).

### 9.4 دو پورت تلفن (POTS) — v0.16.0
تأیید میدانی کاربر (۲۰۲۶-۱۰-۰۹): **این مدل دو خروجی تلفن (POTS) دارد** — TEL1 و TEL2. درخت کارخانه فقط یک پورت فیزیکی ثبت کرده است (`PhyInterface NumberOfInstances="1"` با `PhyInterfaceInstance InstanceID="1" InterfaceID="1" PhyPort="0"`) و یک LineInstance واقعی (`PhyReferenceList="1"`)؛ پورت دوم در زمان ساخت خط دوم مهیا می‌شود.
* baseline باندلی اپ (v0.16.0) هر دو را پیش‌تدارک دارد: `LineInstance InstanceID="2" PhyReferenceList="2"` (ساختار clone خط ۱ با اعتبارنامه‌های خالی) + `PhyInterfaceInstance InstanceID="2" InterfaceID="2" PhyPort="1"` و `NumberOfInstances="2"` — قالب VPI (4294967294) دست‌نخورده می‌ماند. مسیر فلش XML با همین baseline، TEL2 را واقعاً روی دستگاه مهیا می‌کند.
* نگاشت پروفایل: فیلدهای `line2_enable/phone_number2/auth_user2/auth_pass2/uri2/caller_id2/call_waiting2/hotline_enable2/hotline_number2` (گروه صوت؛ سرورهای SIP بین دو خط مشترک است — سطح VoiceProfile). XmlMod (PHP/Python) خط واقعی دوم را با پیمایش اجداد از خط قالب جدا می‌کند.
* مدل‌های تک‌پورت خانواده (HG8120C/NZT-8120C/HG8585L): کلیدهای line2 نادیده گرفته می‌شوند — هیچ خط ساختگی‌ای ساخته نمی‌شود.
