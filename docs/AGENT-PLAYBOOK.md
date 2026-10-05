# پلی‌بوک ایجنت توسعه (cfg-agent) — راهنمای جامع بازتولید

> **هدف این سند:** هر جا — در هر پروژهٔ دیگری — خواستید به هوش مصنوعی (Super Z / Claude / …) دسترسی اجرایی به سیستم واقعی خودتان (PC + مودم + سرور) بدهید، با خواندن همین فایل می‌توانید **همین سیستم را دقیقاً از نو پیاده‌سازی کنید**. این سند هم معماری را توضیح می‌دهد، هم پروتکل را، هم چک‌لیست ساخت از صفر و هم درس‌هایی که فقط با تست زنده یاد گرفتیم.

---

## ۱) مسئله چیست و این سیستم چه می‌کند؟

هوش مصنوعی در سندباکس ابری کار می‌کند و به کامپیوتر شما، مودم شما یا شبکهٔ داخلی‌تان هیچ دسترسی‌ای ندارد. سمت مقابل، کاربر غیرفنی است و نمی‌تواند «لاگ بگیرد» یا «دستور اجرا کند». پل توسعه (Dev Bridge) این شکاف را پر می‌کند:

- یک برنامهٔ پایتون کوچک (ایجنت، فقط stdlib) روی PC کاربر اجرا می‌شود؛
- ایجنت یک **صف کار** را هر چند ثانیه poll می‌کند؛
- هوش مصنوعی (اپراتور) job می‌گذارد (`shell.run`, `telnet.run`, `file.read`, …)؛
- ایجنت اجرا می‌کند و نتیجهٔ JSON برمی‌گرداند؛
- اپراتور نتیجه را می‌خواند و job بعدی را می‌گذارد — چرخهٔ کامل «ببین → فکر کن → اجرا کن» از راه دور.

**نتیجهٔ عملی در همین پروژه:** بدون یک بار دیدار حضوری، مودم واقعی HG8120C کاربر telnet شد، نسخهٔ وای‌فای/فریم‌ورش خوانده شد، برنامهٔ دسکتاپ روی PC خودش تست شد و خود ایجنت هم به‌صورت ریموت آپدیت شد.

---

## ۲) معماری در یک نگاه

```
+--------------------+        !job (JSON)         +----------------------+
|  اپراتور = AI      |  ------------------------> |      صف کار          |
|  (سندباکس/ترمینال) |  <------------------------ |  GitHub Issue  یا    |
|  ابزار: cfgctl.py  |        !result (JSON)      |  REST پلاگین وردپرس  |
+--------------------+        !ack / !status       +----------+-----------+
                                                               |
                                                     poll هر ۵ ثانیه (HTTP، فقط stdlib)
                                                               |
                                                    +----------v-----------+
                                                    |   ایجنت (PC کاربر)   |
                                                    |  cfg_agent.py +      |
                                                    |  agentlib/jobs.py    |
                                                    +----------+-----------+
                                                               |
                          +------------------+----------------+------------------+
                          |                  |                |                  |
                    shell.run/py.exec   telnet.run     http.request        tftp.recv/send
                    proc.list/screen    مودم واقعی     وب/REST مودم        بکاپ/ریستور
                    file.*/cfg.test
```

سه نقش، سه قطعهٔ کد:
1. **ایجنت** (`cfg_agent.py` + `agentlib/`) — سمت کاربر؛ ~۱۵۰۰ خط پایتون خالص، صفر وابستگی.
2. **صف** — یا GitHub Issues (توسعه) یا REST پلاگین (استقرار واقعی).
3. **ابزار اپراتور** (`scripts/cfgctl.py`) — سمت AI؛ همان کار curl + poll را تمیز می‌کند.

---

## ۳) انتخاب ترنسپورت: GitHub Issues یا REST پلاگین؟

