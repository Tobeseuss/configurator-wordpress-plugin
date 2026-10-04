# Configurator — برنامه دسکتاپ (پایتون، بدون وابستگی)

برنامه‌ای برای تکنسین‌ها: کلید API خودش را یک‌بار وارد می‌کند، دیتابیس مدل‌ها/پروفایل‌ها را از سایت می‌گیرد و سپس **کاملاً آفلاین** روی شبکه محلی، مودم متصل به همان دستگاه را پیکربندی می‌کند.

> 📱 نقشه نسخه اندروید و قرارداد کامل API: [`project.md`](project.md) (اصل اساسی ۶ — با هر تغییر به‌روز شود)

## اجرا

```bash
python configurator.py
```

فقط پایتون ۳.۸+ لازم است (GUI با Tkinter — بدون pip install).

- **اولین اجرا:** آدرس سایت + کلید API (از پنل وردپرس «کاربران و کلیدهای API») — ذخیره می‌شود و دوباره پرسیده نمی‌شود.
- **بروزرسانی:** دکمه «بروزرسانی از سرور» → مدل‌ها + پروفایل‌ها + کتابچه‌ها دانلود و در `~/.configurator/` ذخیره می‌شود.
- **اعمال تنظیمات:** آدرس مودم → «تست اتصال» → «شناسایی مودم» → انتخاب پروفایل → «اعمال پروفایل» → لاگ زنده + ریبوت + راستی‌آزمایی.
- تغییر/حذف کلید ذخیره‌شده: منوی ⚙ → «تغییر/حذف کلید ذخیره‌شده» (فایل `credentials.json` حذف می‌شود).

## ساختار

```
configurator.py      GUI (Tkinter) + threading
cfglib/api.py        کلاینت REST (X-Configrator-Key)
cfglib/storage.py    ~/.configurator: credentials.json، db.json، books/، backups/
cfglib/telnet.py     کلاینت تلنت هوآوی (IAC، su/shell، stty -echo)
cfglib/tftp.py       سرور TFTP درون-پردازش (WRQ/RRQ)
cfglib/xmlmod.py     ویرایش درخت کانفیگ (hw_ctree.xml)
cfglib/engine.py     خط لوله: detect/prepare/flash/verify/restore + recipe_from_profile
cfglib/i18n.py       فارسی/انگلیسی
tests/test_core.py   ۱۸ تست (XML روی کانفیگ واقعی، رِسیپی، mock API، storage)
```

## تست

```bash
python tests/test_core.py
```
