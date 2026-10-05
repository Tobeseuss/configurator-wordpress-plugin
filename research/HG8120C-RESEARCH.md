# نتایج کالبدشکافی Huawei HG8120C — مرجع طراحی پلاگین Configrator

تاریخ: 2026-10-02 — مودم آزمایشی: HG8120C در 192.168.100.1 (متصل مستقیم به PC کاربر، IP کاربر 192.168.100.56)

## 1. مشخصات دستگاه
- مدل: HG8120C (GPON ONT، Class B+، بدون WiFi — تأییدشده هم از وب هم از نبودِ WLANConfiguration در درخت کانفیگ)
- سخت‌افزار: 1326.A — فریمور اصلی: V3R018C10S100 (ReleaseTime 2017-09-07)
- نسخه کامل محصول: V300R017C10SPC120A1709050021، چرخه: Dopra Linux + BusyBox v1.18.4
- MAC پایه: 48:43:5A:9E:58:62 (8 MAC پشت‌سرهم برای WAN/LAN)
- دسترسی GPON: access mode = gpon، SN در `display sn`

## 2. دسترسی‌ها (همه تأییدشده به‌صورت عملی)
- تلنت (پورت 23): `root` / `admin` → پرامپت `WAP>` (هشدار "Password is default value" می‌دهد ولی اجازه ورود کامل می‌دهد)
- `su` در WAP> → پرامپت `SU_WAP>` **بدون رمز** (در این فریمور V3R018)
- `shell` در SU_WAP> → شل کامل BusyBox به‌صورت `WAP(Dopra Linux) #`
- وب (پورت 80): کاربران `root` (سطح 1) و `telecomadmin` (سطح 0) — ورود root/admin از مرورگر تست شد و موفق بود (صفحه index.asp با فریم)
- کلیدهای وب/تلنت در درخت کانفیگ ذخیره می‌شوند: `UserInterface → X_HW_CLIUserInfo` (هش sha256+salt، EncryptMode=2) و `X_HW_WebUserInfo` (PassMode=2)

## 3. معماری پیکربندی (مهم‌ترین یافته)
- کانفیگ ماندگار: `/mnt/jffs2/hw_ctree.xml` (پارتیشن ubifs با mount rw) + بکاپ `/mnt/jffs2/hw_ctree_bak.xml`
- چرخه بوت (تأیید نهایی): دستگاه فایل gzip را می‌خواند → `hw_ctree_bak.xml` را با همان محتوا می‌نویسد → بعداً `hw_ctree.xml` را در قالب دودویی خودش (هدر `01 00 00 00` + AES، DBEncrypt="1") بازنویسی می‌کند. `aescrypt2` آن را باز نمی‌کند.
- **مسیر خواندن پایدار: `hw_ctree_bak.xml` همیشه gzip و خواناست** (کپی کانفیگ بارگذاری‌شده در بوت فعلی) — پلاگین اول hw_ctree.xml را می‌گیرد، در شکست به bak سوییچ می‌کند
- **مسیر نوشتن: دستگاه فایل gzip ساده را می‌پذیرد، پارس و اعمال می‌کند** (چند بار end-to-end تست شد؛ مقدار تغییر یافته بعد از ریبوت با grep تأیید شد)
- ⚠️ **رفتار ACS (کشف مهم):** با EnableCWMP=1، مودم به yaraacs Inform زد و در همان نشست پارتیشن کانفیگ unmount شد (`UBI error -16` سپس unmount عمدی — dmesg). بعد از ریبوت بعدی پارتیشن سالم برگشت. یعنی ACS یارا (یا فرایند provision دستگاه) با دیدن دستگاه می‌تواند کانفیگ را بازسازی/ریست کند. برای مودم‌هایی که باید از اپراتور قبلی خارج شوند، اول CWMP را خاموش/بازتخصیص کنید.
- ساختار درخت: ریشه `InternetGatewayDevice` (مدل TR-069) — فایل کامل رمزگشایی‌شده 140,691 بایت (`pulled_ct.xml`)
- ابزارهای `cfgtool`/`cfgtools`/`cfgtoolc` روی این فریمور عملاً غیرفعال/بدون دايمون هستند (همه فرم‌های سینتکس تست شد) — اتکا به آن‌ها ممنوع
- `Bbspcmd wlwan get db` با دیمن bbsp حرف می‌زند ولی گرامر کاملش مستند نیست
- اکوی ترمینال شل با `stty -echo` خاموش می‌شود (پلاگین همین کار را می‌کند)

## 4. روش نوشتن کانفیگ (تست عملی موفق end-to-end)
جریان اثبات‌شده روی همین مودم:
1. `telnet` → root/admin → `su` → `shell`
2. `zcat /mnt/jffs2/hw_ctree.xml > /var/work.xml`
3. ویرایش XML (در تست: `sed 's/PeriodicInformInterval="30"/PeriodicInformInterval="45"/'`)
4. `gzip -f /var/work2.xml`
5. بکاپ: `cp /mnt/jffs2/hw_ctree.xml /var/ctree_boot_backup`
6. `cp /var/work2.xml.gz /mnt/jffs2/hw_ctree.xml` + `sync`
7. `reboot` (~30-60 ثانیه تا بالا آمدن)
8. راستی‌آزمایی بعد از بوت: pppd روی wan1 (VLAN 800 اینترنت) و dhcpc روی wan2 (VLAN 700 VOIP) فعال — یعنی دستگاه از فایل ویرایش‌شده بوت شده (کانفیگ کارخانه چنین WANهایی ندارد)
- پشتیبان بایت‌به‌بایت فایل اصلی: `research/pulled_hw_ctree_orig.xml.gz`
- انتقال فایل دوطرفه بدون نصب چیزی روی مودم: کلاینت tftp مودم (`tftp -p/-g -l <local> -r <remote> <PC-IP>`) + سرور tftp سمت PC/وردپرس؛ `wget` مودم هم برای pull از وردپرس موجود است
- هشدار: XML باید کاملاً معتبر بماند؛ خطای پارس در بوت می‌تواند به رفتار پیش‌فرض/بکاپ بینجامد. `xmlcfgerrorcode` در /mnt/jffs2 خطای قبلی را ثبت می‌کند