| معیار | GitHub Issues (پیشنهاد برای توسعه) | REST پلاگین وردپرس (استقرار) |
|---|---|---|
| زیرساخت لازم | فقط ریپوی خصوصی + توکن | سایت وردپرس زنده |
| اطمینان تحویل | عالی (API گیت‌هاب، 304 رایگان) | به هاست کاربر وابسته (آنتی‌بات/سرعت رایگان) |
| ابری/فیلترینگ | در ایران گاهی کند ولی پایدار | دامنهٔ خودتان |
| نتایج حجیم | آپلود به Release asset (بخش ۵) | محدود به POST سرور |
| ماندگاری تاریخچه | کامل و قابل audit | جدول DB با purge |

**قاعدهٔ انتخاب:** تا وقتی پروژه خصوصی است و توکن PAT هر دو طرف هست، GitHub ساده‌تر و مطمئن‌تر است. REST برای وقتی است که کاربر نباید توکن گیت‌هاب داشته باشد (کاربر نهایی واقعی).

---

## ۴) پروتکل صف (هر دو ترنسپورت یکسان)

کامنت‌های یک Issue (یا رکوردهای جدول) فقط با **پیشوند بدنه** معنا دارند:

| پیشوند | فرستنده | معنا |
|---|---|---|
| `!job {"id":"..","type":"..","params":{..},"timeout":120}` | اپراتور | فرمان اجرا |
| `!ack {"id":"..","type":"..","agent":".."}` | ایجنت | گرفتم، دارم اجرا می‌کنم |
| `!result {"id":"..","ok":true,"data":{..},"error":"","duration_ms":..}` | ایجنت | نتیجهٔ نهایی |
| `!status {"agent":"..","version":"..","host":"..","uptime_s":..}` | ایجنت | هارت‌بیت (همیشه **ویرایش** همان کامنت، نه کامنت جدید) |

قواعد حیاتی (همه از باگ واقعی یاد گرفته شد):

1. **تفکیک با پیشوند بدنه، نه با login.** اپراتور و ایجنت معمولاً یک توکن/کاربر مشترک دارند؛ چک کردن `user.login` کار را می‌بندد.
2. **`last_comment_id` state ایجنت است.** فقط کامنت‌های با id بزرگ‌تر پردازش می‌شوند؛ ETag/If-None-Match برای poll سبک (304 = رایگان).
3. **نصب تازه تاریخچه را اجرا نکند (v0.7.3).** اگر `last_comment_id == 0` بود، اولین poll باید تا آخرین کامنتِ موجود پرش کند و چیزی اجرا نکند — وگرنه ۳۰ کامنت تاریخی دوباره اجرا می‌شود (اتفاق واقعی: ایجنت دسکتاپ jobهای e2e قدیمی را دوباره زد).
4. **کامنت GitHub ~۶۳هزار کاراکتر سقف است.** نتیجهٔ بزرگ‌تر → آپلود به Release asset با تگ `agent-artifacts` (prerelease رولینگ) + کامنت خلاصه با لینک.
5. **ترتیب ack → اجرا → result.** اپراتور با `!ack` می‌فهمد ایجنت زنده است و job در حال اجراست.
6. هر job `timeout` دارد؛ ایجنت در thread جدا اجرا می‌کند و اگر thread قفل شد، timeout گزارش می‌شود ولی thread پشت‌صحنه ادامه می‌دهد (فایل‌های نیمه‌کاره از بین نمی‌روند).

---

## ۵) کاتالوگ کامل هندلرها (v0.7.3 — ۲۲ عدد)

### سیستم
| job | کار | نکته |
|---|---|---|
| `sys.info` | پلتفرم، IPهای هر اینترفیس، گیت‌وی پیش‌فرض، فهرست هندلرها | اولین job هر نشست برای سلامت پل |
| `sys.env` | PATH، USERPROFILE، Desktop، مسیر python.exe، فلگ‌های امنیتی | برای پیدا کردن اپ/ابزارها |
| `proc.list` | tasklist/ps با filter | پیدا کردن PID ایجنت/اپ |
| `proc.kill` | taskkill /PID | اجبار: allow_shell؛ خودِ ایجنت رد می‌شود |

### شبکه
| job | کار |
|---|---|
| `tcp.check` | پورت خاص باز است؟ (ms زمان) |
| `ping` | ping سیستم‌عامل با count محدود |
| `net.discover` | اسکن CIDR/hosts روی پورت‌های مودمی (23,80,443,7547,1069) |

