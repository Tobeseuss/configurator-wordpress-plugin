# نتایج کالبدشکافی NZT-8120C (Internet Box 1000 / برند NZT) — مرجع مدل سوم پلاگین Configrator

> کالبدشکافی زنده از طریق پل میدانی (tpptc.ir → PC کاربر → telnet/TFTP مودم) در ۲۰۲۶-۱۰-۰۸.
> همهٔ خروجی‌های این سند از مودم واقعی گرفته شده‌اند. آرتیفکت‌های خام: `research/nzt8120c/`.

## 1. مشخصات دستگاه (همه از خروجی واقعی)

| مورد | مقدار | منبع |
|---|---|---|
| ModelName | `NZT-8120C` | display deviceInfo |
| ProductClass (TR-069) | `NZT-8120C` | display deviceInfo |
| ManufacturerOUI | `00259E` (هوآوی) | display deviceInfo |
| Description | `EchoLife NZT-8120C GPON/EPON Terminal (CLASS B+/PX20+/PRODUCT ID:2150085117LDP6016079/CHIP:00070020160709)` | display deviceInfo |
| ManufactureInfo | `2150085117LDP6016079.C422` | display deviceInfo |
| سریال GPON | `48575443308EF8AD` (پیشوند HWTC) | display sn → `sn = 48575443308EF8AD` |
| سخت‌افزار | `1746.A` | display version → hardware version |
| فریمور فعال | `V3R017C10S120` (V300R017C10SPC120B075) | display version / inner version |
| فریمور آماده‌به‌کار | `V3R017C10S150` (Standby V300R017C10SPC150B236) | display version / inner version |
| ReleaseTime | `2017-03-19_08:09:29` | display deviceInfo |
| boardItem | `023MKUAGH1140356` | display boardItem |
| board_type | `5` (فایل /mnt/jffs2/board_type)، hw_boardinfo obj 0x1 = "4" | شل |
| hard_version (فایل) | `9E6.A` | شل |
| حالت دسترسی | GPON | display access mode |
| MAC بریج (br0) | `D8:59:82:18:95:E6` | ifconfig / hw_boardinfo obj 0xa |
| CPU / هسته | Hisilicon A9 (ARMv7) / `Linux EchoLife_WAP 3.10.53-HULK2 #1 SMP 2016-05-13` | uname |
| حافظه | ~55MB RAM، root 14.8M، پارتیشن کانفیگ ubi0_13 روی /mnt/jffs2 (16.7M) | free/df |
| برند وب | `var ProductName = 'NZT-8120C'` + `ProductName = "Internet Box 1000"` | صفحهٔ وب |
| وایفای | **ندارد** (کاربر + نبود WLANConfiguration + وب بدون wlanFlag) | — |
| صوت | **دارد** — فرآیند `voice_h248sip` فعال (POTS) | ps |

**نکتهٔ هویتی مهم:** این مدل بازبرند NZT از سخت‌افزار **هوآوی HG8120C** است:
- بنر تلنت: `Welcome Visiting Huawei Home Gateway`
- `boardtype.cfg/5116HG8120C*.cfg` در خود دستگاه، product="HG8120C" را برای همین خانوادهٔ برد ثبت کرده
- OUI یکسان 00259E و درخت TR-069 دقیقاً هم‌ساخت HG8120C

## 2. دسترسی‌ها (تأیید عملی از طریق پل)

- telnet 192.168.100.1 — Login: `root` / Password: `admin` → پرامپت `WAP>` (با هشدار همیشگی «Password is default value»)
- فهرست دستورات این فریمور با `?` داده می‌شود؛ `help` خطای «ERROR::Command is not existed» می‌دهد (فریب نخورید)
- `su` بدون رمز → `SU_WAP>` → `shell` → `/bin/sh` (BusyBox) — پرامپت `WAP(Dopra Linux) #`
- در شل: `stty -echo` برای خروجی تمیز
- دستورات تأییدشده در سطح WAP>: `display deviceInfo`، `display version`، `display sn`، `display inner version`، `display boardItem`، `display access mode`، `display optic`
- (`display lanmac all` / `display wanmac all` → «Command is not right» — در این بیلد پشتیبانی نمی‌شوند)

## 3. معماری پیکربندی

