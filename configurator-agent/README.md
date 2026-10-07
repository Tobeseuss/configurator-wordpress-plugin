# cfg-agent — پل توسعه Configrator

برنامه‌ای پایتونی (فقط کتابخانه استاندارد — **بدون pip install**) که در زمان توسعه، روی سیستمِ متصل به مودم فیبر نوری اجرا می‌شود و به توسعه‌دهنده اجازه می‌دهد از راه دور — از طریق **پلاگین Configrator روی سایت خودتان** یا (legacy) گیت‌هاب — روی سیستم و مودم واقعی «تست» اجرا کند.

```
پنل پلاگین (کلید پل) ──کد اتصال──▶ cfg-agent روی سیستم شما ──▶ مودم (تلنت/HTTP/TFTP)
        ▲                                    │
        └──── صف فرمان/نتیجه (REST پلاگین) ──┘
```

- **ترنسپورت http (اصلی از v0.8.0):** صف فرمان روی REST پلاگین سایت خودتان (`/wp-json/configrator-api/v1/agent/*`) با **کد اتصال پل** که از پنل **Configrator → پل توسعه** می‌گیرید (`<آدرس سایت>/wp-json/configrator-api/v1#cfgb_...`). این کلید مستقل از کلید لایسنس است و از پنل قابل لغو/بازتولید است. اگر هاست چالش آنتی‌بات داشته باشد (مثل freedev.app)، ایجنت همانند برنامه دسکتاپ آن را خودکار حل می‌کند.
- **SSL خراب/سلف‌ساین؟ (از v0.8.1) نیازی به تنظیم نیست:** اگر گواهی SSL هاست معتبر نباشد، ایجنت خودکار به TLS بدون اعتبارسنجی گواهی و اگر HTTPS کلاً کار نکند به HTTP ساده سوییچ می‌کند (در لاگ با ⚠ ثبت می‌شود). پرچم `insecure` در `agent.json` همچنان حالت اجباری پلهٔ ۲ است. برای امنیت کامل گواهی معتبر (مثل Let's Encrypt) نصب کنید — سوییچ خودکار بعد از آن به پلهٔ امن برمی‌گردد.
- **ترنسپورت github (legacy):** صف فرمان، کامنت‌های یک issue خصوصی در ریپوی `configurator-wordpress-plugin` است. فرمان‌ها با `!job {json}` و نتایج با `!result {json}`. فقط برای زمانی که سایت در دسترس نیست ولی گیت‌هاب هست.
- **زبان ایجنت کاملاً انگلیسی است** (از v0.7.1؛ از v0.8.3 شامل متن‌های issue صف گیت‌هاب و release artifacts و همهٔ کامنت‌های کد) — مستندات همین فایل فارسی می‌ماند.

## ۱) پیش‌نیازها

- Python **3.8 به بالا** (ویندوز: از python.org نصب کنید و تیک «Add to PATH» را بزنید)
- دسترسی شبکه به مودم (پیش‌فرض هوآوی: `192.168.100.1`)
- **ترنسپورت http:** پلاگین Configrator نصب روی سایت (مسیرهای agent از 0.7.0 موجودند؛ کلید اختصاصی پل + روت وضعیت از 0.8.0) — کلید را از پنل «پل توسعه» بگیرید.
- **ترنسپورت github:** یک توکن گیت‌هاب با دسترسی Issues + Contents روی همین ریپو.

## ۲) گرفتن کلید پل (ترنسپورت http — توصیه‌شده)

1. وردپرس → **Configrator → پل توسعه** → دکمهٔ **«ساخت کلید پل»** (اگر کلید هست، همان‌جا نمایش داده می‌شود).
2. **کپی کد اتصال** (`<آدرس سایت>/wp-json/configrator-api/v1#cfgb_...`) — این همان چیزی است که در ویزارد ایجنت پیست می‌کنید.
3. هر وقت خواستید کلید را باطل کنید: «لغو کلید» یا «بازتولید کلید» در همان صفحه (بعد از بازتولید باید کد را در ایجنت هم به‌روز کنید).

> کلید پل فقط در `agent.json` **روی سیستم خودتان** ذخیره می‌شود و هرگز به گیت پوش نمی‌شود (در `.gitignore` است).

## ۳) راه‌اندازی (ویندوز)

```
unzip configurator-agent-v*.zip
cd configurator-agent
python cfg_agent.py
```

بار اول ویزارد **انگلیسی** اجرا می‌شود: اول Transport (پیش‌فرض **http** — فقط Enter بزنید)، بعد کد اتصال پل را پیست می‌کنید، سپس IP مودم و کاربر/رمز تلنت؛ `agent.json` ساخته می‌شود و بلافاصله وارد حلقه اجرا می‌شوید (در شروع، پروب اتصال به پل می‌گیرد و «plugin bridge OK» چاپ می‌شود). بعد از آن فقط:

```
python cfg_agent.py              # اجرا با تنظیمات ذخیره‌شده
python cfg_agent.py --setup      # تغییر تنظیمات (ویزارد دوباره اجرا می‌شود)
python cfg_agent.py --transport http   # override یک‌بارهٔ ترنسپورت برای همین اجرا
python cfg_agent.py --status     # آیا ایجنت در حال اجراست؟ (از agent_runtime.json)
python cfg_agent.py --once       # فقط یک چرخه poll و خروج (برای تست)
```

- **پنجره کنسول را باز نگه دارید** — ایجنت همان‌جا در حال اجراست؛ عنوان پنجره در ویندوز به «cfg-agent RUNNING - keep this window open» تغییر می‌کند.
- اگر خطایی رخ دهد، پنجره **بسته نمی‌شود**: متن خطا چاپ می‌شود و با «Press Enter to close this window...» منتظر می‌ماند تا بتوانید آن را بخوانید؛ جزئیات کامل در `agent.log`.
- برای اطمینان از زنده‌بودن (مثلاً بعد از بستن/بازکردن لپ‌تاپ): `python cfg_agent.py --status` — «RUNNING (healthy)» یا «NOT RUNNING (stale)» می‌گوید (از فایل `agent_runtime.json` که ایجنت در هر چرخه به‌روز می‌کند).
- خروج: **Ctrl+C**. همه پیام‌ها در `agent.log` هم ثبت می‌شوند.

### تنظیمات `agent.json` (نمونه کامل: `config.example.json`)

| کلید | توضیح | پیش‌فرض |
|------|-------|---------|
| `transport` | `github` یا `http` | `github` |
| `github.repo` / `github.token` | ریپوی صف و توکن | ریپوی پروژه / — |
| `http.connection_code` | کد اتصال `api_base#key` از پنل Configrator | — |
| `modem.host` | IP مودم | `192.168.100.1` |
| `modem.telnet_port/user/pass` | تلنت مودم | `23` / `root` / `admin` |
| `modem.su_pass` | رمز su برای شل BusyBox (خالی = بدون رمز) | — |
| `allow_shell` | اجازه اجرای فرمان shell از راه دور | `true` |
| `allow_outside_paths` | اجازهٔ دسترسی فایل به مسیرهای مطلق (بیرون workdir) | `true` |
| `app_dir` | پوشهٔ برنامهٔ Configurator (برای job `cfg.test`) | — |
| `poll_interval` | فاصله poll (ثانیه) | `5` |
| `workdir` | ریشه امن برای file.* | `work` |

> ⚠ **هشدار امنیتی:** با `allow_shell=true` هر دارنده توکن می‌تواند روی این سیستم فرمان shell اجرا کند. ایجنت را فقط در جلسات توسعه و با آگاهی کامل اجرا کنید؛ تمام فرمان‌ها در `agent.log` ثبت می‌شوند. برای محدود کردن، `allow_shell` را `false` کنید.

## ۴) چه کارهایی از راه دور قابل انجام است؟

| نوع job | کار | پارامترهای مهم |
|---------|-----|----------------|
| `sys.info` | مشخصات سیستم + IPهای LAN + گیت‌وی | — |
| `sys.env` | محیط/PATH/دسکتاپ/مسیر پایتون + فلگ‌های امنیتی | — |
| `net.discover` | جستجوی مودم/دستگاه‌ها در شبکه | `hosts[]`, `cidr`, `ports[]` |
| `tcp.check` | تست باز بودن یک پورت | `host`, `port` |
| `ping` | پینگ (فرمان سیستمی) | `host`, `count` |
| `telnet.run` | ورود تلنت مودم و اجرای چند دستور | `commands[]`, `enter_shell`, `su` |
| `http.request` | درخواست HTTP به رابط وب مودم (Basic/Digest) | `url`/`path`, `method`, `auth` |
| `shell.run` | فرمان shell روی سیستم شما | `argv[]` یا `cmd` |
| `py.exec` | اجرای کد/فایل پایتون با مفسر ایجنت (راندن کد اپ) | `code` یا `file`+`args`, `cwd`, `timeout` |
| `proc.list` / `proc.kill` | فهرست/بستن پروسه‌ها | `filter`/`pid` |
| `file.read/write/list/delete` | فایل‌ها — داخل workdir یا هر مسیر مطلق با `allow_outside_paths` | `path` |
| `file.zipdir` | zip کل یک پوشه برای pull یکجا | `path`, `zip_name`, `max_file_mb` |
| `screen.shot` | اسکرین‌شات دسکتاپ (JPEG b64) | — |
| `cfg.test` | تست اپ کانفیگوراتور: import cfglib از `app_dir` + تشخیص اتصال + sync | `app_dir`, `do_sync`, `connection_code` |
| `tftp.recv` | مودم فایل را push می‌کند (بکاپ hw_ctree.xml) | `port`, `seconds`, `filename` |
| `tftp.send` | مودم فایل را pull می‌کند (restore) | `port`, `seconds`, `filename` |
| `log.tail` | آخرین خطوط لاگ ایجنت | `lines` |
| `sleep` | مکث بین مراحل | `seconds` |

## ۵) راه‌اندازی سمت توسعه‌دهنده (اپراتور)

در سندباکس توسعه، ابزار `scripts/cfgctl.py` فرمان می‌فرستد و نتیجه می‌خواند:

```bash
python scripts/cfgctl.py status                # ایجنت آنلاین است؟
python scripts/cfgctl.py new sys.info --wait 60
python scripts/cfgctl.py new telnet.run --params '{"commands":["display board","display version"]}' --wait 90
python scripts/cfgctl.py new tftp.recv --params '{"port":1069,"seconds":60,"filename":"backup/hw_ctree.xml"}' --wait 120
python scripts/cfgctl.py jobs --last 10 --show
```

(اگر خودتان با دست داخل GitHub هم می‌خواهید فرمان بفرستید: کامنت جدید در issue صف با بدنه‌ی `!job {"id":"test1","type":"sys.info","params":{},"timeout":60}`)

## ۶) عیب‌یابی

- **پنجره بعد از وارد کردن تنظیمات بسته شد (نسخه‌های قدیمی):** از v0.7.1 پنجره روی خطا باز می‌ماند و پیام خطا واضح انگلیسی است. اگر تنظیمات اشتباه ذخیره شده: `python cfg_agent.py --setup` و دوباره.
- **نمی‌دانم ایجنت در حال اجراست یا نه:** `python cfg_agent.py --status` (زنده‌بودن از فایل `agent_runtime.json`)؛ یا عنوان پنجره/محتوای `agent.log` را ببینید.
- **هیچ فرمانی اجرا نمی‌شود:** issue صف (`[cfg-agent] queue`) را باز نگه دارید؛ ایجنت فقط کامنت‌های تازه را اجرا می‌کند و محل رسیدن (`last_comment_id`) را در `agent_state.json` نگه می‌دارد.
- **توکن نامعتبر:** پیام `token check failed` یا `ERROR: ...` در شروع → توکن/دسترسی‌های Issues را دوباره چک کنید؛ با `--setup` توکن جدید بدهید.
- **تلنت وصل نمی‌شود:** IP/پورت مودم و فایروال ویندوز؛ تست سریع: `python cfgctl.py new tcp.check --params '{"host":"192.168.100.1","port":23}'` از سمت اپراتور.
- **پینگ خطای دسترسی:** در ویندوز عادی نیست؛ در لینوکس بدون cap_net_raw طبیعی است.
- **پشت پروکسی/فایروال شرکتی:** فقط خروجی HTTPS به `api.github.com` لازم است (ترنسپورت github) یا HTTPS به سایت پلاگین (ترنسپورت http).
- **ترنسپورت http و چالش هاست:** اگر سایت روی هاست رایگان با صفحه `__test` است، ایجنت خودکار حل می‌کند (پیام `antibot: __test challenge solved` در لاگ). اگر باز هم شکست خورد، سایت را یک‌بار در مرورگر باز کنید و ایجنت را دوباره اجرا کنید.

## ۷) تست‌ها و توسعه

```
python cfg_agent.py --selftest          # سلامت هندلرها + وکتور AES ضدچالش
python tests/test_agent.py              # ۳۳ چک (تلنت/TFTP جعلی، صف‌ها، امنیت مسیر)
```