### مودم
| job | کار |
|---|---|
| `telnet.run` | لاگین تلنت + دنبالهٔ دستورات (+ su/shell)؛ خروجی دستور به دستور |
| `http.request` | GET/POST به وب مودم با Basic/Digest + max_bytes + insecure TLS |
| `tftp.recv` / `tftp.send` | بکاپ `hw_ctree.xml` از مودم / ریستور به مودم (RFC1350 retransmit) |

### فایل و شل (دسترسی «بیشتر» — v0.7.3)
| job | کار | گیت |
|---|---|---|
| `file.list` / `file.read` / `file.write` / `file.delete` | CRUD فایل | workdir یا **هر مسیر مطلق** اگر `allow_outside_paths: true` |
| `file.zipdir` | zip کل پوشه (مثلاً پوشهٔ اپ روی دسکتاپ) → یک فایل برای pull | — |
| `shell.run` | دستور sh/cmd با `cmd` یا `argv` (بدون ورودی → خطای ساختارمند، نه کرش) | allow_shell |
| `py.exec` | اجرای کد/فایل پایتون با همان مفسر ایجنت — **درِ اصلی راندن کد cfglib اپ روی PC کاربر** | allow_shell |
| `screen.shot` | اسکرین‌شات دسکتاپ (PowerShell CopyFromScreen) → JPEG b64 | allow_shell |

### اپ کانفیگوراتور
| job | کار |
|---|---|
| `cfg.test` | import مستقیم `cfglib` اپ از `app_dir` + تشخیص گام‌به‌گام (parse→DNS→TLS→HTTP/چالش→auth) + sync اختیاری؛ کد اتصال از پارامتر یا `~/.configurator/credentials.json` خود اپ |
| `log.tail` | انتهای agent.log |

### نمونه‌های واقعی
```json
!job {"id":"m1","type":"telnet.run","params":{"host":"192.168.100.1","commands":["display version"]},"timeout":60}
!job {"id":"m2","type":"shell.run","params":{"cmd":"dir C:\\Users\\Admin\\Desktop\\configurator-app"},"timeout":30}
!job {"id":"m3","type":"py.exec","params":{"code":"import sys; sys.path.insert(0,r'C:\\Users\\Admin\\Desktop\\configurator-app'); import cfglib; print(cfglib.__version__)"},"timeout":60}
!job {"id":"m4","type":"cfg.test","params":{"app_dir":"C:\\Users\\Admin\\Desktop\\configurator-app","do_sync":true},"timeout":120}
```

---

## ۶) مدل امنیتی — صادق و ساده

این پل **ابزار توسعه است، نه محصول امنیتی**. مدلش این است:

1. **یک توکن = یک اپراتور.** هرکس توکن fine-grained ریپو (Issues + Contents) را دارد، اپراتور است. کاربر توکن را می‌سازد و در `agent.json` می‌گذارد؛ AI همان توکن را در سندباکس دارد؛ فیلترها فقط با پیشوند بدنه‌اند.
2. **دو کلید صریح در `agent.json`:**
   - `allow_shell: true` → gate برای `shell.run`، `py.exec`، `proc.kill`، `screen.shot`؛
   - `allow_outside_paths: true` → اجازهٔ مسیر مطلق برای file.* (وگرنه فقط workdir).
   پیش‌فرض هر دو true است چون هدف پل، دسترسی کامل توسعه است؛ در استقرار حساس false بگذارید.
3. **ایجنت از خودش محافظت می‌کند:** `proc.kill` روی pid خودش/والدش رد می‌شود؛ `state/runtime/log` هرگز داخل zip نمی‌روند؛ توکن فقط در `agent.json` محلی.
4. **ریپو باید خصوصی بماند** — تاریخچهٔ job/result حاوی توپولوژی شبکه و خروجی دستورات است.
5. توکن را fine-grained بدهید نه classic؛ فقط Issues + Contents؛ قابل چرخش (revoke) هر وقت خواستید.

