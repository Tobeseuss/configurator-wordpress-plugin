# Release v0.16.6 — فیکس credentials خالی WAN اینترنت (ppp_user/ppp_pass در مسیر وب) + فیکس ارتقای نسخهٔ پلاگین

**تاریخ:** ۲۰۲۶-۱۰-۱۳ · **Task 30** · گزارش مالک: «در تنظیمات مربوط به اینترنت چرا username و password وارد نشده است؟ User Name: yaraacs@acs / Password: yaraacs» + «چرا با وجود اعمال تغییرات در پلاگین، ورژن آن را ارتقا نداده‌ای؟»

## اثبات زندهٔ میدانی (HG8245H واقعی 485754435E05255F، V3R016C10S138)

- **قبل از فیکس** (`wan_list.asp`، ۳۱ آرگومان WanPPP): `arg[14]=""` (username خالی) + `arg[15]=d41d8cd98f00b204e9800998ecf8427e` = **md5 رشتهٔ خالی** + `LastConnectionError=ERROR_ISP_TIME_OUT` — دقیقاً همان که مالک دید: WAN اینترنت بدون username/password.
- **بعد از اعمال اپ 0.16.6**: `arg[14]="yaraacs@acs"` + `arg[15]=2f529fa26d53bd5a66541ff2a5686d91` = **دقیقاً md5("yaraacs")** — credentials زنده روی مودم.
- وریفای قطعی: `ok=true` — WAN اینترنت `1_TR069_VOIP_INTERNET_R_VID_800` (TR069_VOIP_INTERNET)، بایندینگ `wan1→LAN1,LAN2,LAN3,LAN4,SSID1`، lanmode 4/4، TR-069 `http://yaraacs.tci.ir:7547`، WiFi، دو پورت POTS.

## ریشه‌ها

۱. **ناهمخوانی کلید در مسیر وب اپ** — `_wan_web_attrs` کلیدهای قدیمی `user`/`pass` را می‌خواند در حالی که کلیدهای canonical پروفایل (seed یارا، ادیتور پلاگین، شیت‌های گروهی و مسیر XML/TFTP در `xmlmod.py`) همیشه `ppp_user`/`ppp_pass` بوده‌اند → `Username`/`Password` هرگز به فرم وب نمی‌رفت. تست‌های قبلی هم به‌اشتباه از `user` استفاده می‌کردند و باگ را نمی‌دیدند.
۲. **هدر پلاگین جا مانده بود** — `configrator.php` هدر `Version: 0.16.3` داشت (وردپرس همان را در فهرست افزونه‌ها نشان می‌دهد) در حالی که `CONFIGRATOR_VERSION` و readme در 0.16.5 بودند؛ bump هدر در v0.16.4 فراموش شده و تا 0.16.5 کشیده شده بود.

## فیکس‌ها

### اپ دسکتاپ 0.16.6
- `_wan_web_attrs`: خواندن **`ppp_user`/`ppp_pass`** (با fallback به `user`/`pass`) → `y.Username`/`y.Password` **خام و بدون هش** (فرمت واقعی فرم مودم: `FillUserForm` در `wan_control.html`).
- `read_wan_list`: استخراج `username` (arg[14]، کالیبره‌شده با نوشتن میدانی) و `last_err` (arg[4]) از WanPPP.
- **وریفای قطعی credentials**: username زندهٔ مودم با `ppp_user` پروفایل مقایسه می‌شود؛ خالی/متفاوت = شکست صریح — WAN بی‌credentials دیگر هرگز «موفق» اعلام نمی‌شود. `LastConnectionError` به‌عنوان یادداشت در گزارش ثبت می‌شود.
- گزارش وریفای حالا `username`/`last_err` هر WAN را هم به اپراتور نشان می‌دهد.
- چیدمان WanPPP (اثبات میدانی، ۳۱ آرگومان): `[4]`=LastConnectionError، `[5]`=Name، `[9]`=Mode، `[14]`=UserName، `[15]`=md5(Password)، `[17]`=VLAN، `[20]`=ServiceList.

### پلاگین 0.16.6
- فیکس هدر نسخه: `Version: 0.16.3` → **0.16.6** (هدر/ثابت/readme هم‌خوان).
- changelog در readme.txt.

## تست‌ها
- core **484/484** (بخش ۳۰ — ۹ چک جدید: نگاشت canonical، fallback قدیمی، «بدون credentials چیزی پست نمی‌شود»، پارسر خط واقعی WanPPP (حالت سالم + حالت بی‌credentials)، وریفای username خالی → fail، وریفای username درست → ok + ثبت last_err، ارتقای انتظارات نسخه)؛ agent 73/73؛ php -l سبز.

## دانستهٔ ماندگار
- فرم وب مودم credentials را **plaintext** می‌پذیرد (بدون md5 روی سیم)؛ خود مودم در خواندن لیست، md5(password) را نمایش می‌دهد — این جفت ابزار اثبات میدانی ما بود.
- `OnEditApply` خود مودم همان `set.cgi?y=<domain>&z=<domain>.X_HW_LANBIND` است و `FillUserForm` روی هر دو مسیر add/edit اجرا می‌شود — پس edit هم credentials را می‌پذیرد (اثبات میدانی: نوشته شد و ماندگار شد).
- `ERROR_ISP_TIME_OUT` با credentials درست = وضعیت نشست در سمت ISP/خط (فعال‌سازی حساب روی خط) — خارج از کنترل اپ؛ وریفای اپ فقط ثبتش می‌کند.

## ارتقا
- اپ: دیپلوی‌شده روی PC (0.16.6 — `DEPLOYED 0.16.6 yaraacs@acs yaraacs`).
- پلاگین: نصب `configrator-v0.16.6.zip` روی tpptc.ir — این‌بار وردپرس نسخهٔ 0.16.6 را درست نشان می‌دهد.