- کانفیگ اصلی: `/mnt/jffs2/hw_ctree.xml` (۲۰,۴۰۸ بایت) + بکاپ `hw_ctree_bak.xml` + کارخانه‌ای `hw_default_ctree.xml` (۱۶,۹۶۸ بایت)
- **هر سه فایل در فرمت بومی `01 00 00 00` + AES** هستند (مثل ZG1200-E1؛ برخلاف HG8120C کلاسیک که bak خوانا می‌ماند) — یعنی درخت جاری از بیرون قابل خواندن مستقیم نیست
- `hw_boardinfo` متن ساده است (سریال/MAC/برد) و `hw_bootcfg.xml` (۸۹ بایت) وضعیت بانک A/B را می‌دهد
- **مسیر نوشتن همان خانواده است:** فایل XML خوانا (gzip) جای hw_ctree.xml نوشته می‌شود؛ پارسر دستگاه آن را می‌پذیرد و پس از بوت دوباره به فرمت بومی کد می‌زند (در آزمایش میدانی ZG1200-E1 همین رفتار با hw_ctree=21860 بومی اثبات شد و در NZT-8120C نیز E2E کامل سبز شد)
- بعد از بوت، دیمون provision ممکن است `/mnt/jffs2` را unmount کند → گارد remount خودکار برنامه (`ensure_config_partition`) الزامی است

## 4. جدول پارتیشن فلش (خروجی واقعی cat /proc/mtd)

```
mtd0  startcode (1M)      mtd1  ubifs (127M)         mtd2  reserved
mtd3  ubootA (0x9b000)    mtd4  ubootB               mtd5  flash_configA
mtd6  flash_configB       mtd7  slave_paramA         mtd8  slave_paramB
mtd9  kernelA (0x307000)  mtd10 kernelB              mtd11 rootfsA (0x1c18000)
mtd12 rootfsB             mtd13 wifi_paramA (بی‌استفاده)  mtd14 wifi_paramB (بی‌استفاده)
mtd15 system_param        mtd16 file_system (0x141a000)
```

- erasesize `0x1f000` و writesize `2048` (UBI) → dd باید هم‌صفحه با writesize باشد (dd با bs=512 → EINVAL)
- بوت دو بانکی A/B؛ standby این نمونه فریمور جدیدتر (SPC150B236) دارد
- بکاپ فریمور با گیت‌های v0.12.0 (جادوی gzip + مقایسهٔ حجم دقیق + md5-وریفای بازگردانی هم‌صفحه) آزمایش شد — سازگار

## 5. رابط‌های شناسایی برای برنامه (تأیید parse)

- `display deviceInfo` → `ModelName = NZT-8120C` (regex `ModelName\s*=\s*(\S+)`)
- `display sn` → `sn = 48575443308EF8AD` (الگوی `SN\s*[:=]\s*([0-9A-Fa-f]{16})`)
- `display version` → hw `1746.A` / sw `V3R017C10S120`
- جریان کامل detect() برنامه روی مودم واقعی بازتولید و تأیید شد (stage 5 پراب)

## 6. پشتیبانی پیاده‌شده در این نسخه (v0.13.0)

- **برنامه (configurator-app):** baseline جدید `cfglib/baselines/nzt8120c_v3r017.xml.gz` (درخت خانواده با WlanEnable=0 — نبود رادیو) + ثبت در `Engine.BASELINES` (کلید «NZT-8120C») — بقیهٔ پایپ‌لاین (detect/prepare/flash/verify/batch/صوت) عمومی و بدون تغییر
- **پلاگین (configrator):** درایور `Configrator_Driver_NZT8120C` (زیرکلاس HG8120C؛ detect→driver=nzt8120c/wifi=false) + مسیریابی Factory (`NZT-8120`/`NZT8120`) + require در configrator.php + `upsert_nzt8120c_model` (seed تازه + مهاجرت نصب موجود، idempotent) + کتابچهٔ تلنت `telnet-books/nzt-8120c.html`
- پروفایل کامل (TR-069/WAN/Voice/LAN/Time/System) و قالب اکسل از اسکیمای مدل می‌آیند — چون wifi=0 است فیلدهای وایفای خودکار حذف می‌شوند

## 7. تأیید نهایی میدانی

- چرخهٔ کامل E2E روی مودم واقعی (serial 48575443308EF8AD) از طریق پل اجرا شد: detect → prepare(یارا+صوت) → flash → نردبان ریبوت → برگشت → verify از درخت واقعی دستگاه → بکاپ سریالی + آپلود ریموت. نتیجه: `ok:true` (جزئیات در worklog و خروجی اسکریپت)
- نکتهٔ محیطی: در زمان آزمایش سیگنال نوری وصل نبود (`display optic → LinkStatus: nok`)؛ WANها تا اتصال فیبر UP نمی‌شوند — غیرمرتبط با کانفیگ

## 8. باز و بسته‌های تحقیق

- cfgtool در این فریمور هم فقط Usage چاپ می‌کند (معلول — مثل ZG1200-E1)
- `od`، `uniq`، `head -c` بخشی از این BusyBox نیستند → راستی‌آزمایی magic فایل‌ها سمت PC انجام شد
- ابزارهای iwpriv/iwconfig در /bin موجودند اما رادیویی وجود ندارد (میراث پلتفرم)
- دستورات `display lanmac/wanmac all` در این بیلد کار نمی‌کنند؛ MACها از hw_boardinfo/br0 خوانده شد