---

## ۷) راه‌اندازی از صفر — چک‌لیست بازتولید در پروژهٔ جدید

**قدم ۱ — ریپو خصوصی بسازید** و توکن fine-grained (Issues+Contents) بسازید. توکن را هم به AI بدهید (در سندباکس ذخیره می‌کند) هم نگه دارید برای ایجنت.

**قدم ۲ — ایجنت (کپی از این ریپو، پوشهٔ `configurator-agent/`):**
- `agentlib/ghqueue.py` — ترنسپورت GitHub (ETag، state، artifact)؛
- `agentlib/httpqueue.py` — ترنسپورت REST (اگر خواستید) + `parse_connection_code`؛
- `agentlib/jobs.py` — هندلرها (هر کدام را لازم داشتید نگه دارید؛ `Ctx.safe_path` و `JobError` و `truncate_result` را حتماً ببرید)؛
- `agentlib/telnet.py` / `tftp.py` — فقط برای مودم؛
- `cfg_agent.py` — حلقهٔ poll + ویزارد + `--status` + `--selftest`.

**قدم ۳ — ابزار اپراتور:** `scripts/cfgctl.py` را ببرید؛ فقط `REPO` و مسیر توکن را عوض کنید.

**قدم ۴ — تست محلی:** `python cfg_agent.py --selftest` و `python tests/test_agent.py` — هر دو باید سبز باشند (۴۹ چک در نسخهٔ 0.7.3).

**قدم ۵ — سمت کاربر:** zip را از Releases بگیرد، `python cfg_agent.py` بزند، ویزارد ۴ سؤال می‌پرسد (ترنسپورت، توکن، مودم، پوشهٔ اپ) و پنجره باید باز بماند (بنر RUNNING).

**قدم ۶ — سلامت پل:** از سندباکس: `python scripts/cfgctl.py status` → باید `!status` تازه ببیند؛ بعد `cfgctl.py new --type sys.info --wait 30`.

**قدم ۷ — در session جدید به AI فقط همین را بگویید:**
> «پل توسعه فعال است: ریپوی X، توکن در مسیر Y، ابزار scripts/cfgctl.py. با docs/AGENT-PLAYBOOK.md صفحه ۴ (پروتکل) و صفحه ۵ (کاتالوگ) کار کن — اول status، بعد jobهایت را با --wait بزن.»

همین. بقیه‌اش فرایند خودکارِ «job بگذار → نتیجه بخوان → job بعدی» است.

---

## ۸) آپدیت ریموت ایجنت (خودِ پل خودش را ارتقا می‌دهد)

وقتی نسخهٔ جدید ایجنت منتشر شد، لازم نیست از کاربر بخواهید دستی نصب کند — با پلِ فعال:

1. `shell.run` روی PC کاربر: دانلود `configurator-agent-vX.zip` از Releases با هدر توکن (`Invoke-WebRequest -Headers @{Authorization="Bearer <PAT>"}`) و بازکردن کنار پوشهٔ فعلی؛
2. خواندن `agent_runtime.json` → PID ایجنت فعلی → `proc.kill` همان PID؛
3. کپی `agent.json` قدیم به پوشهٔ جدید؛ اجرای جدید با `Start-Process python cfg_agent.py`؛
4. `cfgctl.py status` تا دیدن `!status` با نسخهٔ جدید (≤۶۰ ثانیه)؛
5. حالا jobهای نسخهٔ جدید (هندلرهای تازه) قابل اجرا هستند.

این چرخه در همین پروژه روی PC واقعی کاربر اجرا و تأیید شد — پل حتی برای ارتقای خودش به کار می‌رود.

---

## ۹) درس‌های آموخته (باگ‌های واقعی — در پروژهٔ جدید تکرار نکنید)

