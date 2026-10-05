# Release Notes — v0.7.0 «پل توسعه» (Dev Bridge)

تاریخ: 2026-10-05 | اصل ۹ پروژه

## خلاصه

در این نسخه شکاف «تست روی مودم واقعی» بسته شد: ایجنت پایتونی **cfg-agent** روی سیستمِ متصل به مودم اجرا می‌شود و توسعه‌دهنده از راه دور — از طریق صف فرمان GitHub (ریپوی خصوصی) یا REST پلاگین — تلنت/HTTP/TFTP/shell/file را روی سیستم و مودم واقعی اجرا و نتیجه می‌گیرد. هدف نهایی: راستی‌آزمایی میدانی تنظیمات یارا، بکاپ/بازیابی و درایورهای مدل‌های جدید بدون رفت‌وآمد.

## پلاگین (0.6.0 → 0.7.0)

- **جدول `configrator_agent_jobs`**: صف فرمان با وضعیت pending/claimed/done/failed، رها کردن خودکار ادعاهای مرده (TTL ۱۵ دقیقه)، purge کارهای ۷ روزه در نگهداری روزانه.
- **REST جدید** (namespace `configrator-api/v1`؛ احراز با `X-Configrator-Key`):
  - `POST /agent/poll` — دریافت و قفل کارهای در انتظار (برای ایجنت)
  - `POST /agent/results` — ارسال دسته‌ای نتایج
  - `POST|GET /agent/heartbeat` — ثبت حضور ایجنت (کارت وضعیت در پنل)
  - `POST /agent/jobs` و `GET /agent/jobs[/{id}]` — درج/فهرست/جزئیات کار
- **صفحه «پل توسعه» در پنل Configrator**: آخرین حضور ایجنت + جدول ۳۰ کار اخیر با نتیجه.
- **مهاجرت خودکار دیتابیس** با چک `configrator_db_version` — بدون نیاز به غیرفعال/فعال کردن پلاگین.
- رفع باگ: `sanitize_key` نقطهٔ نوع کار (`shell.run`) را حذف می‌کرد.

## ایجنت cfg-agent (جدید — `configurator-agent/`)

- **فقط کتابخانه استاندارد پایتون ۳.۸+** — بدون pip install؛ روی ویندوز/لینوکس/مک اجرا می‌شود.
- **۱۵ نوع کار**: `sys.info`, `net.discover`, `tcp.check`, `ping`, `telnet.run` (لاگین IAC + su/shell + چند دستور), `http.request` (Basic/Digest + باینری b64), `shell.run` (دروازه `allow_shell`), `file.read/write/list/delete` (محدود به workdir), `tftp.recv/send` (بکاپ/بازیابی hw_ctree.xml), `log.tail`, `sleep`.
- **دو ترنسپورت**: GitHub Issues (پیش‌فرض؛ `!job`/`!result`/`!ack`/`!status`؛ ETag شرطی؛ خروجی حجیم → asset در release `agent-artifacts`) و REST پلاگین (کد اتصال `api_base#key`).
- **امنیت**: ایجنت فقط با اجرای صریح کاربر فعال است؛ توکن fine-grained فقط در `agent.json` محلی؛ همه فرمان‌ها لاگ می‌شوند؛ `file.*` قفل روی workdir.
- ویزارد ساخت تنظیمات بار اول + `--once` + `--selftest`؛ راهنمای کامل: `configurator-agent/README.md`.

## برنامه Configurator (اصل ۸)

- رفع باگ TFTP حالت send/restore (RRQ هندل نمی‌شد) — مشترک با ایجنت؛ رفتارهای دیگر بدون تغییر؛ تست‌ها ۵۶/۵۶.

## تست

- `tests/test_agent.py`: **۳۳/۳۳** — تلنت در برابر سرور جعلی هوآوی‌مانند (IAC/لاگین/پرامپت)، چرخه کامل TFTP WRQ و RRQ چندبلاکی، امنیت مسیر و shell gate، Basic auth، صف HTTP با سرور جعلی، تجزیه صف GitHub با توکن مشترک و idempotency، کد اتصال، کوتاه‌سازی نتیجه.
- هارنس PHP ۵۷/۵۸ (فقط fail شناخته‌شده تلنت زنده بدون مودم).
- **e2e زنده دو کاناله**: http روی `localhost:8080` (enqueue → اجرا → result=done) و github روی ریپوی واقعی (issue #4: `!job` → `!ack` → `!result` کامل؛ چرخه اپراتور با `cfgctl.py new --wait` زیر ۱۰ ثانیه).

## نصب/به‌روزرسانی

- پلاگین: جایگزینی پوشه `configrator` — مهاجرت خودکار انجام می‌شود.
- ایجنت: `configurator-agent-v0.7.0.zip` را باز کنید و طبق `README.md` توکن بسازید و اجرا کنید.