## 5. بخش‌های کلیدی درخت کانفیگ (برای رِسیپی فاز ۱)
- **TR-069**: `InternetGatewayDevice.ManagementServer` — مقادیر فعلی این واحد:
  - `EnableCWMP="0"` (غیرفعال) — `URL="http://yaraacs.tci.ir:7547"` — `Username="yaraacs"`
  - `ConnectionRequestUsername="yaraacs"` — `PeriodicInformEnable="1"`، `PeriodicInformInterval="30"`
  - رمزهای `$2...` قالبِ رمزشده هوآوی‌اند؛ نوشتن مقدار متنی ساده معمولاً پذیرفته می‌شود (باید با ACS واقعی تست شود)
- **WAN**ها: `WANDevice.1.WANConnectionDevice.{1,2}`:
  - Instance 1: `WANPPPConnection` — PPPoE، VLAN 800/PRI 0، ServiceList=INTERNET، Username=`2198938134@tct7`، BindPhyPortInfo=LAN1,LAN2، NATEnabled=1، PAP
  - Instance 2: `WANIPConnection` — DHCP، VLAN 700/PRI 5، ServiceList=VOIP
  - Attributeهای مهم: Enable، ConnectionType، X_HW_SERVICELIST، X_HW_VLAN، X_HW_PRI، X_HW_MacId، X_HW_VLANMode=2، X_HW_TR069FLAG
- **مسیرهای کمکی**: `Layer3Forwarding.X_HW_policy_route` (اتصال پورت LAN به WAN)، `X_HW_AclServices` (TELNETLanEnable=1، HTTPLanEnable=1)
- **وایفای (مدل‌های WiFiدار)**: زیردرخت `LANDevice.1.WLANConfiguration.{1,2}` — در HG8120C وجود ندارد؛ در HG8245H/HG8247U و... باید add شود
- **حساب‌ها**: تغییر/ایجاد کاربر web با نوشتن `X_HW_WebUserInfoInstance` (ساختار هش: sha256(رمز+salt) — الگوی دقیق باید استخراج شود؛ برای فاز ۱ لازم نیست)

## 6. رابط وب (برای تشخیص مودم و درایور HTTP آینده)
- صفحه ورود: `/` (login.asp داخلی)، لاگین با MD5 در `resource/common/safelogin.js`، سابمیت با `SubmitForm()`
- بعد از ورود: `index.asp` فریم‌محور؛ فریم محتوا مثل `/html/ssmp/accoutcfg/account.asp`
- منوها از `frame.asp` — صفحات کلیدی: `html/bbsp/waninfo/waninfo.asp`، `html/bbsp/wan/wan.asp` (ویرایش WAN)، `html/ssmp/cfgfile/cfgfileroot.asp`، `html/amp/ontauth/passwordcommon.asp`
- مکانیزم نوشتن وب: POST به `*.cgi` (مثل `changeMenu.cgi?&RequestFile=...` و `set.cgi?`) با پارامتر `x.X_HW_Token`
- `wlanFlag='0'` در index.asp ← تشخیص وایفای‌دار بودن از همین متغیر هم ممکن است
- انگشت‌نگاری مدل: `ProductName = 'HG8120C'` در HTML صفحه ورود + `display version`/`display deviceInfo` در تلنت

## 7. ابزارهای تست ساخته‌شده (در همین پوشه)
- `wapcli.py` — کلاینت تلنت مینیمال (پاسخ IAC، لاگین، اجرای فایل دستورات، لاگ خام در telnet_session.log)
- `tftpsrv.py` — سرور TFTP دریافت (برای کشیدن فایل از مودم)
- `recv.py` — گیرنده TCP ساده (جایگزین nc)
- خروجی‌ها: `pulled_ct.xml` (درخت کامل رمزگشایی‌شده)، `pulled_hw_ctree_orig.xml.gz` (پشتیبان اصلی)، probe*.txt (لاگ‌ها)

## 8. باز و بسته‌های تحقیق
- باز: الگوریتم دقیق هش PassMode=2 (sha256+salt) برای ساخت کاربر بدون ریبوت‌های مکرر
- باز: رفتار مقادیر متنی ساده در فیلدهای `$2` (رمز PPP/ACS) — با ACS واقعی تست شود
- باز: گرامر کامل `Bbspcmd` (اگر روزی خواستیم WAN را بدون ریبوت زنده تغییر دهیم)
- بسته: روش نوشتن کانفیگ (بند ۴)، دسترسی‌ها (بند ۲)، نقشه درخت (بند ۵)