1. **Replay تاریخچه در نصب تازه** — باگ v0.7.2: ایجنت تازه `last_comment_id=0` داشت و ۵ job قدیمی را دوباره زد. راه‌حل v0.7.3: پرش اولین poll.
2. **`shell.run` با کلید اشتباه (`command` به‌جای `cmd`)** → `TypeError: 'NoneType' object is not iterable` به‌جای پیام تمیز. قانون: هر هندلر ورودی ناقص را با `JobError` فارسی/انگلیسی واضح رد کند، هرگز کرش خام.
3. **سقف کامنت ۶۳KB** — خروجی بزرگ باید برود artifact، نه کامنت؛ `truncate_result` هم خط دفاع دوم.
4. **ETag فقط برای poll** — اگر GETهای «وجود/نبود» هم conditional شوند، 304 با 404 اشتباه گرفته می‌شود و issue تکراری ساخته می‌شود.
5. **sanitize_key وردپرس نقطهٔ job type را حذف می‌کرد** (`shell.run` → `shellrun`) — کلید جدول را قبل از sanitize ایمن کنید.
6. **TFTP واقعی retransmit می‌خواهد** (RFC1350) — روی شبکهٔ واقعی UDP گم می‌شود؛ بدون retransmit بکاپ نیمه‌کاره می‌ماند.
7. **آنتی‌بات هاست رایگان** — پاسخ HTML چالش به‌جای JSON؛ برنامه/ایجنت باید چالش را حل کند یا پیام خوانا بدهد (ماژول `antibot.py`، AES-128-CBC خالص پایتون).
8. **پنجرهٔ کنسول ویندوز** — کاربر دابل‌کلیک می‌کند؛ روی خطا `input()` pause بگذارید وگرنه پنجره می‌بندد و «ایجنت بی‌صدا مُرد» گزارش می‌شود. `--status` با `agent_runtime.json` هم راه تشخیص زنده‌بودن است.
9. **job timeout در thread** — `thread.join(timeout+15)`؛ timeout را به اپراتور گزارش کنید ولی thread را نکشید (kill امن thread در پایتون وجود ندارد).
10. **Windows path** — همیشه `os.sep` و `realpath`؛ اسلش‌ها را نرمال کنید؛ در py.exec همیشه `PYTHONIOENCODING=utf-8` بگذارید (پیش‌فرض cp1256/cp850 متن فارسی را می‌سوزاند).

---

## ۱۰) نقشهٔ فایل‌ها (این ریپو)

```
configurator-agent/
├── cfg_agent.py            # حلقه، ویزارد، banner، --status/--selftest/--once
├── agentlib/
│   ├── __init__.py         # AGENT_VERSION
│   ├── jobs.py             # ۲۲ هندلر + Ctx + safe_path + truncate
│   ├── ghqueue.py          # ترنسپورت GitHub (state/ETag/artifact/skip-history)
│   ├── httpqueue.py        # ترنسپورت REST پلاگین + parse_connection_code
│   ├── antibot.py          # حل‌کنندهٔ چالش هاست رایگان
│   ├── telnet.py / tftp.py # مودم (بازاستفاده از cfglib اپ)
├── tests/test_agent.py     # ۴۹ چک — شامل mock مودم و mock وردپرس
├── config.example.json     # قالب agent.json با توضیح فیلدها
└── README.md               # راهنمای فارسی کاربر

scripts/cfgctl.py           # ابزار اپراتور (status/new/tail/results/say)
docs/AGENT-PLAYBOOK.md      # همین سند
```

## ۱۱) وضعیت پل در همین پروژه (لحظهٔ نوشتن این سند)

- ریپو: `Tobeseuss/configurator-wordpress-plugin`، issue صف: **#4**، اپراتور و ایجنت: یک توکن.
- ایجنت کاربر: `DESKTOP-ENF56CA` (Windows 11، Python 3.14.7)، پوشهٔ `C:\Users\Admin\Desktop\configurator-agent`، از v0.7.3 با `allow_outside_paths` و `app_dir`.
- مودم واقعی: **HG8120C** در 192.168.100.1 (telnet root) — فریم‌ور V3R018C10S100.
- اپ دسکتاپ کاربر: `C:\Users\Admin\Desktop\configurator-app` + credentials ذخیره‌شده در `~/.configurator`.
- بعد از هر نشست توسعه، worklog ریپو و همین سند (بخش ۱۱) به‌روز شود.
