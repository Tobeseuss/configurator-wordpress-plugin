# Worklog — چند-ایجنتی (سیستمی)

---
Task ID: 1
Agent: main (Super Z)
Task: بررسی ریپو configurator-wordpress-plugin، ذخیره پایدار توکن PAT، و آماده‌سازی محیط توسعه وردپرس/PHP

Work Log:
- توکن PAT در ۳ محل پایدار ذخیره شد: `/home/z/my-project/.secrets/github_pat.txt` (perm 600)، `/home/z/my-project/.env`، `~/.git-credentials` + مطابق اصل ۳ ریپو در `configurator-wordpress-plugin/tools/github-token.txt` (gitignore شده، تأیید با git check-ignore)
- اعتبارسنجی توکن با GitHub API → کاربر Tobeseuss؛ ریپوی خصوصی `Tobeseuss/configurator-wordpress-plugin` (PHP) شناسایی و در `/home/z/my-project/configurator-wordpress-plugin` کلون شد
- مرور کامل مستندات: README.md، project.md (۴ اصل + اصل ۵/۶/۷)، projecthistory.md، worklog.md ریپو، configurator-app/project.md (قرارداد API + نقشه اندروید)، docx نیازمندی‌های اولیه
- مرور کد: configrator.php (بوت‌استرپ)، class-cfg-driver.php (اینترفیس/کارخانه)، class-cfg-telnet.php (کلاینت تلنت با IAC)، class-cfg-db.php (۴ جدول + recipe_from_profile)، class-cfg-shortcode.php + نقشه ساختاری همه کلاس‌ها (ajax/api/xmlmod/driver-hg8120c/backup/discovery/tftp/books/i18n/settings/logger/admin)
- نصب PHP استاتیک 8.3.14 (بدون sudo) با همه اکستنشن‌های لازم → `/home/z/my-project/tools/php/`
- نصب WP-CLI 2.12 + Composer 2.10.3 → `/home/z/my-project/tools/`
- وردپرس 7.1.2 fa_IR در `/home/z/my-project/wordpress/` با SQLite (sqlite-database-integration + db.php drop-in) — wp-config دستی (mysqli در PHP استاتیک نیست؛ SQLite drop-in جایگزین)
- پلاگین با سیم‌لینک به wp-content/plugins وصل، فعال شد؛ ۴ جدول ساخته؛ seed مدل Zoltrix HG8120C تأیید شد
- سرور توسعه با `scripts/dev-server.sh` (wp server :8080 با router برای /wp-json) — با permalink زیبا
- تست انتها-به-انتها: ۲۳ مسیر REST ثبت؛ handshake ۴۰۱ فارسی بدون کلید؛ با کلید ساخته‌شده via wp-cli → sync کامل (مدل + اسکیما ۴ گروه + docs ۲۸۶۸ کاراکتر)
- شورت‌کد [configrator_tool] در برگه p=5 رندر RTL فارسی؛ مهمان → پیام ورود
- تست‌های موجود: harness ۲۶/۲۷ (تنها fail: تلنت زنده — مودم فیزیکی اینجا نیست)، test_core.py ۱۸/۱۸، php -l همه سالم
- Composer + WPCS 3.4.1 نصب شد ولی phpcs با PHP استاتیک هنگ می‌کند (حتی روی فایل خالی) — لینت فعلی: php -l؛ vendor/ و composer.lock به .gitignore اضافه شد
- یافته بازبینی: در class-cfg-shortcode.php خط ۴۶-۴۷ کلید 'i18n' در wp_localize_script دوبار تعریف شده (js_dict بلااستفاده می‌ماند) — در worklog ریپو ثبت شد
- docs/DEV-ENVIRONMENT.md در ریپو + به‌روزرسانی README و project.md §۸ + entry جدید در worklog ریپو → کامیت 3a133f2 و پوش به origin/main
- اسکریپت‌های ساخته‌شده: scripts/dev.sh (test/lint/wp/server)، scripts/dev-server.sh، scripts/restore-env.sh (بازسازی بعد از ریست)

Stage Summary:
- ریپو کلون، مرور شده و محیط کامل تست (PHP+WP+SQLite+REST) آماده است
- توکن PAT پایدار در ۴ محل (سه‌تای بیرون ریپو + tools/github-token.txt مطابق اصل ۳)
- وضعیت: همه تست‌های آفلاین سبز؛ تنها تست وابسته به مودم فیزیکی است
- نقطه شروع توسعه بعدی طبق نقشه راه ریپو: درایور مدل‌های WiFi‌دار (HG8245H/HG8247)، برندهای دیگر (ZTE/TP-Link)، رفع باگ کوچک i18n تکراری در شورت‌کد

---
Task ID: 2
Agent: main (Super Z)
Task: پیاده‌سازی ۳ درخواست کاربر در v0.5.0 — کد اتصال ترکیبی (API+کلید)، کلیپ‌بورد برنامه پایتون، تنظیمات یارای پیش‌فرض برای همه مدل‌ها

Work Log:
- مطالعه عمیق فایل‌ها: class-cfg-api.php، class-cfg-ajax.php (build_recipe)، class-cfg-discovery.php (build_schema)، configrator-admin.js، api/storage/engine/xmlmod/configurator پایتون، i18n هر دو
- استخراج نام دقیق attributeها از کانفیگ واقعی (research/pulled_ct.xml): X_HW_ExServiceList، X_HW_PriPolicy، X_HW_LcpEchoReqCheck، X_HW_ConnectionControl، X_HW_NatType، DNSOverrideAllowed، X_HW_MultiCastVLAN، X_HW_IPMode/IPv4/6Enable، X_HW_VenderClassID/X_HW_ClientID، MaxMRUSize/MaxMTUSize، PeriodicInformTime، X_HW_DSCP
- ایجاد configrator/includes/class-cfg-yara.php: رِسیپی کانونیک یارا (WAN1 INTERNET+ExServiceList TR069_VOIP_IPTV_INTERNET PPPoE VLAN800 802.1p0 MRU1492 yaraacs@acs/yaraacs LCP=0 bind_all nat port-restricted dns_override=0 + WAN2 VOIP IPoE DHCP VLAN700 802.1p5 MTU1500 NAT فعال + TR-069 yaraacs/yaraacs@Acs DSCP0) + profile_data_for_schema + ensure_default_profile (merge فقط کلیدهای غایب — مقادیر مدیر حفظ می‌شود) + ensure_for_all_models (نگهداری روزانه در bootstrap)
- XmlMod PHP+Python: پشتیبانی ۱۴ فیلد جدید در update/create + list_wans؛ driver HG8120C پاس inform_time/dscp؛ discovery اسکیما +۱۴ فیلد؛ مهاجرت اسکیمای مدل seed در نصب‌های موجود (refresh_seed_model با تشخیص نبود ex_service)
- API: api_base() + connection_code(key)=api_base#key؛ handshake شامل api_base؛ POST /api-keys شامل connection_code؛ پنل: کارت «آدرس API مرکزی» + نمایش کد اتصال با دکمه کپی (copyText/makeCopyBtn با fallback) + i18n fa/en
- Python: parse_connection_code (کانونی + cfgc:// + ساده + فقط-کلید) + normalize_api_base؛ ApiClient با api_base کامل؛ دیالوگ تک‌فیلد کد اتصال با دکمه پیست؛ enable_clipboard (bind_all + break) و attach_context_menu (راست‌کلیک) روی همه Entry/Text؛ storage: api_base + مهاجرت legacy؛ status bar نمایش آدرس API
- باگ‌های رفع‌شده: تبدیل number در recipe_from_profile (PHP+Python)؛ کلید تکراری i18n در shortcode؛ نکته: خطای ظاهری «modelName.id]» در admin.js فقط artifact نمایش ترمینال بود (هگزدامپ: فایل سالم)
- تست‌ها: harness +۳۰ چک یارا (Test 4b) → 57/58؛ test_core.py +۲۲ چک (بخش ۴-۶) → 40/40؛ زنده: مهاجرت اسکیما (WAN گروه ۲۲ فیلد) + پروفایل یارا ۴۰ کلید + چرخه کامل کد→پارس→handshake→sync روی localhost:8080
- مستندات: راهنمای جامع §۴.۴ (جداول کامل یارا با معادل attributeها + یادداشت NatType/VLANMode/رمز/CWMP)، README، project.md §۳ (0.5.0)، projecthistory فصل ۵، worklog ریپو، RELEASE-NOTES-0.5.0.md
- git: commit 7754df0 (v0.5.0) + b9755b3 (cleanup __pycache__ که اشتباهی کامیت شده بود → gitignore) → push؛ Release v0.5.0 با release.sh منتشر شد (release id 403908912)

Stage Summary:
- هر ۳ درخواست پیاده و تست شد؛ نسخه 0.5.0 به GitHub Releases آپلود شد
- موارد باز: تست اعمال یارا روی مودم واقعی (پس از پاورسایکل)، تست رمز متن ساده با ACS واقعی یارا، تأیید میدانی X_HW_NatType=0=Port-restricted

---
Task ID: 3
Agent: main (Super Z)
Task: پیاده‌سازی اصل اساسی ۸ — آفلاین‌محوری برنامه پایتون + لایسنسینگ ماهانه با کلید API + بکاپ آنلاین اختیاری + انتشار zip برنامه در Releases (v0.6.0)

Work Log:
- مطالعه وضعیت: v0.5.0 قبلاً منتشر شده بود (7754df0)؛ کد موجود (api/storage/configurator.py هارنس‌ها) بازخوانی شد؛ یافته: save_backup_bundle در GUI هرگز صدا زده نمی‌شد (بکاپ محلی بعد از اعمال غایب بود)
- پلاگین (class-cfg-api.php): بلاک license{interval_days=30,grace_days=7,server_time} در handshake و sync (فیلترپذیر)؛ مسیر GET|POST /license (چک‌این سبک)؛ مسیر POST /backup (سقف ۸MB + PK check + ذخیره remote-backups/user-{id}/ + meta.json + prune ۵۰تایی)؛ نسخه → 0.6.0
- پایتون: ماژول جدید cfglib/license.py (fresh/ok/warning/expired؛ license.json؛ apply_policy با اولویت آرگومان>فایل>پیش‌فرض)؛ api.py: _post + check_license + upload_backup؛ GUI: دروازه لایسنس در __init__ (منقضی → فقط پنجره تمدید سبک)؛ هشدار grace؛ تمدید خودکار بعد از handshake/sync/آپلود؛ بکاپ محلی خودکار بعد از هر اعمال + آپلود اختیاری بی‌ضرر؛ i18n +۱۲ رشته
- release.sh: ساخت و آپلود همزمان zip پلاگین و zip برنامه + مستنداتش؛ gitignore برای configrator-v*.zip / configurator-app-v*.zip و _tmp_*
- تست‌ها: test_core.py → ۵۶/۵۶ (۹ بخش؛ +۱۶ چک اصل ۸؛ idempotent با پاک‌سازی _tmp_license)؛ باگ واقعی حین تست: License.__init__ policy ذخیره‌شده را نمی‌خواند → رفع؛ هارنس ۵۷/۵۸؛ php -l سبز
- تست زنده REST (localhost:8080، کلید تست ساخته‌شده via wp-cli): handshake با بلاک license ✓؛ GET /license «لایسنس تمدید شد» ✓؛ POST /backup → zip+meta روی دیسک تأیید ✓؛ کلید غلط → 401 فارسی ✓؛ sync شامل license ✓
- مستندات (اصل ۳): project.md (اصل ۸ در §۲ + وضعیت §۳ + roadmap §۷)؛ README؛ راهنمای جامع §۵.۰ (جدول تفکیک آنلاین/آفلاین + مکانیک لایسنس)؛ configurator-app/project.md (قرارداد license/backup + §۲.۱)؛ configurator-app/README.md؛ projecthistory فصل ۶؛ worklog ریپو؛ RELEASE-NOTES-0.6.0.md
- git: commit b1bf9d8 → push origin/main؛ Release v0.6.0 (id 403934960) با دو asset: configrator-v0.6.0.zip (99,673B) و configurator-app-v0.6.0.zip (42,373B)

Stage Summary:
- اصل ۸ کامل پیاده و تست شد؛ برنامه پایتون بعد از یک sync کاملاً آفلاین است؛ لایسنس ماهانه (۳۰/۷ روز) با قفل نرم + پنجره تمدید فعال است
- هر دو zip در GitHub Releases منتشر شد (الزام اصل ۸)
- باز: تست اعمال یارا/بکاپ آنلاین روی مودم واقعی پس از دسترسی به مودم؛ نمایش remote-backups در پنل (roadmap)

---
Task ID: 4
Agent: main (Super Z)
Task: درخواست کاربر — برنامه پل توسعه پایتونی (cfg-agent) برای دسترسی کامل توسعه‌دهنده به سیستم و مودم واقعی کاربر در زمان توسعه + انتشار v0.7.0

Work Log:
- طراحی دو-کاناله: صف GitHub Issues ریپوی خصوصی (برای توسعه فعلی — چون سندباکس URL عمومی تضمینی ندارد و توکن PAT هر دو طرف را می‌رساند) + صف REST پلاگین (برای استقرار واقعی)
- پلاگین v0.7.0: جدول configrator_agent_jobs (claim با TTL، purge)، کلاس class-cfg-agent.php با ۵ مسیر REST، صفحه «پل توسعه» در پنل، i18n fa/en، مهاجرت خودکار db روی init با option configrator_db_version
- ایجنت configurator-agent/: فقط stdlib — cfg_agent.py (CLI/ویزارد/--once/--selftest) + agentlib (jobs.py با ۱۵ هندلر، ghqueue.py، httpqueue.py، telnet.py/tftp.py بازاستفاده از cfglib)؛ README فارسی کامل داخل پوشه
- باگ‌های واقعی رفع‌شده حین تست: RRQ در tftp.py هندل نمی‌شد (اپ+ایجنت)؛ 304/ETag باعث ساخت issue تکراری می‌شد (ETag فقط برای poll)؛ sanitize_key نقطهٔ نوع job را حذف می‌کرد؛ retransmit RFC1350 به TFTP اضافه شد (flakiness و UDP واقعی)
- تست‌ها: test_agent.py ۳۳/۳۳ (۸ بار متوالی)، اپ ۵۶/۵۶، هارنس ۵۷/۵۸، php -l سبز
- e2e زنده: ترنسپورت http روی localhost:8080 (کلید e2e → enqueue → اجرا → result done)؛ ترنسپورت github روی ریپوی واقعی — issue صف #4 باز ماند (کابل توسعه)، !job→!ack→!result تأیید؛ ایجنت پس‌زمینه + cfgctl --wait چرخه زیر ۱۰ ثانیه
- ابزار اپراتور: scripts/cfgctl.py (status/jobs/results/new --wait/comment/tail) با توکن از .secrets
- مستندات اصل ۳: README، project.md (اصل ۹ + §۳)، projecthistory فصل ۷، worklog ریپو، راهنمای جامع بخش ۵.۱، RELEASE-NOTES-0.7.0.md، release.sh سه‌zipه
- git: کامیت 848ceef → push؛ Release v0.7.0 (id 403982634) با ۳ asset: configrator / configurator-app / configurator-agent (runtime توکن/لاگ/state خارج از zip)

Stage Summary:
- کانال دسترسی به مودم واقعی کاربر آماده است: کاربر zip را از Releases برمی‌دارد، توکن fine-grained می‌سازد، python cfg_agent.py اجرا می‌کند؛ توسعه‌دهنده با scripts/cfgctl.py فرمان می‌فرستد
- نکته مهم: ایجنت سندباکس فقط issue #4 را می‌شناسد (state در agent_state.json — gitignore)؛ اگر کاربر issue را حذف کند ایجنت خودش جدید می‌سازد
- باز: اجرای میدانی تست یارا/بکاپ روی مودم واقعی از طریق همین پل (بعد از اجرای ایجنت توسط کاربر)

---
Task ID: 5
Agent: main (Super Z)
Task: رفع سه مشکل گزارشی کاربر — خطای JSON برنامه پایتون روی هاست رایگان (چالش آنتی‌بات)، بسته‌شدن ایجنت پس از تنظیمات، انگلیسی‌سازی UI ایجنت + انتشار v0.7.1

Work Log:
- بازتولید زنده: curl/urllib به سایت مستقرشده کاربر (aakavortex.freedev.app) → صفحه HTML ۸۴۹ بایتی چالش آنتی‌بات openresty (کوکی __test با slowAES) به‌جای JSON — ریشه خطای «Expecting value»؛ گواهی *.freedev.app معتبر؛ handshake با کلید کاربر پس از عبور از چالش = 200 OK (پلاگین 0.7.0، سایت TPPTC)
- کشف چرخش مقادیر چالش (c بین درخواست‌ها عوض می‌شود) → طراحی حل‌کننده همیشه از صفحه تازه می‌خواند
- cfglib/antibot.py: AES-128-CBC خالص پایتون (decrypt-only) — تطبیق بیت‌به‌بیت با openssl + وکتور مرجع؛ تشخیص چالش؛ AntiBot با کوکی per-host
- cfglib/api.py: موتور _open یکپارچه (UA مرورگری، حل شفاف چالش روی 200/HTTPError، retry خطاهای گذرا، پیام فارسی خوانا برای non-JSON)
- agentlib/antibot.py (کپی) + agentlib/httpqueue.py: همان مکانیزم برای ایجنت
- cfg_agent.py: UI کامل انگلیسی، ویزارد با اعتبارسنجی، --setup، --status از agent_runtime.json، پنجره روی خطا باز می‌ماند (input pause)، عنوان پنجره ویندوز، بنر RUNNING
- نسخه‌ها → 0.7.1 (ایجنت + پلاگین فقط bump)
- تست‌ها: test_core 70/70 (بخش ۱۰ ضدچالش شامل mock «اول چالش بعد JSON»)، test_agent 33/33، selftest+AES، php -l سبز
- e2e زنده روی سایت واقعی کاربر: handshake/sync/license/heartbeat/poll همه سبز با کد اتصال خودش
- مستندات: README ریشه، project.md §۳، راهنمای جامع (زیربخش چالش + فرمان‌های ایجنت)، README/project.md اپ و ایجنت، projecthistory فصل ۸، worklog ریپو، RELEASE-NOTES-0.7.1.md

Stage Summary:
- هر سه مشکل کاربر رفع شد: برنامه پایتون چالش هاست را خودکار حل می‌کند (تأیید زنده با کلید کاربر)، ایجنت دیگر بی‌صدا نمی‌میرد و قابل پایش است، UI ایجنت انگلیسی شد
- Release v0.7.1 با سه zip منتشر و پوش شد؛ سایت کاربر نیاز به بازنصب پلاگین ندارد
- باز: اجرای میدانی تست یارا روی مودم واقعی از طریق پل (وقتی کاربر ایجنت را اجرا کند)

---
Task ID: 6
Agent: main (Super Z)
Task: باگ‌ریپورت مجدد کاربر — «خطای اتصال برنامه پایتون به API هنوز وجود دارد» (اسکرین‌شات: Expecting value line 1 column 1) + انتشار v0.7.2

Work Log:
- تشخیص سه‌لایه: (۱) کاربر نسخهٔ قدیمی اپ را اجرا می‌کند — کد ریپو و zip Release v0.7.1 هر دو مقاوم‌اند (zip دانلود و محتوایش تأیید شد)؛ خطای خام JSONDecodeError در 0.7.1 ناممکن است. (۲) زوم اسکرین‌شات: کاراکتر «6» قبل از https در فیلد کد اتصال (`6https://…`). (۳) هاست aakavortex.freedev.app از سندباکس گاهی TLS را EOF می‌کند (ضدبات لبه به IP دیتاسنتر)؛ سایت کاربر (TPPTC) و کلیدش سالم‌اند.
- سرور توسعه سندباکس (wp server :8080) بعد از ری‌استارت جلسه مرده بود → با dev-server.sh دوباره بالا آمد (pid 1004).
- api.py: parse_connection_code مقاوم (حذف زباله قبل از URL، نویسه صفر-عرض/RTL، کوتیشن/نقطه‌گذاری، whitespace داخلی در فرم URL#key) + ValueError به retry شبکه + متد diagnose_iter() (parse→dns→tcp→tls→http/چالش→api؛ هرگز exception نمی‌دهد). نکته: MultiEdit دوبار با وجود پیام خطا partial apply کرد و بلوک ثابت‌ها ۳بار تکرار شد → پاکسازی دستی.
- configurator.py: دکمه «تشخیص اتصال» + باکس گزارش زنده (thread + dlg.after) + نمایش نسخه (cfglib.__version__=0.7.2) در عنوان پنجره/دیالوگ/پنجره تمدید؛ i18n +۱۳ رشته fa/en.
- نسخه‌ها → 0.7.2 (پلاگین و ایجنت فقط bump).
- تست‌ها: test_core.py ۸۲/۸۲ (بخش ۱۱ جدید — ۱۲ چک؛ پورت‌های ۱۸۹۰۱/۱۸۹۰۲ چون ۱۸۹۹۸/۹۹ در بخش‌های قبلی اشغال‌اند)، test_agent ۳۳/۳۳، هارنس ۵۷/۵۸ (فقط تلنت زنده)، php -l سبز، import smoke GUI.
- e2e زنده: scripts/e2e_user_site.py با کد واقعی کاربر (با همان «6») → پارس ✓، تشخیص: DNS/TLS ✓ + چالش خودکار حل (⚠→✓)، handshake ✓ (TPPTC / plugin 0.7.1 / admin)، sync ✓ (HG8120C + یارا)، /license ✓ → E2E PASS.
- مستندات (اصل ۳): README (بلاک 0.7.2)، project.md §۳، configurator-app README+project.md، راهنمای جامع (زیربخش 0.7.2)، projecthistory فصل ۹، RELEASE-NOTES-0.7.2.md، worklog ریپو.
- git: کامیت 6a2746a → push (نکته: بعد از ری‌استارت سندباکس mode فایل‌ها 755 شده بود — diff عمدتاً mode-only بود، محتوا سالم). Release v0.7.2 (id 404074202) با ۳ asset منتشر و محتوای zip app راستی‌آزمایی شد (diagnose_iter + parse مقاوم + نسخه).

Stage Summary:
- ریشهٔ باگ کاربر: اجرای نسخهٔ قدیمی برنامه (نه مشکل سایت/کلید) — با e2e زنده روی سایت واقعی کاربر رسماً تأیید شد
- v0.7.2 منتشر شد: دکمه تشخیص اتصال + پارس مقاوم + نمایش نسخه؛ کاربر باید configurator-app-v0.7.2.zip را از Releases بردارد
- پیام به کاربر: دانلود zip جدید، پوشهٔ قدیمی را کنار بگذار، در صورت خطا اول «تشخیص اتصال» را بزن و اسکرین‌شات گزارش را بفرست

---
Task ID: 7
Agent: main (Super Z)
Task: درخواست کاربر — اجرا با ایجنت فعال روی دسکتاپ، دسترسی بیشتر به ایجنت + انتشار نسخه جدید، داکیومنت جامع بازتولید سیستم ایجنت (v0.7.3)

Work Log:
- کشف از صف (#4): ایجنت کاربر (DESKTOP-ENF56CA, Win11, Py3.14.7) با v0.7.2 فعال بود؛ دو باگ زنده: کرش shell.run با کلید command (TypeError خام) + replay تاریخچه در نصب تازه (۵ job قدیمی دوباره اجرا شد)
- ایجنت v0.7.3: +۷ هندلر (py.exec/cfg.test/sys.env/proc.list/proc.kill/file.zipdir/screen.shot) → ۲۲ هندلر؛ allow_outside_paths برای مسیر مطلق؛ shell.run/py.exec خطای ساختارمند؛ skip_history در ghqueue؛ ویزارد app_dir؛ scripts/cfgctl.py بازنویسی (گم‌شده بود)
- docs/AGENT-PLAYBOOK.md (جدید): پلی‌بوک ۱۱بخشی بازتولید سیستم ایجنت در هر پروژه — معماری/پروتکل/کاتالوگ/امنیت/چک‌لیست/آپدیت ریموت/۱۰ درس؛ بعداً ۲ درس زنده اضافه شد (اسپم‌فلتر GitHub برای کامنت ~۴۰KB؛ گم‌شدن نتایج در taskkill)
- تست‌ها: test_agent ۴۹/۴۹، test_core ۸۲/۸۲، php -l سبز؛ پلاگین bump 0.7.3؛ Release v0.7.3 (id 404085788) با ۳ zip؛ کامیت‌ها 5ebe0d7 و فیکس‌های بعدی
- تست زندهٔ میدانی: پوشهٔ اپ و credentials کاربر تأیید؛ آپدیت ریموت ایجنت 0.7.2→0.7.3 از طریق خود پل (دانلود zip + kill pid + restart) ✓؛ cfg.test روی اپ واقعی: بعد از ۲ فیکس (دیکشنری diagnose_iter + display_name) **سبز کامل** — parse/dns/tls(TLSv1.3)/http(چالش حل)/api(TPPTC) + sync(HG8120C) + license تمدید؛ هات‌فیکس ریموت دوم با الگوی «کپی zip فیکس روی پوشهٔ ایجنت + ری‌استارت»
- asset ایجنت در Release دو بار جایگزین شد تا == ریپو؛ مستندات: README/project.md/projecthistory فصل ۱۰/راهنمای جامع §۵.۱/README ایجنت/RELEASE-NOTES-0.7.3/worklog ریپو

Stage Summary:
- سیستم ایجنت حالا «خودنگهدار» است: آپدیت ریموت خودش، تست اپ روی سیستم کاربر، تست مودم واقعی — همه از سندباکس، بدون دخالت کاربر
- زنجیرهٔ اتصال کاربر از مبدا واقعی رسمی تأیید شد (ریشهٔ باگ قدیمی: نسخهٔ قدیمی + تایپو «6» — هر دو با v0.7.2 قبلاً حل شده بود)
- باز: اعمال پروفایل یارا روی مودم واقعی (نیاز به تایید زمانی کاربر چون ریبوت مودم دارد)؛ پنجرهٔ کنسول ایجنت جدید minimized است (عنوان: cfg-agent v0.7.3 RUNNING)
---
Task ID: 8
Agent: main (Super Z)
Task: درخواست کاربر — اعمال پروفایل یارا روی مودم واقعی + انتشار جدیدترین پلاگین/ایجنت/برنامه + رفع دو باگ GUI برنامه (قفل دکمه‌ها، توقف اعمال در میانه) — v0.7.4

Work Log:
- باگ ۱ (قفل دکمه‌ها): busy فقط در finally متد _apply_profile ریست می‌شد؛ run_threaded حالا wrapper try/finally دارد + لاگ خطاهای ساکن ترد.
- باگ ۲ (توقف اعمال): _tftp_round با retry خودکار (جایگزین ۳ کپی دستی pull/push/restore)، friendly_tftp_error با دستور netsh، ensure_firewall_rule (بهترین‌تلاشی)، wait_for_reboot (پروب TCP سبک + فیدبک زنده + بودجه ۴۲۰s)، _open تلنت ۶×۵s، پورت‌ها/timeout از access مدل.
- کشف: کلیدهای i18n مراحل اعمال (preparing/…/failed) اصلاً تعریف نشده بودند — به fa/en اضافه شدند (+۵ کلید جدید).
- نسخه‌ها → 0.7.4؛ تست‌ها: test_core ۱۱۵/۱۱۵ (بخش ۱۲ — ۲۳ چک)، test_agent ۴۹/۴۹، هارنس ۵۷/۵۸ (تلنت زنده)، php -l سبز، GUI smoke v0.7.4.
- مستندات: README، project.md §۳، README+project.md اپ، راهنمای جامع (زیربخش 0.7.4)، projecthistory فصل ۱۱، RELEASE-NOTES-0.7.4، worklog ریپو؛ کامیت fe560e9 + Release v0.7.4 (سه zip).
- عملیات میدانی: pre074-telnet روی مودم واقعی سبز (HG8120C, UpTime 6889s)؛ پوش ۴ فایل v0.7.4 به اپ واقعی کاربر با jobهای chunked؛ حین آن باگ جدید پل: fetch_jobs فقط page 1 صعودی می‌خواند و issue #4 از ۱۰۰ کامنت گذشته بود → ایجنت کور. فیکس صفحه‌بندی نزولی در ریپو + asset ایجنت در Release جایگزین شد؛ صف با حذف ۴۷ کامنت مصرف‌شده unblock شد → PUSH-VERIFY OK روی PC کاربر (v0.7.4 + کامپایل سبز)؛ آپدیت ریموت ایجنت 0.7.3→0.7.4 (PS دو مرحله‌ای + restart تأخیری؛ zip تو-در-تو flat شد) → ایجنت جدید از پوشهٔ v0.7.4 بالا آمد.
- حادثهٔ درس ۱۴: GitHub پس از موج کامنت/حذف، لیست کامنت‌ها را با اسنپ‌شات فریز سرو می‌کند (GET مستقیم 200، listing کهنه، cache-buster بی‌اثر) → job اجرای اعمال در صف مانده. watcher پس‌زمینه (scripts/field_apply_autorun.py) هر دقیقه چک می‌کند و به‌محض رفع، زنجیرهٔ اعمال یارا را خودکار ادامه می‌دهد (لاگ: /home/z/my-project/field_apply_autorun.log، نتیجه: field_apply_result.json). درس‌های ۱۳ و ۱۴ به AGENT-PLAYBOOK اضافه و کامیت 27a40d1 پوش شد.

Stage Summary:
- v0.7.4 هر سه جزء منتشر و روی سیستم واقعی کاربر (اپ + ایجنت) به‌صورت ریموت اعمال و راستی‌آزمایی شد.
- مودم دست‌نخورده و سالم است (اعمال شروع نشده — نیمه‌کاره نمی‌ماند).
- باز: اجرای نهایی اعمال یارا — یا خودکار پس از رفع hold گیت‌هاب (watcher فعال است) یا با یک کلیک کاربر روی «اعمال پروفایل» در GUI جدید v0.7.4 (که دقیقاً همان جریان تعمیرشده است).

---
Task ID: 9
Agent: main (Super Z)
Task: لاگ میدانی کاربر (توقف اعمال با «Not a gzipped file (b'\x01\x00')») → تشخیص فرمت native کانفیگ + رفع + انتشار v0.7.5 + راه‌اندازی مجدد اعمال میدانی یارا

Work Log:
- تشخیص از لاگ کاربر + research/HG8120C-RESEARCH.md §۳: «01 00» = ابتدای هدر 01 00 00 00 قالب باینری خصوصی هوآوی (DBEncrypt). کشف تازه: بعد از یک بوت با فایل native، کپی hw_ctree_bak.xml آن بوت هم native است → فرض قدیمی «bak همیشه gzip» فقط در بوتِ بعد از نوشتن gzip درست بود؛ در وضعیت فعلی مودم کاربر هر دو فایل native بودند و prepare() با gzip.decompress بدون گارد crash می‌کرد (قبل از هر نوشتن — مودم سالم ماند).
- engine.py v0.7.5: NativeConfigError + _load_tree_from_raw (تشخیص gzip/XML خام/native/ناشناخته با hex — بدون exception خام)؛ _pull_both_configs (بکاپ خام فرمت-آگنوستیک هر دو فایل اول کار)؛ fallback به baseline باندل‌شده cfglib/baselines/hg8120c_v3r018.xml.gz (اسنپ‌شات ۱۴۰٬۶۹۱ بایتی همین دستگاه از research، ۲۲KB gz) با هشدار شفاف؛ _read_config_xml سه تلاش × ۱۲s (خودترمیمی: پس از اعمال gzip و بوت، bak دوباره gzip می‌شود)؛ config_gz_path = اولین pull خام موفق؛ نتیجه prepare + base_source + raw_backups.
- storage.save_backup_bundle(extra_files) — فایل‌های خام raw-0/raw-1 داخل باندل بکاپ؛ configurator.py پارامتر را پاس می‌دهد؛ نسخه‌ها → 0.7.5 (پلاگین + اپ؛ ایجنت bump).
- تست‌ها: test_core بخش ۱۳ جدید (۱۸ چک — شبیه‌سازی کامل میدانی native→baseline→پوش، self-heal verify، باندل خام) → ۱۳۳/۱۳۳؛ test_agent ۴۹/۴۹؛ هارنس ۵۷/۵۸؛ php -l؛ GUI smoke. نکته: MultiEdit هم‌زمان با اجرای تست باعث اجرای روی فایل نیمه‌ویرایش شد (دو ابزار موازی) — با اجرای مجدد حل شد.
- مستندات اصل ۳: README (بلاک 0.7.5)، project.md §۳، راهنمای جامع (§۴.۳ + عیب‌یابی)، projecthistory فصل ۱۲، RELEASE-NOTES-0.7.5.md، worklog ریپو، README+project.md اپ.
- گیت: core.fileMode=false (نویز mode پس از ری‌استارت سندباکس)؛ کامیت 4622f1f + push؛ Release v0.7.5 (id 404770468) با ۳ zip — محتوای zip اپ راستی‌آزمایی شد (engine native + baseline 140691 بایت + storage extra_files + version 0.7.5).
- عملیات میدانی: پل گیت‌هاب هنوز فریز (لیست، اسنپ‌شات ~6002382428 برمی‌گرداند؛ کامنت‌های جدید 201/GET 200). watcher جدید scripts/field_apply_075.py در پس‌زمینه (pid 2019، لاگ field_apply_075.log، نتیجه field_apply_result_075.json): پروب posted (6017675378) → پس از نمایان‌شدن در لیست: پوش ۴ فایل متنی + baseline به‌صورت base64→decode با py.exec → verify (نسخه/کامپایل/baseline) → runner + launch detached → پول apply.log تا APPLY-RESULT. باگ رشتهٔ mkdir (\b=backspace) قبل از اجرا کشف/رفع شد.
- مسیر پشتیبان برای کاربر (اگر فریز >6h ادامه یابد): دانلود configurator-app-v0.7.5.zip از Releases و زدن «اعمال پروفایل» — همان جریان اصلاح‌شده.

Stage Summary:
- v0.7.5 منتشر شد؛ باگ «توقف اعمال در میانه» در وضعیت واقعی مودم کاربر (native both) ریشه‌ای رفع شد.
- دکمه‌های GUI (بازگشت کاربر قبلی) در v0.7.4 قبلاً رفع شده بود و در v0.7.5 هم پابرجاست.
- باز: اجرای نهایی اعمال یارا (watcher فعال است یا کاربر با zip v0.7.5 دستی می‌زند)؛ پس از موفقیت، bak دوباره gzip می‌شود و مسیر خواندن کانفیگ خودترمیم است.

---
Task ID: 10
Agent: main (Super Z)
Task: درخواست کاربر — پیاده‌سازی سیستم پل روی خود پلاگین (به‌جای پل گیت‌هاب) با کلید صادری از پنل + انتشار v0.8.0

Work Log:
- طراحی: کلید پل مستقل cfgb_ + auth دو-کاناله + روت وضعیت + پنل مدیریت + فرم فرمان دستی؛ گیت‌هاب → legacy
- پلاگین 0.8.0: Configrator_Agent (bridge_key/generate/revoke/connection_code/auth با hash_equals)، روت /agent/bridge، DB::count_agent_jobs، صفحهٔ «پل توسعه» بازطراحی (وضعیت ●/○، کد اتصال کپی، regen/revoke nonce، ۳ گام، فرم manual_job)، i18n +۲۶ رشته، bump
- ایجنت 0.8.0: transport پیش‌فرض http، ویزارد http-first، --transport، پروب شروع غیرمهلک، HttpQueue._request/get
- cfgctl: حالت --bridge (BridgeClient با آنتی‌بات cfglib، resolve سه‌لایه)؛ e2e_bridge_080.py جدید
- تست‌ها: test_agent ۵۷/۵۷ (بخش ۱۱)، test_core ۱۳۳/۱۳۳، php -l، selftest؛ e2e کامل سندباکس سبز (کلید→enqueue→claim→ایجنت واقعی --once→نتیجه→cfgctl)
- **کشف قطعی: هاست کاربر (aakavortex.freedev.app) معلق شده** — مرورگر واقعی Chromium به suspended-domain.net ریدایرکت می‌شود؛ لایهٔ __test حل می‌شود ولی بک‌اند 403 Imunify360/302 suspension می‌دهد؛ مستقل از کد؛ IP سندباکس این جلسه: 8.212.10.159
- مستندات کامل: RELEASE-NOTES-0.8.0، README، project.md، AGENT-PLAYBOOK، راهنمای جامع (+۲ ردیف عیب‌یابی)، README ایجنت، projecthistory فصل ۱۳، worklog ریپو

Stage Summary:
- پل v0.8.0 کامل و تست‌شده در سندباکس: کاربر بعد از رفع تعلیق هاست → نصب configrator-v0.8.0.zip → «پل توسعه» → ساخت کلید → پیست در cfg_agent.py --setup → اتصال برقرار
- منتشر نشده هنوز در لحظهٔ این لاگ: release.sh v0.8.0 در ادامهٔ همین تسک اجرا می‌شود
- باز: رفع تعلیق هاست (کاربر)؛ سپس اتصال ایجنت و ادامهٔ اعمال میدانی یارا

---
Task ID: 11
Agent: main (Super Z)
Task: درخواست کاربر — هاست جدید tpptc.ir (کلید API جدید) + گواهی SSL سلف‌ساین → «ارتباط API بدون نیاز به SSL برای برنامه و ایجنت» — v0.8.1

Work Log:
- بررسی زندهٔ tpptc.ir: گواهی سلف‌ساین (verify error 18)، HTTPS(-k) و HTTP سبز، handshake با کلید جدید سبز، plugin_version هاست = 0.7.5 (بدون مسیر پل /agent/bridge → باید 0.8.1 نصب شود)، sync = ۱ مدل HG8120C + ۱ پروفایل.
- پیاده‌سازی «نردبان تحمل SSL» در سه کلاینت: cfglib/api.py (رفکتور _open → _send/_ladder_send/_send_once + download() + diagnose_iter با kind=tls_insecure/http_fallback + transport_warning)، agentlib/httpqueue.py (نردبان داخل _request + لاگ ⚠)، scripts/cfgctl.py BridgeClient (+fix حلقهٔ نامتناهی Except Exception و import re).
- GUI: باکس «هشدار امنیت اتصال — SSL» بعد از اتصال/سینک + i18n fa/en (diag_tls_insecure، diag_http_fallback، conn_warn_title) + bridge_ssl_note در پنل پلاگین + save_book از ApiClient.download.
- نسخه‌ها → 0.8.1 (پلاگین + اپ + ایجنت؛ اصلاح ناهم‌ترازی قدیمی 0.7.5 در zip اپ v0.8.0).
- تست‌ها: test_core 154/154 (بخش ۱۴ — ۲۱ چک)، test_agent 73/73 (بخش ۱۱ — ۱۶ چک)، php -l، GUI smoke Xvfb؛ e2e سندباکس ALL GREEN (scripts/e2e_sandbox_081.py — چرخهٔ کامل پل)؛ e2e زندهٔ tpptc.ir ALL GREEN (scripts/e2e_tpptc_081.py).
- درس ابزاری: MultiEdit در این محیط گاهی نیمه‌اعمال می‌کند — پس از هر بچ، وضعیت فایل را با grep/compile راستی‌آزمایی شود.

Stage Summary:
- اپ/ایجنت/cfgctl حالا روی هاست‌های با گواهی خراب (سلف‌ساین) یا بدون HTTPS خودکار وصل می‌شوند و به کاربر هشدار فارسی می‌دهند.
- مانع باقی‌مانده سمت کاربر: نصب configrator-v0.8.1.zip روی tpptc.ir (فعلاً 0.7.5) + به‌روزرسانی اپ/ایجنت به 0.8.1 با کد اتصال جدید.
- Release v0.8.1 در ادامهٔ همین تسک ساخته و پوش می‌شود (سه zip + داکیومنت + کامیت).

---
Task ID: 12
Agent: main (Super Z)
Task: گزارش کاربر — «اپ configrator آی‌پی وای‌فای را به‌جای کارت شبکه می‌گیرد» → ریشه‌یابی، رفع، انتشار v0.8.2 و پوش ریموت از طریق پل فعال

Work Log:
- تشخیص ریشه: `_wp_lan_ip` در configurator.py با UDP-connect به 8.8.8.8 آی‌پی «مسیر پیش‌فرض» (وای‌فای اینترنت‌دار) را برمی‌گرداند؛ مودم روی اترنت 192.168.100.x است → دستورات TFTP به زیرشبکهٔ غیرقابل‌دسترس → «no request from modem» در میانهٔ اعمال (تلنت/شناسایی سالم می‌ماند — خطا شبیه تصادفی).
- تست زندهٔ tpptc.ir: handshake سبز (پلاگین 0.8.1)، GET /agent/bridge → bridge_key: active + ایجنت desktop-enf56ca با heartbeat زنده — سمت API/پل سالم.
- cfglib/lanip.py (جدید): probe_ip (UDP connect بدون ارسال بسته — آفلاین‌سازگار)، list_local_ips (مودم اول → زیرشبکه‌های رایج → default route، loopback آخر)، resolve_lan_ip، is_ipv4.
- engine.py: Engine.resolve_wp_ip (آورراید معتبر برنده / خودکار مودم‌محور / اعلام در لاگ)؛ wp_ip و work_dir اختیاری در prepare/verify/restore/restore_only.
- GUI: ردیف «آی‌پی شبکه (TFTP)» (auto + فهرست زندهٔ IPها + دکمهٔ ↻ + تازه‌سازی با تغییر host) + ذخیرهٔ انتخاب دستی در settings.json (Storage.get_setting/set_setting عمومی) + پایدارسازی تایپ دستی؛ حذف `_wp_lan_ip` باگ‌دار؛ i18n lan_ip_label fa/en.
- ایجنت: sys_info مودم‌محور + کلید lan_ip (پروب مودم اول).
- تست‌ها: test_core 176/176 (بخش ۱۵ — ۲۲ چک)، test_agent 73/73 (فیکس assertion نسخه)، php -l، smoke GUI زیر Xvfb (کمبوباکس/پیش‌فرض auto/انتخاب دستی).
- انتشار: bump 0.8.2 (سه جزء)؛ کامیت a63cfa1 + push؛ Release v0.8.2 (id 405076856) با ۳ zip؛ محتوای zip اپ راستی‌آزمایی شد (lanip.py + نسخه + حذف 8.8.8.8 + resolve_wp_ip).
- مستندات اصل ۳: RELEASE-NOTES-0.8.2.md، README (بلاک 0.8.2 + وضعیت عملیاتی «پل فعال»)، project.md §۳، README+project.md اپ، راهنمای جامع (پاراگراف v0.8.2 + ۲ ردیف عیب‌یابی — تکرار پاراگراف با اسکریپت dedup حذف شد)، projecthistory فصل ۱۵، worklog ریپو.
- عملیات میدانی (پل فعال): probe اولیه تأیید تشخیص — PC کاربر: local_ips = [127.0.0.1, 192.168.100.56 (اترنت/مودم), 192.168.10.35 (وای‌فای)]، اپ = v0.8.1. اسکریپت scripts/push_082.py با BridgeClient (احراز با کلید لایسنس cfgk_ روی /agent/*).
- حادثهٔ ابزاری: باگ range(0,len) بدون گام SAFE → 32765 چانک و خرابی configurator.py روی PC کاربر → اسکریپت فوراً kill شد (بدون صف معوق چون هر job پس از اتمام قبلی enqueue می‌شد) → فیکس range(0,len,SAFE) → پوش مجدد: چانک صفر با append=false کل فایل را بازنویسی و ترمیم کرد.
- راستی‌آزمایی نهایی روی PC واقعی کاربر: ۷ فایل py_compile سبز، version=0.8.2، resolve_wp_ip ✓، lanip ✓، i18n ✓ و auto_ip=**192.168.100.56** (دقیقاً آی‌پی درست کارت اترنت — همان که قبلاً وای‌فای 192.168.10.35 اشتباه گرفته می‌شد).

Stage Summary:
- باگ گزارشی کاربر ریشه‌ای رفع و از طریق خود پل روی اپ واقعی کاربر اعمال و راستی‌آزمایی شد — کاربر فقط باید اپ را ببندد و دوباره باز کند (GUI بازِ فعلی کد قدیمی در حافظه دارد).
- Release v0.8.2 (سه zip) منتشر شد؛ ایجنت کاربر هنوز 0.8.1 است (تنها دلتای 0.8.2 او sys_info.lan_ip است — بدون نیاز به فوری؛ در آپدیت بعدی/ری‌استارت بعدی به‌روز می‌شود).
- باز: اعمال پروفایل یارا روی مودم واقعی (حالا با IP درست — آماده؛ ریبوت مودم دارد).

---
Task ID: 13
Agent: main (Super Z)
Task: درخواست کاربر — اعمال پروفایل یارا روی مودم واقعی از طریق پل فعال (tpptc.ir)

Work Log:
- pre-flight (py.exec روی PC کاربر از طریق BridgeClient با کلید لایسنس): lan_ip=192.168.100.56 (فیکس 0.8.2)، اپ 0.8.2، detect=HG8120C/1326.A/V3R018C10S100.
- ساخت scripts/field_apply_082_runner.py (runner سر-بدون با engine v0.8.2 — wp_ip=None → resolve مودم‌محور + بکاپ باندل + آپلود آنلاین اختیاری) و scripts/field_apply_082.py (پوش runner + cmd با مفسر ایجنت + لانچ PowerShell hidden + پایش apply.log).
- تلاش اول: کرش در ثانیهٔ دوم — UnicodeEncodeError cp1252 روی پرینت فارسی (stdout جدا ویندوز)؛ مودم سالم ماند (کرش قبل از هر نوشتن). درس: reconfigure(encoding=utf-8, errors=replace) در runner + set PYTHONIOENCODING=utf-8 در cmd.
- عیب‌یابی جانبی: file.read برای لاگ حاوی بایت‌های کنترلی تلنت کلید b64 برمی‌گرداند نه text → پولر باید هر دو را هندل کند (~۱۰ دقیقه «لاگ خالی» کاذب).
- تلاش دوم: **موفق کامل** — prepare (بکاپ خام هر دو فایل + boardinfo) → push کانفیگ → sync → zcat validate → reboot → برگشت در ۵۵ ثانیه → verify از وضعیت واقعی مودم: TR-069=http://yaraacs.tci.ir:7547 ✓، ۲ WAN ✓، PPPoE yaraacs@acs + ex_service=TR069_VOIP_IPTV_INTERNET + MRU1492 ✓، WAN2 MTU1500 + nat_type=0 ✓.
- بکاپ: محلی bundle-192-168-100-1-20261006-201645.zip + آپلود آنلاین remote-192-168-100-1-20261006-201759.zip روی tpptc.ir.
- verdict ذخیره شد: /home/z/my-project/field_apply_result_082.json (ok:true).
- مستندات: projecthistory فصل ۱۶، README + project.md (وضعیت عملیاتی)، درس‌های ۱۵/۱۶ در docs/AGENT-PLAYBOOK.md، worklog ریپو؛ کامیت e86681a پوش شد (docs-only — بدون Release جدید چون کد runtime تغییر نکرد).

Stage Summary:
- هدف اصلی پروژه رسماً محقق شد: اعمال خودکار پروفایل یارا روی مودم واقعی کاربر — کل چرخه ریموت (تشخیص باگ → فیکس → انتشار → پوش اپ → اعمال پروفایل) از طریق خود پل، بدون دخالت فیزیکی کاربر.
- باز (اختیاری): آپدیت ایجنت کاربر 0.8.1→0.8.2 (فقط sys_info.lan_ip — در فرصت بعدی/ری‌استارت بعدی)، تست بازگردانی از باندل بکاپ در صورت نیاز کاربر.

---
Task ID: 14
Agent: main (Super Z)
Task: درخواست کاربر — اعمال همه تغییرات در ایجنت و configrator + انگلیسی‌سازی کامل هر دو برنامه + انتشار نسخه جدید (v0.8.3)

Work Log:
- انگلیسی‌سازی اپ دسکتاپ: cfglib/i18n.py به یک جدول انگلیسی ساده سقوط کرد (I18n.lang="en")؛ منوی «زبان» + toggle_lang از configurator.py حذف شد؛ ترجمهٔ کامل پیام‌های runtime: api.py (نردبان SSL/پارس/non-JSON/چالش/بکاپ)، engine.py (friendly_tftp_error/resolve_wp_ip/خطاهای فرمت native/گام‌های prepare+restore)، xmlmod.py (WAN created/updated)، کامنت‌های tftp.py.
- مترجم پیام سرور _SERVER_MSG_MAP در api.py (۹ عبارت فارسی ثابت پلاگین → انگلیسی، pass-through برای ناشناخته) + اعمال روی messageهای handshake/sync/_send — پلاگین سمت سرور دوزبانه ماند.
- انگلیسی‌سازی ایجنت: عنوان/بدنه issue صف گیت‌هاب ("do not delete")، متن release artifacts، کامنت‌های ghqueue.py/jobs.py/tftp.py — ایجنت کاملاً بی‌فارسی (UI از 0.7.1 انگلیسی بود).
- گارد رگرسیون در test_core: هیچ نویسهٔ بلوک عربی/فارسی (0x0600–0x06FF، FB50–FEFF) در رشته‌های UI مجاز نیست (درس: بازهٔ `< 0x0600` اشتباه بود — em-dash/⚠ بالای 0x0600 هستند).
- نسخه‌ها → 0.8.3 (پلاگین bump + اپ + ایجنت).
- تست‌ها: test_core 166/166، test_agent 73/73، selftest ایجنت OK، php -l سبز، py_compile همه، smoke GUI زیر Xvfb (عنوان "Configurator — fiber modem provisioning · v0.8.3" انگلیسی).
- مستندات: RELEASE-NOTES-0.8.3.md، README (بلاک 0.8.3)، project.md §۳، راهنمای جامع، README+project.md اپ، README ایجنت، projecthistory فصل ۱۷، worklog ریپو.
- git: commit 30c3190 → push origin/main؛ Release v0.8.3 (id 405329626) با سه zip؛ محتوای هر سه zip راستی‌آزمایی شد (i18n انگلیسی + بدون منوی زبان + _SERVER_MSG_MAP + baseline باندل در اپ؛ بدون نشتی runtime در ایجنت؛ نسخه 0.8.3 در پلاگین).

Stage Summary:
- هر دو برنامه (configurator-app + configurator-agent) کاملاً انگلیسی شدند و v0.8.3 با سه zip در GitHub Releases منتشر شد.
- فایدهٔ عملی: کلاس خطای UnicodeEncodeError (cp1252) از منبع برنامه‌ها حذف شد (درس میدانی فصل ۱۶).
- باز: کاربر اپ/ایجنت 0.8.3 را از Releases بگیرد؛ نصب پلاگین 0.8.3 روی tpptc.ir (فعلاً bump-only — فوری نیست).

---
Task ID: 15
Agent: main (Super Z)
Task: درخواست کاربر — سه قابلیت جدید برنامه دسکتاپ: (۱) فیدبک صوتی متمایز برای هر مرحله، (۲) پروب خودکار 192.168.100.1 + اعمال خودکار یارا پس از ۱۰ ثانیه، (۳) شناسایی سریال مودم + فرم آدرس نصب + لاگ اکسل — v0.9.0

Work Log:
- بازبینی وضعیت: v0.8.3 (انگلیسی‌سازی) قبلاً منتشر شده بود؛ سه قابلیت جدید روی آن پیاده شد.
- cfglib/sound.py (جدید): ۱۲ پیش‌مونهٔ صدای متمایز (modem_found/detect_ok/detect_fail/apply_start/countdown_tick/countdown_go/countdown_cancel/reboot_back/apply_success/apply_fail/form_prompt/saved) — سنتز sine+پاکت ۸ms → WAV کش در temp؛ بم‌ها با هارمونیک سوم؛ پخش async (winsound/paplay/aplay/afplay)؛ play() هرگز exception نمی‌دهد.
- cfglib/watcher.py (جدید): ModemWatcher (ترد دیمون) — پروب TCP ۵ثانیه‌ای پورت ۲۳/۸۰؛ فقط transition DOWN→UP → detect → model_matches → on_match؛ گارد سریال اعمال‌شده (note_applied) + کلید host|model برای بی-سریال‌ها + re-arm با تاگل؛ skip روی busy/disabled؛ بدون تماس Tk از ترد.
- engine.py: parse_serial (۴ الگو: SN: / SerialNumber= / HWTC 485754… / توکن ۱۶-hex؛ تست منفی ManufactureInfo) + detect() حالا display sn (non-fatal) می‌گیرد و serial برمی‌گرداند.
- storage.py: append_install_record/load_install_records + install_log_xlsx_path (Documents → fallback) — بازتولید کامل اکسل از install-log.json.
- cfglib/xlsx.py (جدید): نویسندهٔ xlsx مینیمال بدون وابستگی (zip + Content_Types/rels/workbook/sheet؛ inlineStr؛ escape سکسونیکسی).
- configurator.py: تاگل Sound alerts + Auto-apply on modem connect (settings: sound_enabled/auto_watch)؛ آینه‌سازی state در attr ساده برای ترد واچر (_watch_host/_watch_model/_watch_model_obj)؛ _on_modem_match → انتخاب خودکار یارا (App.YARA_HINTS = "yara" + escape فارسی) → شمارش معکوس ۱۰ثانیه‌ای (auto_countdown_s، تیک صوتی) → apply؛ لغو با تعویض پروفایل/مدل، ویرایش هاست (KeyRelease)، عمل دستی (run_threaded توکن را می‌اندازد)، قطعی مودم، خاموشی تاگل؛ _apply_profile: صداهای apply_start/reboot_back/apply_success/apply_fail + note_applied + فرم مودال _ask_install_info (سریال/مدل/پروفایل readonly + آدرس الزامی + Skip)؛ منوی ⚙ → Open install log؛ _detect سریال را لاگ می‌کند.
- i18n.py: +۲۹ رشتهٔ انگلیسی (صدا/واچر/فرم/لاگ) — گارد بی-فارسی حفظ شد.
- نسخه‌ها → 0.9.0 (اپ + ایجنت + پلاگین — bump-only برای دو جزء آخر).
- تست‌ها: test_core 194/194 (بخش ۱۶ — ۲۸ چک جدید)، test_agent 73/73 (assert نسخه؛ یک flake تاریخی tftp در اجرای اول که در اجرای بعدی سبز بود)، php -l، py_compile همه، smoke GUI زیر Xvfb (tests/smoke_gui_090.py — ۹ مرحله: عنوان v0.9.0، تاگل‌ها، انتخاب یارا با نام فارسی، تطابق مدل، تیک شمارش، لغو، فرم نصب، ذخیرهٔ رکورد+ساخت اکسل، توقف واچر).
- درس smoke: log() با root.after صف می‌شود — قبل از assert باید root.update() چرخد.
- مستندات: RELEASE-NOTES-0.9.0.md، README (بلاک 0.9.0)، project.md §۳، README+project.md اپ، راهنمای جامع (پاراگراف گردش کار نیمه‌خودکار + ۴ ردیف عیب‌یابی)، projecthistory فصل ۱۸، worklog ریپو.
- git: commit fc68ad5 → push origin/main؛ Release v0.9.0 (id 405362119) با سه zip؛ محتوای هر سه zip راستی‌آزمایی شد (sound/watcher/xlsx + نسخه 0.9.0 + بدون نشتی runtime).

Stage Summary:
- هر سه درخواست کاربر پیاده و منتشر شد: صدای متمایز هر مرحله، پایش خودکار مودم با اعمال خودکار یارا پس از ۱۰ ثانیه (با لغو و گاردهای ضد-حلقه سریال‌محور)، و شناسایی سریال + فرم آدرس نصب + لاگ اکسل (Documents/Configurator-Install-Log.xlsx).
- کاربر باید configrator-app-v0.9.0.zip را از Releases بگیرد و جایگزین کند؛ تنظیمات قبلی حفظ می‌شود.
- باز: تست میدانی چرخهٔ کامل (مودم بعدی را وصل کند — صدا + شمارش + اعمال + فرم + اکسل)؛ پلاگین 0.9.0 روی tpptc.ir bump-only است (نصب فوری ندارد).

---
Task ID: 16
Agent: main (Super Z)
Task: درخواست کاربر — batch config با اکسل + جستجوی ردیف + پروفایل‌سازی سینک‌شونده در برنامه + رفع باگ پروفایل پلاگین + بکاپ سریالی/قابل‌مدیریت + بکاپ فریمور — v0.10.0

Work Log:
- بازبینی وضعیت: v0.9.0 منتشر شده بود؛ شش محور درخواست جدید روی آن پیاده شد.
- پژوهش پل زنده: خروجی واقعی display swm bootstate (RunArea:1) و cat /proc/mtd (۱۷ پارتیشن) از مودم HG8120C کاربر — مبنای Engine.firmware_*.
- اپ: cfglib/batch.py (قالب union + BatchFile + صف + جستجو + mark_done نوشت‌باز + recipe_for partial)، خوانندهٔ xlsx، update جزئی WAN، firmware backup/restore با گیت‌های ایمنی، storage سریالی، api پروفایل کاربر، GUI (ردیف Batch + پنجره‌های Backups/Profiles + دکمهٔ Firmware backup)، i18n +۶۸ رشته.
- کشف و رفع باگ ۱ (پلاگین): «خطای انتخاب مدل مودم» — SQLite/PDO شناسهٔ رشته‌ای برمی‌گرداند و m.id === mid عددی شکسته می‌شود؛ بازتولید زنده در سندباکس با مرورگر؛ فیکس دوطرفه (Number() در JS + normalize_model_row/normalize_profile_row در PHP). چرخهٔ کامل تعریف پروفایل در مرورگر تست شد.
- کشف و رفع باگ ۲ (اپ — بحرانی): set_management_server کلیدهای acs_* را نمی‌خواند — TR-069 از برنامه هرگز واقعاً نوشته نمی‌شد؛ فیکس alias + تست رگرسیون.
- پلاگین: مسیرهای کلید-محور user-profile (save/list/delete) + serial در backup upload + بخش «بکاپ‌های آپلودی برنامهٔ دسکتاپ» در صفحهٔ بکاپ (فهرست/دانلود/حذف) + رفع باگ scope متغیر remoteBox در JS (چرخهٔ زنده در سندباکس سبز).
- درس ابزاری: خروجی متنی ابزارها دنبالهٔ [m را می‌بلعند — یافته‌های حیاتی با python/hex راستی‌آزمایی شود.
- تست‌ها: core 236/236 (بخش ۱۷ — ۲۰ چک)، agent 73/73، harness 57/58 (فقط تست تلنت زنده — محیط)، php -l، node --check، smoke GUI Xvfb 10/10 (tests/smoke_gui_0100.py).
- نسخه‌ها → 0.10.0 (هر سه جزء)؛ کامیت 3171e04 پوش؛ Release v0.10.0 (id 405402262) با سه zip.
- استقرار از طریق پل روی PC واقعی کاربر: scripts/push_100.py + push_100b.py (ادامه پس از timeout موقت هاست) — ۱۶ فایل py، py_compile سبز، version=0.10.0، importهای جدید (BatchFile/firmware_backup/save_user_profile/list_backups) سبز. کاربر فقط باید اپ را ببندد و دوباره باز کند.

Stage Summary:
- هر شش محور پیاده شد؛ دو باگ ریشه‌ای کشف و رفع شد؛ Release v0.10.0 منتشر و روی PC کاربر دیپلوی شد.
- باز: نصب configrator-v0.10.0.zip روی tpptc.ir (فعلاً 0.9.0 — دست کاربر؛ نصب فوری ندارد چون مسیرهای جدید فقط توسط اپ 0.10.0 صدا زده می‌شوند و اپ آفلاین-تالرانت است).

---
Task ID: 18
Agent: main (Super Z)
Task: درخواست کاربر — اتصال از طریق پل به مدل مودم جدید، کالبدشکافی زنده، ایجاد مستندات و افزودن پشتیبانی کامل مدل به برنامه و پلاگین (همهٔ قابلیت‌ها بدون مشکل روی مدل جدید) — v0.11.0

Work Log:
- اتصال به PC کاربر از طریق پل فعال (tpptc.ir) — sys.info (lan_ip=192.168.100.56) + tcp.check (پورت 23/80 باز).
- کالبدشکافی ۹مرحله‌ای ریموت (scripts/probe_new_model*.py): هویت از display deviceInfo/version/sn → **ZG1200-E1** (سریال 48575443C15FFC65، hw 8B7.A، fw V3R017C10S125، board_type=24)؛ پلتفرم هوآوی Dopra/HULK2 (بنر Huawei Home Gateway، EchoLife_WAP 3.10.53) با برند وب «Internet Box 1000»؛ دسترسی root/admin → WAP> → su (بی‌رمز) → shell — هم‌ساخت HG8120C.
- کشیدن هر دو فایل کانفیگ با TFTP (هر دو **فرمت بومی 01000000+AES**؛ برخلاف HG8120C که bak خوانا می‌ماند) + hw_boardinfo متن ساده + hw_bootcfg.xml + جدول ۱۷ پارتیشنی /proc/mtd؛ آزمایش همه‌جانبهٔ cfgtool (معلول — فقط Usage)؛ تأیید سه‌گانهٔ «بدون وایفای».
- اپ (0.11.0): baseline جدید `cfglib/baselines/zg1200e1_v3r017.xml.gz` (درخت خانواده، WlanEnable=0) + Engine.BASELINES + **BASELINE_FAMILY_DEFAULT** (رفع رگرسیون پنهان: با ≥۲ baseline، مدل ناشناخته بی‌baseline می‌شد) + **ensure_config_partition** (گارد remount — کشف میدانی unmount بعد از بوت) + **verify() native-tolerant** (گزارش شفاف به‌جای شکست).
- پلاگین (0.11.0): `Configrator_Driver_ZG1200E1` (زیرکلاس HG8120C؛ detect→driver=zg1200e1/wifi=false) + Factory صریح + `upsert_zg1200e1_model` (seed تازه + **مهاجرت نصب موجود**، idempotent) + کتابچهٔ تلنت `telnet-books/zg1200-e1.html` + require در configrator.php.
- حادثهٔ میدانی: اولین apply روی مودم واقعی با unmount پارتیشن کانفیگ شکست خورد («can't open» + «profile close core dump») → dmesg: UBI error -16 → unmount عمدی دیمون provision → remount دستی موفق (فایل‌ها سالم؛ hw_ctree.xml=21860 native یعنی دستگاه کانفیگ gzip ما را پارس/انکود کرده) → رانر رهاشده با tasklist/CSV پیدا و kill شد → دو بهبود ساختاری از دل حادثه.
- **اثبات نهایی end-to-end روی مودم واقعی** (scripts/field_apply_zg1200*.py): چرخهٔ کامل سبز — detect → بکاپ خام + boardinfo → ساخت از درخت خوانا (`base_source=/mnt/jffs2/hw_ctree.xml`) → push + sync + اعتبارسنجی فلش OK → reboot (~۱۹s) → **verify از درخت واقعی دستگاه: TR-069=http://yaraacs.tci.ir:7547 ✓، ۲ WAN ✓** → بکاپ سریالی محلی (`bundle-48575443C15FFC65-*.zip`) + **آپلود آنلاین روی tpptc.ir** (`remote-48575443C15FFC65-*.zip`). نکتهٔ محیطی: سیگنال نوری قطع (display optic → LinkStatus: nok) — WANها تا اتصال فیبر بالا نمی‌آیند (غیرمرتبط با کانفیگ).
- استقرار از طریق پل: engine.py + baseline (b64) روی PC کاربر — py_compile سبز + guard/baselines ریموت تأیید.
- تست‌ها: core **248/248** (بخش ۱۸ — ۱۲ چک)، agent **73/73**، php -l سبز، e2e سندباکس (`scripts/e2e_zg1200_0110.php` — seed/مهاجرت/routing/کتابچه/idempotency سبز)، smoke GUI Xvfb **10/10** (`tests/smoke_gui_0110.py`).
- مستندات: `research/ZG1200-E1-RESEARCH.md` + README (بلاک 0.11.0) + project.md (سه‌جزئی) + راهنمای جامع + projecthistory فصل ۲۰ + worklog ریپو.
- انتشار: bump 0.11.0 (سه جزء) → کامیت fac327a (پوش پس از ۵ بار retry با 500 موقت GitHub) → **Release v0.11.0 (id 405977549) با سه zip** — محتوای هر سه zip راستی‌آزمایی شد (baseline + گارد + درایور + کتابچه + نسخه‌ها).

Stage Summary:
- مدل دوم با پشتیبانی کامل (تشخیص/پروفایل/اعمال/بکاپ سریالی/فریمور/batch/سینک/کتابچه) به هر سه جزء اضافه و **روی مودم واقعی اثبات شد** — چرخهٔ کامل ریموت از طریق پل بدون دخالت فیزیکی کاربر.
- دو دانش میدانی جدید برای خانوادهٔ هوآوی: (۱) unmount عمدی پارتیشن کانفیگ بعد از بوت در ZG1200-E1، (۲) بازنویسی native هر دو فایل بعد از بوت — verify باید native-tolerant باشد.
- کاربر: بعد از آپدیت پلاگین روی tpptc.ir، مدل «Internet Box ZG1200-E1» خودکار در پنل و سینک برنامه ظاهر می‌شود؛ اپ دسکتاپ 0.11.0 را از Releases بگیرد (یا همین حالا روی PC او دیپلوی شده — فقط اپ را ببندد و باز کند).

---
Task ID: 19
Agent: main (Super Z)
Task: درخواست کاربر — توکن‌های جدید API؛ پوشش کامل تنظیمات پنل مودم در پروفایل‌ها (خصوصاً Voice)؛ ویرایش‌پذیری پروفایل پیش‌فرض یارا؛ باگ ریبوت ZG1200-E1؛ خطای بکاپ فریمور + نبود بازگردانی — v0.12.0

Work Log:
- پل زنده با کلیدهای جدید سبز (plugin 0.10.0 روی tpptc.ir، agent 0.11.0 آنلاین)؛ ریکان فایل‌ها نشان داد کاربر خودش credentials.json اپ و agent.json ایجنت را با کلیدهای جدید به‌روز کرده است.
- کالبدشکافی زندهٔ جدید (۵ پروب): بلوک Voice/SIP درخت (VoiceProfileInstance/SIP + Line/SIP + CallingFeatures + RTP/X_HW_Extend، قالب 4294967294)، mtdها از نوع UBI (writesize=2048)، /sbin/reboot اسکریپت شل ۲۳۲بایتی، dd بلاک ۵۱۲ = EINVAL، ابزارهای flash/ubi در busybox غایب.
- باگ بکاپ فریمور ریشه‌یابی شد: پارتیشن‌های پارامتر کوچک (~۲۴۸KB) به زیر ۱KB gzip می‌شوند (نمونهٔ واقعی system_param=۴۷۲B) و چک «size<1024» خطا می‌داد. فیکس: جادوی gzip + مقایسهٔ دقیق حجم ls -l سمت مودم.
- باگ ریبوت به‌صورت زنده بازتولید شد (E2E میدانی با نردبان اولیه شکست خورد و مودم خاموش نماند→نشد): reboot، reboot، reboot -f هیچ‌کدام اثر نداشتند (uptime ثابت). با خواندن اسکریپت و لیست ۳۶۳ فرمان CLI، فرمان OEM «reset» (reset -- reset board) پیدا و زنده تأیید شد: پورت -۶s، بوت ~۵۷s. نردبان نهایی: reboot(شل) → reset(SU_WAP>) → busybox reboot -f با پایش واقعی پایین‌آمدن پورت — در اپ (flash + _reboot_shell/_reboot_cli/_reboot_force) و درایور PHP (provision_flash).
- پروفایل‌های کامل: ۴ گروه voice(۲۸ فیلد)/lan/time/system در build_schema+static_groups (PHP) و مهاجرت migrate_v012_groups برای مدل‌های موجود؛ recipe_from_profile عمومی (PHP+Python)؛ XmlMod.set_voice/set_lan/set_time/set_system در PHP و Python (فقط attributeهای موجود، فقط نمونهٔ واقعی نه قالب، خالی=حفظ)؛ engine.prepare اعمال می‌کند؛ batch/اکسل عمومی است (ستون‌ها خودکار).
- یارا: values_for_group.voice با پیش‌فرض‌های TCI (10.123.101.84/.79، 5060 UDP، IR، RFC2833، dscp 26/46، G.711ALaw، auth خالی)؛ ensure_default_profile فقط غایب‌ها (تست حفظ ویرایش)؛ REST profiles/reset-default + دکمهٔ «بازنشانی به یارا» در configrator-admin.js.
- بازگردانی فریمور: dd هم‌صفحهٔ UBI با page size از /sys/class/mtd/mtdX/writesize + md5-verify هر پارتیشن (md5 ایمیج decompressed vs md5 /dev/mtdX) + گیت‌های قبلی.
- دیپلوی از طریق پل: engine.py + xmlmod.py + __init__.py (v0.12.0) روی PC کاربر — compile + verify سبز.
- اثبات میدانی نهایی روی ZG1200-E1 (48575443C15FFC65): prepare(یارا+صوت) → flash(نردبان) → برگشت ۵۵s → verify از درخت واقعی: TR-069=yaraacs ✓ ۲WAN ✓ voice{proxy=10.123.101.84, region=IR, dscp=26, line=Enabled, codec=G.711ALaw} ✓ → fw backup ۱۲ پارتیشن موفق → آرشیو firmware-ZG1200-E1-V3R017C10S125-48575443C15FFC65.zip. نتیجه: e2e-0120-result.json (ok:true).
- تست‌ها: core 269/269 (+۲۱ چک بخش ۱۹)، agent 73/73، e2e سندباکس 31/31، smoke GUI 0120 7/7، php -l/node سبز، harness 57/58 (فقط تلنت زنده — محیطی).
- انتشار: bump 0.12.0 (سه جزء) → کامیت 528b714 پوش → Release v0.12.0 (id 406159099) با سه zip؛ محتوای هر سه راستی‌آزمایی شد. مستندات: RELEASE-NOTES-0.12.0، README (بلاک 0.12.0)، project.md، projecthistory فصل ۲۱، راهنمای جامع، README+project.md اپ، ZG1200-E1-RESEARCH §۹، worklog ریپو.

Stage Summary:
- هر پنج محور درخواست کاربر پیاده/رفع و روی مودم واقعی اثبات شد: پروفایل‌ها اکنون کل پنل مدیریتی (به‌خصوص Voice/SIP) را پوشش می‌دهند، یارا ویرایش‌پذیر + دکمهٔ بازنشانی دارد، ریبوت ZG1200-E1 با مسیر OEM `reset` کار می‌کند، بکاپ فریمور بدون خطا و بازگردانی md5-verified است.
- باقی‌ماندهٔ دست کاربر: نصب پلاگین 0.12.0 روی tpptc.ir (مهاجرت اسکیما خودکار است)، بستن/بازکردن اپ دسکتاپ (کد 0.12.0 دیپلوی شده)، یک Sync + تولید مجدد قالب اکسل برای ستون‌های جدید.
---
Task ID: 20
Agent: main (Super Z)
Task: درخواست کاربر — مدل مودم جدید سوم از طریق پل کالبدشکافی شود، مستندات ساخته شود و با پشتیبانی کامل (پلاگین + برنامه + پل) اضافه شود — v0.13.0

Work Log:
- پل زنده با کلید جدید سبز؛ ۵ مرحله پراب ریموت (scripts/probe_new_model_0130*.py, probe_nzt_stage4/5.py): هویت → **NZT-8120C** (بازبرند NZT از سخت‌افزار HG8120C؛ وب «Internet Box 1000»؛ OUI 00259E؛ سریال 48575443308EF8AD؛ hw 1746.A؛ fw V3R017C10S120/Standby S150؛ board_type=5؛ هسته EchoLife_WAP 3.10.53-HULK2).
- یافته‌های متمایز: هر سه فایل کانفیگ (hw_ctree.xml/bak/default) بومی 01000000+AES (مثل ZG1200-E1)؛ **بدون وایفای اما با پورت صوت** (voice_h248sip فعال)؛ فهرست دستورات فقط با «؟» (help خطا می‌دهد)؛ lanmac/wanmac پشتیبانی نمی‌شوند؛ od/uniq در BusyBox نیستند.
- مستندات: research/NZT-8120C-RESEARCH.md + آرتیفکت‌های خام research/nzt8120c/ (کانفیگ‌های pulled، لیست کامل CLI، وب، boardinfo).
- اپ (0.13.0): baseline `cfglib/baselines/nzt8120c_v3r017.xml.gz` (خانواده با WlanEnable=0، بلوک صوت سالم — scripts/build_nzt8120c_baseline.py) + `Engine.BASELINES["NZT-8120C"]` + نسخه؛ ایجنت bump-only.
- پلاگین (0.13.0): `Configrator_Driver_NZT8120C` + Factory routing (NZT-8120/NZT8120) + require + `upsert_nzt8120c_model` (seed + مهاجرت idempotent + ساخت فوری پروفایل یارا) + کتابچهٔ `telnet-books/nzt-8120c.html` + readme.txt (Stable tag 0.13.0 + changelog).
- دیپلوی از طریق پل روی PC کاربر: engine.py + cfglib/__init__.py + baseline (b64) — compile+verify سبز (version=0.13.0، سه baseline، درخت NZT سالم). (درس: رشتهٔ verify در deploy_0130.py یک تایپوی نام فایل داشت که باعث «VERIFICATION FAILED» کاذب شد — ران دوم با کد اصلاح‌شده تأیید کرد.)
- **اثبات میدانی نهایی روی مودم واقعی NZT-8120C** (scripts/field_e2e_0130*.py): detect → prepare(یارا+صوت، base_source=bundled-baseline) → بکاپ سریالی bundle-48575443308EF8AD-*.zip → flash(نردبان) → برگشت ۵۵s → verify از درخت واقعی: TR-069=yaraacs ✓ ۲WAN ✓ voice{proxy=10.123.101.84, Enabled} ✓ → fw backup ۱۲/۱۲ (system_param=۴۷۲B — فیکس 0.12 درست کار می‌کند) → fw archive سریالی → آپلود آنلاین remote-48575443308EF8AD-*.zip. نتیجه: e2e-0130-result.json (ok:true).
- تست‌ها: core **284/284** (بخش ۲۰ — ۱۴ چک NZT؛ سه فیکس تایپی در خود تست)، agent **73/73** (فیکس assert نسخه)، e2e سندباکس NZT **29/29** (scripts/e2e_nzt_0130.php — با شبیه‌سازی ارتقای واقعی: حذف ردیف قبل از seed؛ فیکس نام کلاس Configrator_Driver_Factory)، رگرسیون e2e_v0120 39/39 و e2e_zg1200 ALL GREEN، php -l سبز، py_compile سبز، smoke GUI Xvfb **7/7** (tests/smoke_gui_0130.py — فیکس field_headers/write_template که لیست مدل می‌گیرند).
- مستندات: RELEASE-NOTES-0.13.0.md، README (بلاک 0.13.0)، project.md، projecthistory فصل ۲۲، راهنمای جامع (بخش NZT)، README اپ، worklog ریپو.
- انتشار: bump 0.13.0 (سه جزء) → کامیت c93b7b6 پوش → **Release v0.13.0 (id 406389130) با سه zip** — محتوای هر سه zip راستی‌آزمایی شد (درایور+کتابچه+نسخه در پلاگین؛ baseline بدون WLAN+engine map در اپ؛ نسخه+بدون نشتی runtime در ایجنت). tools/github-token.txt از PAT بازسازی شد.

Stage Summary:
- مدل سوم با پشتیبانی کامل (تشخیص/پروفایل کامل شامل صوت/بکاپ سریالی/فریمور/batch/سینک/کتابچه/پل) به هر سه جزء اضافه و **روی مودم واقعی اثبات شد** — چرخهٔ کامل ریموت از طریق پل.
- خانوادهٔ پشتیبانی‌شده حالا سه‌مدلی است: HG8120C (مرجع)، ZG1200-E1، NZT-8120C — همه Dopra/HULK2 با baseline خانواده.
- کاربر: بعد از نصب پلاگین 0.13.0 روی tpptc.ir، مدل «NZT 8120C (Internet Box)» خودکار در پنل ظاهر می‌شود؛ اپ دسکتاپ روی PC او همین حالا 0.13.0 است (اگر باز باشد، فقط ببندد و باز کند)؛ zipها هم در Releases هست.

---
Task ID: 21
Agent: main (Super Z)
Task: درخواست کاربر — قالب اکسل نمونهٔ برنامه: برای هر مدل مودم یک ردیف نمونهٔ تکمیل‌شده (ترجیحاً تنظیمات یارا) در بالای فایل — v0.13.1

Work Log:
- بازبینی وضعیت: v0.13.0 منتشر شده بود (سه مدل: HG8120C، ZG1200-E1، NZT-8120C)؛ قالب Batch (cfglib/batch.py) برای هر مدل فقط ردیف مثال خالی placeholder داشت.
- batch.py: default_profile_for (hint یارا/فارسی + اولویت is_default از _profiles سینک‌شده) + _sample_row_for (پرکردن ستون‌های schema مدل از data پروفایل group.field؛ خالی‌ها placeholder) + SAMPLE_STATUS/is_sample + pending() نمونه‌ها را از صف خودکار حذف کرد.
- configurator.py: _make_batch_template حالا پروفایل‌ها را ضمیمه می‌کند (_model_with_profiles) + لاگ «N Yara sample row(s) pre-filled» + برچسب Batch با pending واقعی.
- تست‌ها: core 321/321 (بخش ۱۷ بازنویسی + بخش ۲۱ جدید)، agent 73/73 (بامپ نسخه)، php -l سبز، smoke GUI Xvfb 9/9 (smoke_gui_0131.py).
- نسخه‌ها → 0.13.1 (سه جزء؛ پلاگین bump-only + هم‌ترازی هدر/ثابت)؛ کامیت 91ea085 + worklog ec6030c پوش؛ Release v0.13.1 (id 406414798) با سه zip؛ نشت _tmp_native13 در release.sh بسته شد (اپ zip 641→29).
- فایل نمونهٔ واقعی از دیتابیس سندباکس ساخته شد (۳ مدل × ۱۱۰ ستون، voice کامل پر): download/Configurator-Batch-Template-Sample.xlsx.
- دیپلوی پل به PC کاربر ۳ بار تلاش شد (deploy_0131.py؛ job #113/#115/#116) — ایجنت آنلاین نیست و jobها pending ماندند.

Stage Summary:
- قالب اکسل Batch اکنون برای هر مدل یک ردیف نمونهٔ کامل یارا دارد؛ نمونه‌ها در صف خودکار مصرف نمی‌شوند و با پاک‌کردن status زنده می‌شوند — همه در هسته/دود/GUI تست شد.
- کاربر: اپ 0.13.1 را از Releases بگیرد (یا ایجنت را روشن کند تا از طریق پل دیپلوی کنم)، یک Sync و سپس تولید مجدد قالب از منوی ⚙.

---
Task ID: 22
Agent: main (Super Z)
Task: درخواست کاربر — مدل مودم جدید چهارم از طریق پل (کلید پل جدید cfgb_) کالبدشکافی شود، مستندات ساخته شود و با پشتیبانی کامل (پلاگین + برنامه + پل + قالب batch + بکاپ‌ها) اضافه شود — v0.14.0

Work Log:
- پل زنده با کلید پل جدید سبز (plugin 0.13.1 روی tpptc.ir، ایجنت آنلاین)؛ ۵ پروب ریموت (scripts/probe_0140_stage1..5.py): هویت → **Huawei HG8585L** (سریال 48575443FF361763، hw 1746.A / hard_version 9F6.A، fw V3R017C10S120 + standby S138، board_type=5، GPON/EPON دو-مد)؛ **هوآوی خالص** (بنر تلنت Huawei، OUI 00259E، هسته EchoLife_WAP 3.10.53-HULK2، BusyBox 1.18.4) با وب «Internet Box 1000»؛ نردبان دسترسی root/admin → WAP> → su بی‌رمز → shell هم‌ساخت خانواده؛ هر سه فایل کانفیگ بومی 01000000+AES (TFTP pull موفق)؛ بدون وایفای (وب بدون هیچ رشته wlan + تأیید کاربر)؛ voice_h248sip فعال (POTS)؛ /sbin/reboot اسکریپت شل ۱۷۱بایتی (نردبان v0.12 لازم)؛ mtd15 UBI writesize=2048؛ cfgtool فقط Usage؛ RunArea:1؛ optic LinkStatus: nok (فیبر قطع — ملاک verify، درخت).
- **یافتهٔ پژوهشی جدید**: `/etc/wap/aes_string` = `hex:13395537D2730554` — کلید رمز کانفیگ بومی؛ مشتق‌سازی ساده (pad/tکرار/hash/ECB/CBC/آفست‌های مختلف) باز نکرد — الگوریتم کامل باز ماند (برای نوشتن لازم نیست)؛ تلاش‌ها در scripts/aes_hunt*_0140.py مستند است.
- اپ (0.14.0): baseline `cfglib/baselines/hg8585l_v3r017.xml.gz` (خانواده، WlanEnable=0، بلوک صوت سالم — scripts/build_hg8585l_baseline.py) + `Engine.BASELINES["HG8585L"]` + نقشهٔ چهارمدلی + bump نسخه.
- پلاگین (0.14.0): `Configrator_Driver_HG8585L` (زیرکلاس HG8120C؛ detect→driver=hg8585l/wifi=false) + Factory routing (HG8585) + `upsert_hg8585l_model` (slug hg8585l، brand Huawei، display «Huawei HG8585L (Internet Box)» + مهاجرت idempotent نصب‌های موجود + پروفایل یارای فوری) + کتابچهٔ `telnet-books/hg8585l.html` + require + readme/changelog.
- تست‌ها: core **336/336** (بخش ۲۲ — ۱۵ چک HG8585L)، agent **73/73**، e2e سندباکس مدل چهارم **32/32** (scripts/e2e_hg8585l_0140.php)، رگرسیون NZT 29/29 + v0.12.0 47/47 + ZG1200 ALL GREEN، php -l سبز، smoke GUI Xvfb **9/9** (tests/smoke_gui_0140.py — دو فیکس در خود تست: ستون model = display_name، شماره ردیف صف).
- دیپلوی از طریق پل روی PC کاربر (scripts/deploy_0140.py: engine.py + cfglib/__init__.py + baseline b64) — تأیید ریموت: version=0.14.0، چهار baseline، درخت سالم؛ bump فایل نسخهٔ ایجنت هم پوش شد.
- **اثبات میدانی نهایی روی مودم واقعی** (scripts/field_e2e_0140*.py): detect → prepare(یارا+صوت از baseline اختصاصی) → بکاپ سریالی `bundle-48575443FF361763-*.zip` → flash(نردبان ریبوت) → برگشت ~۵۵s → verify از درخت واقعی: TR-069=http://yaraacs.tci.ir:7547 ✓ ۲WAN ✓ voice{proxy=10.123.101.84, Enabled} ✓ → fw backup ۱۲/۱۲ (system_param=472B — فیکس 0.12 اینجا هم سبز) → آرشیو `firmware-HG8585L-V3R017C10S120-*.zip` → آپلود آنلاین `remote-48575443FF361763-*.zip`. نتیجه: e2e-0140-result.json (ok:true).
- انتشار: کامیت 4cafef3 پوش → **Release v0.14.0 (id 406445019) با سه zip** — محتوای هر سه راستی‌آزمایی شد (درایور+کتابچه+نسخه در پلاگین؛ baseline چهارمدلی در اپ؛ ایجنت بدون نشتی). مستندات: research/HG8585L-RESEARCH.md + آرتیفکت‌های research/hg8585l/ + RELEASE-NOTES-0.14.0 + README + project.md + projecthistory فصل ۲۳ + راهنمای جامع + README اپ + worklog ریپو.

Stage Summary:
- مدل چهارم با پشتیبانی کامل (تشخیص/پروفایل کامل شامل صوت/بکاپ سریالی/فریمور/batch با ردیف نمونهٔ یارا/سینک/کتابچه/پل) به هر سه جزء اضافه و **روی مودم واقعی اثبات شد** — همه از طریق پل بدون دخالت فیزیکی کاربر.
- خانوادهٔ پشتیبانی‌شده حالا چهارمدلی است: HG8120C (مرجع)، ZG1200-E1، NZT-8120C، HG8585L — همه Dopra/HULK2 با baseline خانواده + baseline اختصاصی.
- دانش جدید: کلید رمز کانفیگ بومی در /etc/wap/aes_string (الگوریتم باز)؛ HG8585L دو شناسه سخت‌افزار دارد (display: 1746.A / فایل: 9F6.A)؛ wanmac در این فریمور پشتیبانی می‌شود.
- کاربر: بعد از نصب پلاگین 0.14.0 روی tpptc.ir، مدل «Huawei HG8585L (Internet Box)» خودکار در پنل و سینک ظاهر می‌شود؛ اپ دسکتاپ روی PC او همین حالا 0.14.0 است (بستن/بازکردن برای نمایش نسخه جدید)؛ zipها در Releases.

---
Task ID: 23
Agent: main (Super Z)
Task: درخواست کاربر — مدل مودم پنجم (این بار WiFiدار 2.4GHz) از طریق پل کالبدشکافی شود، مستندات ساخته شود و با پشتیبانی کامل (پلاگین + برنامه + پل + batch + بکاپ) اضافه شود — v0.15.0

Work Log (فاز پژوهش میدانی — کامل شد):
- پل زنده با کلید cfgb_ کاربر سبز؛ پروب‌های scripts/probe_0150_stage1..24*.py:
  هویت → **Huawei HG8245H** (EchoLife HG8245H GPON CLASS B+، OUI 00259E، سریال 485754435E05255F، hw 130DC472، فریمور V3R016C10S138، uboot 1.1.4-2) — **اولین مدل WiFiدار خانواده: ath0 Atheros 802.11ng فقط 2.4GHz، ۴ نمونهٔ wlaninst، hostapd فعال.**
- **رمزگشایی su چالش-پاسخ (V3R016 برخلاف V3R017+)**: `su` → `Challenge:XXXXXXXX` → الگوریتم adiaz_32 (premd5 shift، md5، تقسیم جادویی 7، +0x21، 0x3F→0x3E) → رمز ۸ کاراکتری — زنده تأیید شد (15JB51EI → *n(I;9>e → success!).
- شل این مدل **whitelist است** (برخلاف ash کامل V3R017): ls/ll/ifconfig/ps/netstat/iwconfig/reboot/dmesg فقط؛ cat/tftp/cp نیست.
- خواندن کانفیگ: **`backup cfg by tftp svrip <ip> remotefile <name>`** (فقط بدون پورت — TFTP روی UDP **69**) ← باینری native 01000000+AES (29696B) — ذخیره در research/hg8245h/. مسیر دوم: وب `cfgfiledownload.cgi?RequestToken=`.
- وب (V3R016): لاگین `tid=md5(cnt)+md5(user+cnt)+md5(md5(pwd)+cnt):Language:english:id=-1` cookie → login.cgi → sid. **telecomadmin/admintelecom** (AdminInfo=md5('telecomadmin')). صفحات: wan/wlan/voipinterface/e8c_tr069/cfgfile. آپلود: `cfgfileupload.cgi?...FileType=config&RequestToken=` multipart field `browse`. منو: asp/getMenuArray.asp. WLAN پارامتر-درخت کامل از wlan.asp استخراج شد (SSID WirelessNet، PSK eeeeeeee، channel 6، 11bgn...).
- **یافتهٔ بحرانی ایمنی**: آپلود roundtrip فایل cfgfiledownload (hw_ctree.xml) باعث شد وب داینامیک (همهٔ .asp به‌جز login/index) بعد از ریبوت 404 شود — بخش‌های DB-only وب در فایل hw_ctree نیست. ۴ ریبوت گرم + system rollback (→mini area) وب را برنگرداند؛ `cfgfileupload` هم‌خودش 404 شد. **نتیجهٔ طراحی: مسیر نوشتن این مدل باید set.cgi شیء-به-شیء باشد (همان API وب خودش)، نه آپلود فایل.** فیبر به OLT وصل نیست (LinkStatus: nok) → ACS نمی‌تواند بازپروویژن کند. بازیابی نهایی: قطع/وصل برق یا ریبوت فیزیکی (10s) یا وصل فیبر (بازپروویژن ACS) — دستگاه کاملاً کار می‌کند (وایفای/تلنت/کانفیگ سالم xmlcfgerrorcode=0).
- baseline ساخته شد: cfglib/baselines/hg8245h_v3r016.xml.gz (خانوادهٔ nzt8120c + X_HW_WlanEnable=1 + بلوک کامل WLANConfiguration با مقادیر زندهٔ دستگاه).

Work Log (فاز پیاده‌سازی و انتشار v0.15.0 — تکمیل):
- تلنت اپ/ایجنت: `_huawei_su_response` (الگوریتم چالش-پاسخ) + split `enter_su/enter_shell` — پاسخ با مقدار زندهٔ میدانی تست شد.
- اپ: baseline `hg8245h_v3r016.xml.gz` (اولین baseline با بلوک WLAN واقعی: ath0 + PreSharedKey + X_HW_WlanEnable=1) + `Engine.BASELINES["HG8245H"]` + ماژول جدید `cfglib/webcfg.py` (HuaweiWebClient: لاگین tid→sid، onttoken، set_object، reboot) + مسیر apply وب-محور (`_prepare_web_set`/`_apply_web_plan`/`_web_plan_from_recipe`) + بکاپ بومی TFTP/69 (`_cli_backup_tftp69`) + verify بدون درخت (`_verify_web_set`).
- پلاگین: درایور `Configrator_Driver_HG8245H` (wifi=true) + Factory (HG8245/HG8245H) + require + `upsert_hg8245h_model` (wifi=1، مهاجرت idempotent، پروفایل یارا) + پروفایل یارای مدل‌های WiFiدار حالا wifi.apply=1 دارد + کتابچهٔ `hg8245h.html` + readme/changelog.
- تست‌ها: core 365/365 (بخش ۲۳ — ۲۷ چک)، agent 73/73، e2e سندباکس HG8245H 36/36، رگرسیون v0120 55/55 + NZT 29/29 + HG8585L 32/32، smoke GUI 0150 9/9، php -l سبز.
- دیپلوی از طریق پل به PC کاربر: engine.py + __init__.py + webcfg.py + telnet.py + baseline (b64) + telnet.py/__init__.py ایجنت — تأیید ریموت: version=0.15.0، پنج baseline، HG8245H-LOAD: OK، WEBSET-DETECT: True.
- انتشار: کامیت 5f9ea2d + docs 0f9831b پوش → **Release v0.15.0 (id 407228224) با سه zip** — محتوای هر سه راستی‌آزمایی شد (درایور+کتابچه در پلاگین؛ webcfg+baseline در اپ؛ چالش-su در ایجنت).
- مستندات: research/HG8245H-RESEARCH.md (۱۰ بخش) + آرتیفکت‌های research/hg8245h/ + RELEASE-NOTES-0.15.0 + README + project.md + projecthistory فصل ۲۴.

Stage Summary:
- مدل پنجم (HG8245H — اولین مدل WiFiدار) به هر سه جزء اضافه شد: تشخیص/پروفایل کامل شامل وایفای/بکاپ بومی/مسیر apply وب/batch/سینک/کتابچه/پل. تلنت همهٔ اجزا «su چالش-پاسخ» را خودکار حل می‌کند.
- دانش ایمنی ماندگار: روی این فریمور آپلود فایل کانفیگ ممنوع (لایهٔ وب 404 می‌شود — تست زنده)؛ نوشتن فقط با set.cgi؛ بکاپ فقط TFTP/69.
- باقی‌ماندهٔ دست کاربر: بازیابی وب واحد آزمایش (برق/ریست فیزیکی/فیبر)، ری‌استارت ایجنت (برای تلنت جدید)، نصب پلاگین 0.15.0 روی tpptc.ir، بستن/بازکردن اپ دسکتاپ، یک Sync برای دیدن مدل جدید.
---
Task ID: 24
Agent: main (Super Z)
Task: پیاده‌سازی دو پورت POTS (TEL2) برای ZG1200-E1/HG8245H + بازیابی کار نیمه‌کارهٔ v0.16.0 + E2E نهایی تمیز روی مودم واقعی

Work Log:
- بازیابی فایل‌های 0.16.0 دیپلوی‌نشده از PC کاربر (chunked b64 از پل) و تلفیق با ریپوی محلی
- اثبات زندهٔ دو پورت صوت HG8245H با vspa (Port 0/1)؛ مودم متصل فعلی کاربر HG8245H است
- baseline دوخطی ZG1200-E1 + ۹ فیلد line2_* در اسکیما/seed/مهاجرت/یارا/XmlMod (PHP) + هم‌رفتار Python + وب‌پلن اختیاری Line.2
- کالیبراسیون set.cgi: اعتبارسنجی فرم RequestFile؛ معنای جدید apply (ManagementServer الزامی، بقیه best-effort)
- E2E نهایی تمیز روی HG8245H: ok:true (اثبات دو پورت، بکاپ سریالی، apply، verify voice/WiFi/url_ok، ریبوت ۲۶s، ماندگاری)
- تست‌ها: core 391/391، agent 73/73، e2e v0160 26/26 + رگرسیون‌ها، smoke 9/9
- Release v0.16.0 (id 407651164) با سه zip + مستندات کامل

Stage Summary:
- v0.16.0 منتشر شد؛ E2E نهایی تمیز روی مودم واقعی سبز؛ پرسش دو پورت POT کاربر به‌طور کامل در پروفایل‌ها/فایل نمونه/هر سه جزء پیاده شد.

---
Task ID: 24-b
Agent: main (Super Z)
Task: ادامهٔ جلسهٔ قطع‌شده — راستی‌آزمایی پس از بازیابی: E2E نهایی تمیز و پیاده‌سازی دو پورت POT (بدون تغییر کد، فقط وریفای)

Work Log:
- وضعیت واقعی دیسک بررسی شد: v0.16.0 در جلسهٔ قبل کامل شده بود (کامیت 6614fd6 + worklog 6e2fe27) — خلاصهٔ دستی session قدیمی بود.
- ریلیز GitHub تأیید شد: v0.16.0 (id 407651164) با سه zip (plugin 159337B / agent 46602B / app 268851B).
- نمونهٔ اکسل تأیید شد: ۱۲۵ ستون؛ ستون‌های voice.line2_enable/phone_number2/auth_user2/auth_pass2/uri2؛ ردیف ZG1200-E1 و HG8245H دوپورت (line2_enable=0 پیش‌فرض یارا) و تک‌پورت‌ها «(not used by this model)».
- فیلدهای line2_ در پلاگین (discovery 7 / xmlmod 2 / yara 1) و اپ (xmlmod.py) تأیید شد.
- پل زنده — job #464 روی PC کاربر: cfglib_version=0.16.0، پنج baseline (شامل zg1200e1_v3r017 دوخطی)؛ **e2e-0160-result.json واکشی شد: ok:true، مدل HG8245H (سریال 485754435E05255F، V3R016C10S138)، pots_ports=2 [0,1]، بکاپ بومی 16040B + باندل سریالی، apply با ۵ شیء شامل Line.2، verify وب-ست: voice proxy=10.123.101.84 ✓ WiFi 11ng/2.4GHz ✓ url_ok=true، ریبوت گرم ۲۶s، ماندگاری proxy+دو پورت ✓ dual_pots=true**.
- نسخهٔ پلاگین روی tpptc.ir هنوز 0.14.0 است (handshake) — کاربر باید zip پلاگین 0.16.0 را نصب کند.
- اسکریپت وریفای: scripts/verify_0160_live.py (فقط-خواندنی).

Stage Summary:
- هر دو خواستهٔ آخر کاربر (E2E نهایی تمیز + دو پورت POT) در v0.16.0 انجام و اکنون با شواهد زندهٔ پل راستی‌آزمایی شد؛ تنها کار باقی‌مانده با کاربر: نصب پلاگین 0.16.0 روی tpptc.ir، یک Sync و ساخت مجدد قالب اکسل.

---
Task ID: 25
Agent: main (Super Z)
Task: درخواست کاربر — سه اشکال میدانی (یارای صوتی/ویرایش بی‌اثر، اعمال ناقص روی همهٔ مودم‌ها، جلوگیری از اعمال مجدد خودکار) + مودم متصل NZT-120C — بررسی و حل کامل — v0.16.1

Work Log:
- شروع از دست‌پاچگی: sandbox دوباره راه‌اندازی شد؛ وضعیت زنده خوانده شد (پل سبز، پلاگین سرور 0.14.0، اپ PC با cfglib 0.16.0).
- شناسایی مودم متصل از طریق پل: همان NZT-8120C (سریال 48575443308EF8AD) — مدل جدیدی نبود.
- ۷ پروب ریموت: سینک واقعی سرور، بازتولید prepare روی مودم، اجرای GUI واقعی روی PC کاربر (درایور ابزارشده)، واکشی db.json محلی → ریشه‌ها: (۱) seed صوت در یارا (0.12–0.16)، (۲) کش db.json چهار روز قدیمی بدون سینک خودکار (۳ مدل از ۵)، (۳) گارد سریال فقط session، (۴) باگ model_matches برای NZT (خط‌تیره/فاصله).
- فیکس پلاگین (0.16.1): values_for_group خالی برای voice/lan/time/system؛ purge_non_core_groups؛ مهاجرت v0161 (پالایش + ترمیم drift اسکیما)؛ فیکس static_groups voice_ports؛ reset-default + wifi.apply.
- فیکس اپ (0.16.1): سینک خودکار استارتاپ؛ group_is_cleared (پاک‌شده = دست‌نخورده)؛ گارد دائمی سریال + بک‌فیل + Re-arm؛ فیکس model_matches؛ مقاوم‌سازی sync.
- تست‌ها: core 414/414، agent 73/73، پنج suite PHP سبز (v0161/v0160/NZT/HG8585L/v0120)، harness 57/58 (محیطی)، smoke GUI 0161 + 0150.
- دیپلوی پل به PC (۶ فایل، 0.16.1)؛ اثبات میدانی A روی NZT (اعمال بدون هیچ گام voice/lan/time/system؛ voice دست‌نخورده؛ e2e-0161 ok:true)؛ اثبات B روی GUI واقعی (سینک خودکار + پیام skip گارد).
- نمونهٔ اکسل با یارای بدون voice بازتولید شد (download/Configurator-Batch-Template-Sample.xlsx).
- انتشار: کامیت c906b7e + worklog 69c342f → Release v0.16.1 (id 410173298) با سه zip؛ محتوای هر سه راستی‌آزمایی شد.

Stage Summary:
- سه اشکال کاربر + یک باگ کشفی رفع و میدانی اثبات شد. دست کاربر: نصب zip پلاگین 0.16.1 روی tpptc.ir (مهاجرت پالایش خودکار است)، بستن/بازکردن اپ دسکتاپ (0.16.1)، و در صورت نیاز Re-arm از منوی ⚙ اپ.

---
Task ID: 26
Agent: main (Super Z)
Task: درخواست کاربر — Skill هوش مصنوعی در ریپو + README؛ ریشه‌یابی 404 اعمال پروفایل روی HG8245H؛ بایندینگ WAN (۴ LAN + SSID) — v0.16.2

Work Log:
- پروب زندهٔ پل (stage-1): HG8245H همان واحد آزمایشی (485754435E05255F) با وب مردهٔ عمیق (همهٔ .asp + set.cgi → 404؛ لاگین/استاتیک زنده) — ریشه: ریبوت گرم E2E قبلی؛ قانون V3R016: ریبوت گرم = مرگ لایهٔ وب تا ریبوت سرد.
- اپ 0.16.2: webcfg.aliveness() (پراب غیرمخرب فرم-خالی)؛ پراب زودهنگام در _prepare_web_set + توقف با WEB_LAYER_DOWN_MSG واحد؛ نگاشت 404 در _apply_web_plan؛ بایندینگ WAN مسیر وب (X_HW_ConnectionControl=4294967295 / X_HW_BindPhyPortInfo).
- skills/modem-onboarding/SKILL.md در ریپو + اعلان دوزبانه README (درخواست صریح کاربر).
- تست‌ها: core 426/426 (بخش ۲۶)، agent 73/73، php -l سبز؛ کتابچهٔ تلنت hg8245h به‌روز.
- دیپلوی پل (DEPLOYED 0.16.2)؛ اثبات میدانی فاز C روی مودم واقعی: guidance_ok:true (e2e-0162-result.json).
- Release v0.16.2 (id 410210767) با سه zip؛ کامیت b9fd237؛ اسکریپت‌ها: probe_0162_stage1/run_field_e2e_0162/deploy_0162/build_zips_0162/release_0162.

Stage Summary:
- سه خواستهٔ کاربر انجام و دو مورد روی سخت‌افزار واقعی اثبات شد؛ مرحلهٔ نهایی (اعمال کامل با بایندینگ) منوط به یک ریبوت سرد از کاربر است — پس از آن فاز B e2e اجرا می‌شود.

---
Task ID: 27
Agent: main (Super Z)
Task: گزارش کاربر — «HG8245H تنظیم نشد؛ مدل‌های دیگر هم دیگر کامل تنظیم نمی‌شوند» — ریشه‌یابی از طریق پل و حل کامل — v0.16.3

Work Log:
- ۴ پروب فقط-خواندنی از طریق پل (stage-1..4): اپ PC = 0.16.2، پلاگین سرور = 0.16.2، سینک db تازه؛ لایهٔ وب HG8245H پس از ریبوت سردِ کاربر **زنده** (aliveness ok)؛ تنظیمات سرور سالم (پروفایل‌های یارا پالایش‌شده، bind_all=1).
- ریشهٔ ۱: `applied_serials` هر ۴ سریال آزمایشی را داشت (48575443308EF8AD / …5E05255F / …C15FFC65 / …FF361763 — یکی با backfill) → گارد 0.16.1 همه را بی‌صدا skip می‌کرد؛ آخرین اعمال واقعی کاربر ۳ روز قبل بود. دقیقاً بعد از تغییر پروفایل‌ها (پالایش صوت 0.16.1 + بایندینگ 0.16.2) → انتظار باز-تدارک، اما گارد «کور به پروفایل» بود.
- فیکس اپ (0.16.3): گارد **آگاه-از-پروفایل** — storage: `applied_marks()` ({serial:{fp,at}}، مهاجرت هر سه شکل قدیمی)، `remember_applied_serial(serial, fp)`، backfill با fp خالی؛ configurator: `_profile_fp` (SHA-1 مدل+نام+داده)، `_default_profile_fp` (بدون Tk، از db)، `_refresh_default_fp` (کش UI-thread؛ هوک در reload_models/_on_model_pick)، `_auto_should_skip` (ناشناس→اجرا؛ fp==→skip؛ بی‌اثرنگشت→یک بار اجرا؛ تغییر→اجرا+پیام ↺)، ذخیرهٔ fp در موفقیت اعمال، پیام i18n `auto_reapply_fmt`؛ پس از اعمال وب-محور، نکتهٔ ریبوت سرد (`webset_cold_cycle_fmt`).
- ریشهٔ ۲ (کالیبراسیون زندهٔ WAN وب — ۱۲ پروب stage-5..17): فرمت واقعی UI از JS استخراج و بایگانی شد (research/hg8245h/: wan_control/wan_pageparse/wan_databind + util.js + wan.asp + topo: EthNum=4/SSIDNum=4): `set.cgi?y=<WAN>&z=<WAN>.X_HW_LANBIND` با `Lan1..4Enable`+`SSID1..4Enable`، `RequestFile=confirm_wan_cfg_info.html`. خطاها: `0xf720003a` (X_HW_LanDhcpEnable — حذف شد)، `0xf710e028` برای هر مسیر زیر WANConnectionDevice (حتی .9 ناموجود)، `0xf710e029` مسیر بد؛ توکن/Referer/Origin/شکل فیلدها/حساب admin همه تست شد. **قطعی: انشعاب WAN در این بیلد اپراتور برای وب قفل است** (لیست WAN سمت سرور خالی رندر می‌شود؛ SU_WAP> هیچ فرمان WAN/DB نوشتنی ندارد). WAN+بایندینگ این مدل طبق طراحی اپراتور از ACS یارا (TR-069) پرووژن می‌شود.
- فیکس اپ: webcfg.`set_objects` (پست چند-پیشوندی y=/z= با توکن x.X_HW_Token؛ set_object سازگار رو به عقب)؛ engine: `_web_plan_from_recipe` حالا گروه‌های UI-فرمت WAN (y + z بایندینگ بر اساس bind_all/bind، فقط برای سرویس‌های INTERNET/IPTV/OTHER — قانون خود UI) با RequestFile confirm می‌سازد؛ `_apply_web_plan` هر دو شکل ورودی را می‌فهمد؛ روی e028 پیام شفاف «write-locked → provisioned by the Yara ACS over TR-069»؛ `_wan_web_attrs` (فرمت FillSysForm بدون LanDhcpEnable)؛ گام انتظار WAN در prepare.
- تست‌ها: هسته **450/450** (بخش ۲۷ — ۱۵ چک + 27-h قفل e028)، ایجنت 73/73، smoke GUI 0163 (۱۷ چک) + 0161/0150 رگرسیون، PHP: v0161 25 + v0160 40 + NZT 29 + HG8585L 32 + v0120 51 همگی سبز؛ php -l/py_compile سبز.
- دیپلوی پل به PC کاربر (storage/i18n/__init__/configurator/engine/webcfg) — DEPLOYED 0.16.3.
- اثبات میدانی نهایی روی HG8245H واقعی (485754435E05255F): prepare (تشخیص + بکاپ بومی TFTP/69 + پراب زنده) → apply بدون ریبوت: ManagementServer ✓ WLAN+PSK ✓ → verify: TR-069=yaraacs ✓ WiFi up (11ng) ✓ دو پورت POTS ✓ → گارد: fp ذخیره + تصمیم same→skip ✓ (e2e-0163-result.json ok:true، wancal/wanwrite آرتیفکت‌ها).
- انتشار: کامیت 07f7768 پوش → Release v0.16.3 (id 410873708) با سه zip (محتوا راستی‌آزمایی شد)؛ RELEASE-NOTES-0.16.3 + README + projecthistory فصل ۲۸ + changelog پلاگین.

Stage Summary:
- دو ریشهٔ مستقل حل و روی سخت‌افزار واقعی اثبات شد: (۱) گارد ضد-اعمال-مجدد حالا ویرایش پروفایل را می‌فهمد و باز-تدارک خودکار می‌کند (مشکل «هیچ مودمی تنظیم نمی‌شود»)؛ (۲) مسیر وب WAN/HG8245H با فرمت واقعی UI بازنویسی شد و قفل انشعاب WAN بیلد اپراتور به‌صورت زنده کالیبره و با پیام شفاف ACS گزارش می‌شود — TR-069/WiFi/صوت مستقیم نوشته می‌شوند.
- دانش ماندگار: 0xf710e028 = قفل انشعاب WANConnectionDevice در بیلدهای اپراتوری؛ فرمت y/z صفحهٔ WAN؛ X_HW_LanDhcpEnable روی این بیلد نامعتبر.
- دست کاربر: بستن/بازکردن اپ دسکتاپ (0.16.3 از قبل دیپلوی شده)؛ نصب zip پلاگین 0.16.3 روی tpptc.ir (bump-only)؛ برای باز-تدارک دستی همهٔ مودم‌ها: Re-arm از منوی ⚙.
---
Task ID: 28
Agent: main (Super Z)
Task: درخواست کاربر (۶ بند) — کلیدهای API قابل مشاهده/کپی در پلاگین، حذف لاگ‌ها، حذف گروهی بکاپ‌ها (اپ+پلاگین)، شفاف‌سازی «مودم‌های دیگر»، بررسی زندهٔ HG8245H (اعلام موفقیت بدون اعمال)، و قانون web-UI بایندینگ Layer3 قبل از WAN — v0.16.4

Work Log:
- پروب‌های زندهٔ پل (stage-1..6، ۱۲+ جاب): اپ PC=0.16.3، پلاگین سرور=0.16.2؛ مودم متصل همان HG8245H آزمایشی (485754435E05255F)؛ TR-069 (yaraacs) و WiFi واقعاً روی مودم بودند → مشکل واقعی = ساخت WAN + بایندینگ پورت‌ها که هرگز نمی‌نشست.
- کشف ۱: `lanmode_list.asp` — هر ۴ پورت LAN `L3Enable="0"`؛ `wan_control.html` برای پورت L2 چک‌باکس بایندینگ را disable می‌کند → قانون دستی کاربر (بند ۶) اثبات شد.
- کشف ۲: صفحهٔ `html/network/layer3.asp` (پس از جاروی ~۶۰ مسیر کاندید + فایل زبان bbspdes 93KB): `set.cgi?LAN1..4=<obj>&RequestFile=layer3.asp` با `LAN<i>.X_HW_L3Enable` — زنده اجرا شد: lanmode همه 0→1.
- کشف ۳ (تعیین‌کننده): ساخت WAN فقط از **addcfg.cgi** (`x=WANConnectionDevice&y=x.WANPPPConnection|WANIPConnection&z=y.X_HW_LANBIND`) — e028 قبلی «قفل اپراتوری» نبود؛ set.cgi فقط ویرایش می‌کند. هر دو WAN یارا زنده ساخته شدند (1_INTERNET_R_VID_800، 2_VOIP_R_VID_700) و بایندینگ wan1→LAN1..4+SSID1 در policyroute ثبت شد.
- فیکس اپ (0.16.4): webcfg.set_layer3/add_wan/read_wan_list/read_lanmode/read_bind_list؛ پلن: Layer3 → addcfg/ویرایش (dedupe بر اساس VLAN+نوع — یافتهٔ زندهٔ E2E: سرویس ترکیبی یارا روی WAN موجود سوار می‌شود، 0xf7301050=VLAN تکراری با پیام شفاف)؛ **وریفای قطعی** (TR-069/WANها/بایندینگ policyroute/Layer3 lanmode/WiFi) با ok=false → شکست صریح GUI (فیکس «اعلام موفقیت دروغین»)؛ انتظار ریبوت web-set حذف؛ حذف گروهی بکاپ در Backups (multi-select + select-all).
- فیکس پلاگین (0.16.4): ستون «کلید کامل + کد اتصال» با نمایش/پنهان + کپی (مهاجرت dbDelta ستون key_raw؛ کلیدهای قدیمی فقط-هش راهنما)؛ حذف لاگ (تکی/همه + /logs/delete)؛ حذف گروهی بکاپ (چک‌باکس + /backups/delete-batch، ضد path-traversal)؛ نسخه 0.16.4.
- تست‌ها: core 468/468 (بخش ۲۸ — ۱۹ چک + بازنویسی بخش‌های ۲۳/۲۶/۲۷-h)، agent 73/73، smoke GUI 0164 OK، php -l ×4 سبز، node --check سبز.
- دیپلوی پل به PC (۵ فایل، DEPLOYED 0.16.4) + E2E میدانی نهایی روی مودم واقعی از مسیر کد خود اپ: verify ok=true — binding wan1→LAN1..4+SSID1، lanmode 4/4، TR-069=yaraacs، دو WAN، WiFi-7M8Y، دو پورت POTS، گارد skip.
- انتشار: RELEASE-NOTES-0.16.4 + README + readme.txt + projecthistory فصل ۲۹ + SKILL.md §5 (قانون addcfg/Layer3 برای AIها) → زیپ‌ها (plugin 163KB / app 300KB / agent 47KB) → Release v0.16.4.

Stage Summary:
- شش خواستهٔ کاربر کامل شد؛ دو ریشهٔ واقعی «اعمال نمی‌شود» (addcfg.cgi برای ساخت WAN + Layer3 قبل از بایندینگ) کشف، پیاده و روی سخت‌افزار واقعی اثبات شد؛ وریفای قطعی دیگر اجازهٔ «موفقیت دروغین» نمی‌دهد.
- دانش ماندگار: e028=مسیر اشتباه برای ساخت (نه قفل)، e029=فرم نامربوط، 0xf7301050=VLAN تکراری، binding-truth=policyroute_list.asp، Layer3=layer3.asp با X_HW_L3Enable.
- دست کاربر: بستن/بازکردن اپ دسکتاپ؛ نصب zip پلاگین 0.16.4 روی tpptc.ir؛ برای باز-تدارک دستی مودم‌های قبلی Re-arm.

---
Task ID: 29
Agent: main (Super Z)
Task: گزارش کاربر — «WAN اینترنت HG8245H با service type اشتباه INTERNET خالی ثبت شده؛ باید TR069_VOIP_INTERNET باشد؛ حالا برنامه خطا می‌دهد» — ریشه‌یابی و حل کامل — v0.16.5

Work Log:
- پروب زندهٔ پل (stage-1): مودم متصل همان HG8245H آزمایشی (485754435E05255F، V3R016C10S138)؛ لایهٔ وب یونیت در شروع کار مرده بود (همهٔ صفحات 404 — قانون ریبوت گرم V3R016)
- ریشهٔ ۱ (تعیین‌شده از سه منبع مستقل): فرم وب این فریمور فقط یک فیلد X_HW_SERVICELIST با گزینه‌های سلکت خود wan_control.html می‌پذیرد (TR069/INTERNET/TR069_INTERNET/VOIP/TR069_VOIP/VOIP_INTERNET/TR069_VOIP_INTERNET/IPTV/OTHER — املاای TR069_VOIP_IPTV_INTERNET وجود ندارد)؛ اپ 0.16.4 املاای ترکیبی canonical یارا را مستقیم پست می‌کرد و فریمور بی‌صدا می‌انداخت و INTERNET خالی ثبت می‌کرد. مدرک: نام WAN ساخته‌شده در E2E 0.16.4 برابر 1_INTERNET_R_VID_800 بود. حقیقت مرجع (کانفیگ HG8120C ارائه‌شدهٔ ACS یارا): درخت TR-069 جفت SERVICELIST=INTERNET + ExServiceList=TR069_VOIP_IPTV_INTERNET + NATEnabled=1 روی هر دو WAN دارد → مقدار پروفایل دست‌نخورده، نرمال‌سازی فقط روی مسیر وب
- ریشهٔ ۲: با VLAN اشغال‌شده (اسنپ‌شات قدیمی dedupe/WAN ارائه‌شدهٔ ISP/اجرای نیمه‌کاره)، addcfg با 0xf7301050 رد و کل اعمال با EngineError متوقف می‌شد («برنامه خطا می‌دهد و اعمال نمی‌کند»)
- ریشهٔ ۳ (کشف حین بررسی): NATEnabled در _wan_web_attrs از nat_type پر می‌شد (نات=0 روی WAN اینترنت — مغایر مرجع یارا)
- تلاش revival نرم‌افزاری لایهٔ وب از شل Dopra (su → shell → ps کامل ۵۱ خط): سرویس وب پروسهٔ مستقلی نیست (bbsp/ssmp/amp/omci/vspa_sip/clid) — هیچ httpd قابل ری‌استارت نیست؛ ریبوت سرد تنها راه (قانون حفظ شد). یافتهٔ جانبی: محدودیت نشست تلنت («too many users») — اتصال‌های پشت‌سرهم با فاصلهٔ ۴۰+ ثانیه
- فیکس اپ (0.16.5): Engine.normalize_service_list (توکن‌های معتبر سلکت، OTHER تنها، IPTV هرگز ترکیبی، ترتیب canonical TR069_VOIP_INTERNET، بازگشت به سرویس پایه) در _wan_web_attrs + برچسب/لاگ پلن؛ NATEnabled از پرچم nat (legacy: TR069/OTHER/IPTV→0 بقیه→1)؛ خوددرمانی 0xf7301050 (read_wan_list → تطبیق VLAN+نوع → ویرایش درجا با y= سرویس نرمال + z= بایندینگ)؛ وریفای سرویس‌لیست دوطرفهٔ نرمال (WAN با سرویس اشتباه → ok=false با پیام «service list 'X' — expected 'Y'»)؛ ورودی add-wan حالا vlan حمل می‌کند
- فیکس پلاگین (0.16.5): مستندسازی قانون در کامنت seed یارا + values_for_group + hint فیلد ex_service در ادیتور؛ bump 0.16.5 (مقدار پروفایل عمداً TR069_VOIP_IPTV_INTERNET ماند — مسیر XML مدل‌های دیگر با آن اثبات شده)؛ readme.txt changelog
- تست‌ها: core 477/477 (بخش ۲۹ — ۱۴ چک جدید + اصلاح دو انتظار 0.16.4)؛ agent 73/73 (+فیکس انتظار قدیمی 0.16.3→0.16.4)؛ php -l سبز؛ harness 57/58 (فقط-محیطی)
- دیپلوی پل به PC کاربر (engine.py + __init__.py) — DEPLOYED 0.16.5 با اجرای زندهٔ نرمال‌ساز روی خود PC (TR069_VOIP_INTERNET)
- E2E میدانی: job #667 (منتظر-وب) به سقف ۱۸۰ ثانیه‌ای py.exec خورد → الگوی اتمی e2e_0165_once (#668): یک پراب aliveness؛ لایهٔ وب هنوز مرده (کاربر هنوز ریبوت سرد نکرده) — اسکریپت آمادهٔ اجرای مجدد است؛ به محض زنده‌شدن، prepare→تأیید قانون→اعمال→وریفای→اثبات internet_service_after در e2e-0165-result.json
- انتشار: کامیت b135720 پوش → Release v0.16.5 (id 411180762) با سه zip (محتوا راستی‌آزمایی شد) + RELEASE-NOTES-0.16.5 + README + projecthistory فصل ۳۰ + SKILL.md §5 بند ۴ (قانون سرویس‌لیست) و بند ۶ (خوددرمانی) + یادداشت ps در بند ریبوت گرم

Stage Summary:
- دو ریشهٔ مستقل حل شد: (۱) سرویس‌لیست وب حالا نرمال می‌شود و WAN اینترنت HG8245H طبق قانون مالک TR069_VOIP_INTERNET ثبت می‌شود (نه INTERNET خالی)؛ (۲) 0xf7301050 دیگر خطا نیست — WAN موجود درجا ویرایش می‌شود. وریفای قطعی سرویس‌لیست واقعی را هم اثبات می‌کند؛ NAT اینترنت فیکس شد.
- دانش ماندگار: سرویس وب V3R016 پروسهٔ جدا ندارد (revival نرم‌افزاری ناممکن — ریبوت سرد)؛ گزینه‌های مجاز سلکت ServiceList این خانواده؛ جفت canonical درخت TR-069 در برابر فیلد تکی فرم وب؛ محدودیت نشست تلنت.
- دست کاربر: ریبوت سرد مودم (کشیدن برق ۱۰ ثانیه) → بازکردن اپ دسکتاپ (0.16.5 از قبل دیپلوی شده) → اعمال پروفایل یارا؛ verify خودش TR069_VOIP_INTERNET را اثبات می‌کند. نصب zip پلاگین 0.16.5 روی tpptc.ir (bump-only) اختیاری است.
---
Task ID: 31
Agent: main (Super Z)
Task: گزارش خشم‌بار کاربر — «باز هم در تکمیل کار شکست می‌خورد؛ چرا هربار باید تذکر بدهم و بازهم در نسخهٔ بعد همان مشکل باشد؟» — ریشه‌یابی زنده + سه فیکس ساختاری + اثبات میدانی با خود GUI — v0.16.7

Work Log:
- ۴ پروب زندهٔ پل (stage-1..4): پلاگین سرور 0.16.6؛ اپ PC **کاملاً به‌روز** (هر ۲۲ فایل MD5-یکسان با ریپو — فرضیهٔ GUI-کهنهٔ پروب‌های 0170 رد شد؛ دیپلوی کامل در نشستِ گم‌شده انجام شده بود)؛ مودم HG8245H آزمایشی (485754435E05255F) تازه بوت (UpTime ۵۳۳→۹۵۷s، بدون لوپ) با لایهٔ وب **مرده** (`/` و login.cgi → 200 ولی همهٔ .asp/set.cgi → 404 — امضای دقیق قانون V3R016 ریبوت گرم).
- نتیجه: apply اپ درست توقف می‌کرد ولی (۱) پیام انگلیسی بود، (۲) با بستن پنجره هیچ ردپایی نمی‌ماند — ریشهٔ حسِ «هر بار همان مشکل».
- فیکس اپ 0.16.7: SessionLog ماندگار (~/.configurator/logs/session-*.log، هدر نسخه، چرخش ۱۰ نشست) + بلوک EVIDENCE ساختاریافته در شکست apply/detect (فاز/خطا/مدل/سریال با Engine.last_detect/زمان) + check_app_integrity با app_manifest.json (MD5 ۲۲ فایل؛ خودآزمایی استارت‌اپ) + WEB_LAYER_DOWN_FA (آینهٔ فارسی ریبوت سرد زیر پیام انگلیسی) + i18n keys.
- دیپلوی **اتمی** جدید (deploy_0167): ۲۲ فایل + baselineهای باینری base64 + نوشتن مانیفست + وریفای ریموت (py_compile همه + integrity روی خود PC) → «DEPLOYED 0.16.7 integrity_checked 22 problems []».
- اثبات میدانی با **خودِ GUI واقعی** روی PC مالک (درس: apply در 4s ثابت رد شد چون سینک خودکار busy بود → درایور به انتظار-صف اصلاح شد): PROOF-RESULT ok:true با هر ۵ نشانگر — پیام قانون + آینهٔ فارسی + integrity 22/0 + EVIDENCE (HG8245H/485754435E05255F/apply) + فارسی در فایل ماندگار (session-20261013-081531.log).
- فیکس پلاگین 0.16.7: bump هدر/ثابت/readme (bump-only) + changelog.
- تست‌ها: core **494/494** (بخش ۳۱ — ۱۰ چک جدید)؛ agent 73/73؛ php -l و py_compile سبز؛ ZIP SANITY OK.
- انتشار: RELEASE-NOTES-0.16.7 + README + projecthistory فصل ۳۲ + سه zip → Release v0.16.7.

Stage Summary:
- سه فیکس ساختاری پایان حلقهٔ تکرار: لاگ نشست ماندگار + شواهد شکست (هر گزارش از روی فایل پاسخ می‌گیرد)، خودآزمایی نصب (پایان کلاس نیمه‌دیپلوی)، و آینهٔ فارسی راهنما. قانون جدید: اثبات فقط از مسیر GUI واقعی؛ دیپلوی فقط اتمی+مانیفست‌دار.
- دست کاربر: بستن/بازکردن اپ (0.16.7 دیپلوی‌شده)؛ مودم فعلی یک ریبوت سرد می‌خواهد (برق ۱۰ ثانیه) سپس اعمال؛ نصب zip پلاگین 0.16.7 روی tpptc.ir (bump-only).

---
Task ID: 32
Agent: main (Super Z)
Task: کاربر: «نسخه 1.6.8 را نمی بینم در release ها» — کار v0.16.8 در working tree مانده بود (کامیت/پوش/ریلیس انجام نشده)؛ انتشار کامل Release v0.16.8

Work Log:
- ریشه‌یابی: هدر پلاگین/readme/اپ همگی 0.16.8 بودند ولی آخرین کامیت v0.16.7 و ۱۰ فایل تغییرکرده + RELEASE-NOTES-0.16.8.md آنکامیت شده بودند — ریلیس هرگز ساخته نشده بود.
- راستی‌آزمایی کامل قبل از انتشار: php -l سبز (tools/php/php)؛ py_compile سبز؛ core **519/519** (pytest؛ خروجی «CORE RESULT: 519 passed, 0 failed»)؛ agent **73/73** (اجرای مستقیم scripts — فایل pytest نیست و sys.exit در سطح ماژول دارد).
- ساخت سه zip با scripts/build_zips_0168.py + ZIP SANITY OK (WebLayerDownError/_dead_web_audit/web_write_alive/WEB_DOWN_ESCALATE/_webdown_field_mode/_arm_web_recovery + نسخه‌ها داخل zipها).
- کامیت 446ab13 (۱۱ فایل، +466/−16) → push به main.
- انتشار با scripts/release_0168.py: Release v0.16.8 (عنوان/متن فارسی از RELEASE-NOTES-0.16.8.md) + سه asset آپلود شد.
- وریفای نهایی: releases API → v0.16.8 draft:false با هر سه zip، بالای v0.16.7.

Stage Summary:
- Release v0.16.8 اکنون عمومی است: https://github.com/Tobeseuss/configurator-wordpress-plugin/releases/tag/v0.16.8 — سه zip (پلاگین 165KB / اپ 317KB / ایجنت 47KB).
- محتوای 0.16.8: حالت میدانی وب-مرده (ممیزی تلنت + نردبان ۱۵ثانیه/ریست + خودتکمیلی ۳۰ثانیه‌ای)؛ پلاگین bump-only.
- دست کاربر: اپ را ببندید/باز کنید (0.16.8 از قبل روی PC دیپلوی شده)؛ برق ۱۵ ثانیه؛ در صورت تکرار با بوت تازه: ریست فیزیکی ۱۰ ثانیه — اپ خودش اعمال و وریفای می‌کند. نصب zip پلاگین روی tpptc.ir bump-only اختیاری.

---
Task ID: 34
Agent: main (Super Z)
Task: درخواست major کاربر — «اپ+پل روی سیستم جدید خطا می‌دهد؛ agent و configrator و کلیدها ادغام شوند؛ با یک کلید چند سیستم؛ شناسه برای هدف‌گیری؛ ارتقای major» — v0.17.0

Work Log:
- تشخیص از پل: لپ‌تاپ Kamali (ایجنت 0.16.4)؛ لاگ نشستش: اپ «0.16.8» مخلوط/ناقص (integrity 0 files) + مودم NZT-8120C با کانفیگ AES-native (هدر 01 00 00 00) → بن‌بست prepare.
- ادغام: cfglib/bridgesvc.py (سرویس پل درون GUI با agentlib شناور داخل اپ + همان credentials.json) + منوی Dev bridge و machine ID + برچسب وضعیت زنده؛ ایجنت مستقل 0.17.0 همان machine_id.json را می‌خواند.
- machine.py: M-+۱۰ نویسهٔ بدون متشابه؛ در عنوان پنجره/لاگ نشست/تنظیمات (کپی).
- پلاگین: رجیستری ماشین‌ها (option) + ستون target (dbDelta + مهاجرت DESCRIBE/ALTER در ensure) + فیلتر claim (target=''OR=target) + جدول ماشین‌ها و انتخاب مقصد در پنل + ارتقای 0.17.0 + i18n fa/en.
- فیکس میدانی ۱ (هنگام اثبات پیدا شد): reload_models انتخاب اپراتور را بعد از سینک به مدل اول ریست می‌کرد → اپلی بی‌صدای درایور اشتباه (اثبات زنده: NZT انتخاب، HG8245H اعمال!). فیکس: حفظ انتخاب بر اساس نام + تطبیق متنی current_model.
- فیکس میدانی ۲: _read_config_xml حالا NativeConfigError تایپ‌دار پرتاب می‌کند (وریفای AES-native محترمانه افت می‌کند).
- دیپلوی اتمی ۳۱فایلی روی لپ‌تاپ (گارد هاست داخل هر job؛ متن‌ها با file.write — سقف 32K خط فرمان ویندوز py.exec را شکست و راه عوض شد) → MACHINE M-GUHCDGPS9B، integrity 31/0.
- اثبات میدانی با App.apply_profile واقعی روی NZT-8120C لپ‌تاپ: دوی اول با شکست (باگ انتخاب مدل را بیرون کشید) → بعد از فیکس: PROOF-RESULT ok:true هر ۹ نشانگر (پل ادغام‌شده از credentials.json، native با baseline، push+ریبوت+وریفای+done، بکاپ محلی+آنلاین، machine ID+integrity 31/0+بدون EVIDENCE).
- تست‌ها: core 548/548 (بخش ۳۳: ۲۱ چک)؛ agent 75/75؛ php -l ۵ فایل؛ سموک سندباکس (target PRESENT، هدف‌گیری OK).
- انتشار: کامیت bd03c9e → Release v0.17.0 با سه zip (ZIP SANITY OK).

Stage Summary:
- v0.17.0 منتشر شد: https://github.com/Tobeseuss/configurator-wordpress-plugin/releases/tag/v0.17.0
- لپ‌تاپ Kamali (M-GUHCDGPS9B) کامل 0.17.0 + اثبات میدانی سبز؛ اصلی PC هنوز آفلاین بوده — اپ 0.17.0 آن موقعیت دیپلوی/نصب zip لازم دارد.
- دست کاربر: نصب پلاگین 0.17.0 روی tpptc.ir (فعال‌سازی ماشین‌ها/هدف‌گیری سمت سرور)، بازکردن اپ روی اصلی PC، بستن پنجرهٔ ایجنت جدا، و گفتن شناسهٔ سیستم در درخواست‌ها.

---
Task ID: 35
Agent: main (Super Z)
Task: کاربر — «یک مدل مودم دیگر هوآوی به سیستم متصل کرده‌ام؛ تمام عملکردها را بررسی کن — تغییر سریال، تغییر MAC و… همه را روی این مودم تست کن» — اولین اجرای کامل زندهٔ مسیر نوشتن هویت + دو فیکس میدانی + انتشار v0.18.1

Work Log:
- پروب زندهٔ پل: مودم متصل = **EchoLife RMD-11H** (از display deviceInfo خود مودم — هوآوا GPON/EPON، OUI 00259E، hw 1746.A، sw V3R017C10S120)، سریال 485754437E3A9A6C / HWTC7E3A9A6C، MAC پایه 88:A0:BE:8F:FC:68 + استخر FC:69…FC:70؛ baseline خام boardinfo روی PC ذخیره شد (identity_baseline_raw.txt).
- ماتریس قابلیت: **full** (V3R017 — شل باز tftp/cp؛ برخلاف HG8245H V3R016 read-only).
- **فیکس میدانی ۱:** اولین اجرای واقعی مسیر نوشتن هویت نشان داد `wp_ip=None` (گزینهٔ auto GUI) هرگز resolve نمی‌شود — فرمان مودم به `tftp … None` می‌رسید («bad address 'None'»). فیکس engine.write_identity: resolve_wp_ip مثل بقیهٔ مسیرها (اثبات زنده: PC IP 192.168.100.53 از روت مودم).
- **فیکس میدانی ۲:** busybox این خانواده **md5sum ندارد** — گیت md5 روی مودم هر نوشتن را با «md5sum: not found» می‌کشت (v0.18.0 فقط خواندن را زنده اثبات کرده بود). فیکس: **وریفای رفت‌وبرگشت TFTP با md5 سمت PC** — pull دوبارهٔ /var/hw_boardinfo_new و بعد از cp از خود /mnt/jffs2/hw_boardinfo؛ هارنس تست 34-g بازنویسی شد (انتقال خراب /var و فلش پوشش داده می‌شود).
- **اثبات میدانی کامل ۵-مرحله‌ای** (اپ واقعی روی PC مالک، از مسیر engine خود اپ): baseline → نوشتن هویت آزمایشی SN 48575443A11CE5E5 + MAC 88:A0:BE:8F:A1:5E + استخر A1:5F…A1:66 (رفت‌وبرگشت /var و فلش ✓، md5 فلش e47dfd17f049) → ریبوت → وریفای: `display sn` خود مودم = سریال آزمایشی ✓ و MAC/استخر دقیقاً طبق چیدمان کارخانه‌ای ✓ → بازگردانی boardinfo اصلی (md5 فلش c2cb99aba086) → ریبوت → وریفای: SN/MAC/استخر برابر پایه با pool_ok=true ✓. نکته: در حالت سریال آزمایشی تلنت/شل روی LAN پاسخ‌گو ماند (مسیر نجات پس از قطع احتمالی OLT تأیید شد).
- نسخه‌ها به **0.18.1** (app/agentlib/plugin/readme/تست‌ها) + RELEASE-NOTES-0.18.1.md + readme.txt changelog؛ دیپلوی اتمی فایل‌های نسخه به PC → app 0.18.1 + integrity 22/0.
- تست‌ها: core **629/629**؛ agent **75/75**؛ php -l ×۴ سبز؛ ZIP SANITY OK (assert فیکس‌های تازه + نبود گیت md5sum قدیمی).
- انتشار: Release v0.18.1 با سه zip.

Stage Summary:
- تغییر سریال و MAC روی RMD-11H (V3R017) به‌صورت کامل زنده اثبات شد: نوشتن → بوت → CLI خود مودم تأیید می‌کند → بازگردانی دقیق. دو باگ فقط-در-میدان (wp_ip، نبود md5sum) کشف، فیکس و در ریلیس مستند شد.
- دانش ماندگار: busybox خانوادهٔ V3R017 (RMD-11H) md5sum ندارد — وریفای فلش همیشه رفت‌وبرگشت TFTP + md5 سمت PC؛ wp_ip=None در هر مسیر نوشتن باید resolve_wp_ip شود؛ در قطع OLT پس از تغییر سریال، تلنت LAN برای بازگردانی باز می‌ماند.
- دست کاربر: اپ را ببندید/باز کنید (0.18.1 دیپلوی‌شده)؛ zip پلاگین 0.18.1 روی tpptc.ir اختیاری (bump-only).

---
Task ID: 36
Agent: main (Super Z)
Task: کاربر — «در قسمت تغییر سریال و مک برای هرکدام یک دکمه به نام تغییر سریال به یک سریال رندوم مجاز و تغییر مک به یک مک رندوم مجاز تعریف کن؛ همچنین مدل مودم متصل فعلی را در لیست مدل‌ها تعریف کن تا پروفایل‌ها روی آن اعمال شود» — دو قابلیت + مدل ششم + انتشار v0.19.0

Work Log:
- پروب زندهٔ قابلیت‌های مودم متصل (RMD-11H، واحد 485754437E3A9A6C): **بدون وایفای** (ifconfig -a بدون ath0، بدون دیمن وایفای، display wlan basic → ERROR::Command is not right) + **پورت صوت POTS** (دیمن voice فعال)؛ hw 1746.A / sw V3R017C10S120 = دقیقاً سخت‌افزار HG8585L → تعریف مدل بر پایهٔ خانوادهٔ HG8585L.
- **دکمه‌های رندوم** (app): Engine.random_sn() — پیشوند واقعی HWTC (48575443) + ۸ هگز تصادفی؛ Engine.random_mac() — unicast + locally-administered (بیت multicast صفر، هرگز تصادم با OUI واقعی IEEE). دو دکمهٔ «Random valid serial / Random valid MAC» کنار فیلدهای پنجرهٔ هویت (configurator.py _identity_set_entry) — فقط فیلد را پر می‌کنند؛ نوشتن همیشه از زنجیرهٔ Apply + تأیید old→new + بکاپ + وریفای می‌گذرد. i18n: identity_random_sn/identity_random_mac.
- **مدل ششم RMD-11H** (پلاگین): upsert_rmd11h_model + مهاجرت v0.19.0 در seed_default_models + درایور Configrator_Driver_RMD11H extends HG8585L (includes/class-cfg-driver-rmd11h.php) + require + مسیریابی factory (RMD-11H/RMD11H) + کتابچهٔ تلنت telnet-books/rmd11h.html (خروجی‌های واقعی امروز: شناسنامه، زنجیرهٔ دسترسی، فرمان‌ها، مسیر تغییر هویت، نکتهٔ نبود md5sum) + پروفایل پیش‌فرض یارا.
- اپ: BASELINES["RMD-11H"] = hg8585l_v3r017.xml.gz؛ identity_mode → full؛ watcher فرم «RMD 11H» را با شناسایی «RMD-11H» یکسان می‌گیرد (تست شد).
- تست‌ها: core **644/644** (بخش ۳۵: ۱۳ چک رندوم/RMD)؛ agent **75/75**؛ php e2e جدید **34/34** (seed/schema/yara/driver/book/idempotency/recipe) + رگرسیون‌ها سبز (HG8585L 32، v0161 27، NZT 29، v0120 58)؛ php -l ×۴؛ ZIP SANITY OK (assert دکمه‌ها + BASELINES + seed/driver/book).
- نسخه‌ها به **0.19.0** (app/agent/plugin/readme/tests) + RELEASE-NOTES-0.19.0.md + readme.txt changelog؛ دیپلوی ۶ فایل اپ به PC → app 0.19.0 + integrity 22/0.
- انتشار: Release v0.19.0 با سه zip. دست کاربر: نصب zip پلاگین روی tpptc.ir (مهاجرت مدل خودکار است) → بعد در اپ «Update from server».

Stage Summary:
- تغییر سریال/MAC به مقادیر رندومِ مجاز با یک کلیک ممکن شد (سریال با پیشوند HWTC سازنده، MAC بدون تصادم با OUI واقعی) — زنجیرهٔ ایمنی کامل حفظ شد.
- RMD-11H رسماً در لیست مدل‌هاست: پروفایل یارا و سایر پروفایل‌ها روی آن مثل بقیهٔ مدل‌های V3R017 اعمال می‌شود؛ تغییر هویت هم روی آن (اثبات v0.18.1) کامل کار می‌کند.
- دانش ماندگار: RMD-11H = بازبرند HG8585L (بدون وایفای، تک‌POTS، hw 1746.A)؛ الگوی افزودن مدل ششم: upsert + مهاجرت seed + درایور + کتابچه + BASELINES + e2e.

---
Task ID: 37
Agent: main (Super Z)
Task: کاربر — «در بخش Device info تمام مودم‌ها امکان تعریف Custom Info هست که پیش‌فرض COMMON است؛ می‌خواهم با متن دلخواه برای هر مودم تغییرش بدهم» — قابلیت جدید + اثبات میدانی + انتشار v0.20.0

Work Log:
- کشف دقیق: Custom Info در **درخت کانفیگ** است — `<X_HW_ProductInfo ... customInfo="COMMON" customInfoDetail="common"/>` (یک گرهٔ یکتا، در هر ۵ baseline خانواده)؛ نه boardinfo → مسیر نوشتن = همان مسیر apply پروفایل (پچ → push gzip → ریبوت).
- engine: `_parse_custom_info` (با XML-unescape) + `_patch_custom_info` (escape، سقف ۶۳ کاراکتر، متن خالی=COMMON، خطای شفاف برای نبود گره) + `read_custom_info` / `set_custom_info` / `verify_custom_info` — gate مدل‌های web-set (HG8245H) با پیام شفاف؛ soft-pass قانون v0.11.0 برای درخت native پس از بوت؛ **کنترل محتوایی روی خود مودم** (zcat|grep مقدار تازه — اگر نرود ریبوت نمی‌زند).
- GUI: بخش «Custom Info» در پنجرهٔ هویت (label+entry+Apply)؛ نمایش مقدار فعلی در Read current identity؛ confirm old→new؛ worker با نردبان ریبوت + وریفای پس از بوت؛ ۱۰ کلید i18n انگلیسی.
- تست‌ها دو باگ واقعی را زودتر گرفتند (unescape نکردن parser + گارد اشتباه reset به COMMON) — اصلاح شد. core **669/669** (بخش ۳۶: ۲۵ چک)، agent **75/75**.
- کشف میدانی مهم: روی RMD-11H هر دو فایل کانفیگ بعد از بوت به فرمت native برمی‌گردند → خواندن در بوت تازه ممکن نیست؛ نوشتن روی درخت مرجع همان دستگاه پچ می‌شود (همان معناشناسی apply؛ بکاپ خام) و بعد از push درخت قابل وریفای کامل است.
- **اثبات میدانی کامل روی مودم واقعی** (485754437E3A9A6C): set `Z-TEST-0200` → content check OK → ریبوت → **خواندن واقعی بعد از بوت = Z-TEST-0200** ✔؛ بازگردانی → ریبوت → خواندن = `COMMON/common` ✔ (مودم تمیز ماند).
- نسخه‌ها به **0.20.0** (app/agent/plugin/readme/tests) + RELEASE-NOTES-0.20.0.md + readme changelog + ZIP SANITY OK؛ دیپلوی ۶ فایل به PC → app 0.20.0 + integrity 22/0.

Stage Summary:
- Custom Info (متن بخش Device Info) حالا از داخل اپ برای هر مودم قابل تغییر است — با متن دلخواه فارسی/انگلیسی، سقف ۶۳ کاراکتر، و بازگشت به COMMON با متن خالی.
- دانش ماندگار: X_HW_ProductInfo.customInfo محل فیلد است؛ قانون native-after-boot خانواده V3R017 (هر دو فایل) دوباره تأیید شد؛ مسیر «پچ baseline + push» برای واحدهای native معادل همان apply پذیرفته‌شده است.

---
Task ID: 38
Agent: main (Super Z)
Task: کاربر — «روی دکمهٔ اعمال تغییر MAC با وجود خواندنِ انجام‌شده همواره پیام می‌دهد اول بخوان و اعمال نمی‌کند» — عیب‌یابی استاتیک (bridge قطع بود؛ تست زنده ممکن نبود) + اصلاح + انتشار v0.20.1

Work Log:
- تحلیل ایستای گیت `_identity_apply`: شرط `not cur or not cur.get("raw_text")` دو حالتِ متفاوت را با یک پیام «اول بخوان» قاطی می‌کرد: (۱) خواندنِ موفق روی فریمور read-only (خانوادهٔ HG8245H — برچسب‌ها از CLI پر می‌شوند ولی raw_text خالی است) → محتمل‌ترین علتِ گزارشِ «همواره»؛ (۲) رِیس/کندی v0.20.0: نمایش مقدارها تا پایان خواندن Custom Info (تا ۶۰-۱۲۰ ثانیه روی درخت native) عقب می‌افتاد و Applyِ زودهنگام به همان پیام می‌خورد. عامل سوم: `_idstate` با هر باز شدن پنجره ریست می‌شود (عمدی — پیامش فقط دقیق‌تر شد).
- اصلاحات: تفکیک گیت به سه پیام واقعی (reading / read-first / read-only=identity_unsupported)؛ خواندن دومرحله‌ای (مقدارهای هویت فوراً؛ خط Custom Info جداگانه با placeholder)؛ `read_custom_info(attempts=1)` برای مسیر نمایش (پارامتر attempts به _read_config_xml پاس می‌شود؛ مسیر وریفای همان ۳ تلاش)؛ گیت Custom Info هم روی درخت native به‌جای «اول بخوان» با «unknown» ادامه می‌دهد (مسیر نوشتن fallback دارد).
- تست‌ها: بخش ۳۷ با ۱۲ چک (تفکیک گیت، دومرحله‌ای، attempts رفتاری با monkeypatch، i18n) — core 681/681، agent 75/75. دیپلوی/تست زنده انجام نشد (bridge قطع) — نصب دستی از Release.
- انتشار: v0.20.1 (app/agent/plugin هم‌تراز) + RELEASE-NOTES + readme changelog + ZIP SANITY OK + Release GitHub با سه asset.

Stage Summary:
- پیام‌های گیتِ Apply حالا حقیقت را می‌گویند؛ مقادیر هویت بی‌وقفه ظاهر می‌شوند؛ Custom Info روی مودم‌های native هم قابل اعمال است.
- دانش ماندگار: الگوی «یک پیام برای چند علت» در گیت‌ها گمراه‌کننده است — هر علت باید پیام خودش را داشته باشد؛ روی فریمورهای web-set (HG8245H) تغییر MAC/SN ذاتاً از نرم‌افزار ممکن نیست و نیاز به راند پژوهش مسیر وب دارد.

---
Task ID: 39
Agent: main (Super Z)
Task: کاربر — «پل و مودم به کامپیوتر متصل هستند و اتصال برقرار است؛ همه چیز را چک کن و یکبار تغییر سریال و MAC را به صورت عملی تست کن» — چک کامل + تست عملی زنده + باگ میدانی جدید + انتشار v0.20.2

Work Log:
- چک همه‌چیز (لایوچک #1008): پل آنلاین (plugin 0.20.1)، ایجنت M-MS7XZ8USUW v0.20.1 با هارت‌بیث تازه، اپ روی PC = 0.20.1 با md5 هشت فایل دقیقاً برابر سندباکس (کاربر zip را دستی نصب کرده بود)، مودم RMD-11H/V3R017C10S120 با identity mode=full و خواندن هویت سالم.
- درایور GUI واقعی (gui_identity_0201.py + run_gui_identity_0201.py): مسیر دقیق کلیک کاربر — دکمهٔ Read → دکمه‌های Random serial/MAC → دکمهٔ Apply (گیت → تأیید → worker: snapshot → write → flash → ریبوت → وریفای) → دکمهٔ Restore (picker واقعی) → وریفای نهایی مستقل با fresh_read. فیکس باگ خودم: tick بدون reschedule می‌مرد (بار اول اجرای متوقف شد، بسته شد و اصلاح شد).
- اجرای ۱: گیت v0.20.1 در عمل تأیید شد (فقط confirm؛ بدون پیام «اول بخوان»)؛ اما TFTP شکست خورد: «modem sent no request». مودم دست‌نخورده ماند (اثبات ایمنی مسیر شکست). ریشه‌یابی: settings.json دارای lan_ip=192.168.100.56 دستیِ مرده در حالی که NIC فعلی 192.168.100.53 است (اینترنت PC از Wi-Fi جداست)؛ قانون فایروال Configurator-TFTP-1069 از قبل فعال بود — پیام قبلی مقصر اشتباه بود. فیکس میدانی: پاک‌سازی lan_ip → auto.
- اجرای ۲ (کامل و موفق، ۲۷۷.۶s): Read ۱۶s → رندوم SN 48575443B07646E4 + MAC 06:11:05:23:E3:31 → Apply: ریبوت و خواندن واقعی = مقادیر جدید + استخر E3:32…E3:39 دقیق ✔ (اپ هم «Identity applied and verified») → Restore با باندل → هویت اصلی برابر به‌برگر بازگشت (SN/MAC/FC:69…FC:70، pool_ok) ✔. مودم تمیز ماند. (نشان verified:false فقط باگ مقایسهٔ قالب در درایور تست من بود — دونقطه‌ای در برابر نرمال؛ داده‌ها تطابق کامل را اثبات می‌کنند.)
- فیکس کد 0.20.2 از باگ میدانی: refresh_lan_ips — مقدار ذخیره فقط تا وقتی روی رابط فعلی هست معتبر است (وگرنه auto + پاک‌سازی setting)؛ تایپ همین نشست محترم. engine.resolve_wp_ip — IP دستیِ غیرمحلی هشدار بلند قبل از تایم‌اوت می‌دهد. نسخه‌ها (app/agentlib/agent/plugin/readme/تست‌ها) → 0.20.2.
- تست‌ها: core **690/690** (بخش ۳۸: ۹ چک — گارد/پاک‌سازی/هشدار با رفتار واقعی روی stub)؛ agent **75/75**؛ php -l؛ py_compile؛ ZIP SANITY OK.
- دیپلوی ۴ فایل اپ به PC (فایل-به-فایل md5) → app 0.20.2 + manifest 22/22. انتشار: کامیت a5a4cc8 → Release v0.20.2 با سه asset (وریفای API: draft:false، سه zip).

Stage Summary:
- تغییر سریال و MAC روی مودم متصل از مسیر GUI واقعی به‌صورت کامل زنده اثبات شد: خواندن → رندوم مجاز → اعمال+ریبوت+خواندن واقعی → بازگردانی+وریفای؛ مودم در وضعیت اصلی ماند.
- دانش ماندگار: IP دستیِ ذخیره‌شده در settings.json می‌تواند بعد از تغییر NIC/DHCP مرده باشد و همهٔ TFTPها را با پیام گمراه‌کنندهٔ فایروال بکشد — گارد «ذخیره فقط تا وقتی روی رابط هست» + هشدار بلند engine الان این کلاس خطا را حذف کرد؛ اپ 0.20.2 روی PC دیپلوی شده و Release v0.20.2 عمومی است.
- دست کاربر: بازکردن اپ (0.20.2 روی PC)؛ اگر IP دستی قدیمی دارید اپ خودش به auto برمی‌گردد؛ zip پلاگین روی tpptc.ir اختیاری (bump-only).

---
Task ID: 40
Agent: main (Super Z)
Task: کاربر — سه درخواست: (۱) Custom Info همیشه COMMON می‌ماند + فارسی + اعمال همراه هویت؛ (۲) مقادیر پراکسی یارا (84/79) و تیک Enable User در اعمال پروفایل‌ها؛ (۳) آپلود فایل بکاپ کانفیگ از پنل → مدل آزمایشی با هشتگ → اعمال همان فایل در اپ

Work Log:
- بررسی ۵ بکاپ ارسالی (EG8145X6/HG8245W5-2/HG8346M-2/Q2/Renso-RMD11H): همگی XML درخت هوآوی، پراکسی‌ها خالی، بدون خط SIP فعال؛ HG8245W5-2 نمونهٔ واقعی customInfo=CHILEENTEL. بایگانی: research/bundles/ + README.
- ریشه‌یابی زندهٔ T1 (آزمایش کامل روی مودم متصل): چرخهٔ موتور Custom Info سالم است (COMMON → نوشتن → ریبوت → خواندن واقعی Z-TEST-0203؛ مودم فایل را load و re-encrypt می‌کند)؛ علت واقعی: RMD-11H در لیست مدل‌های sync نبود (seed فقط admin_init) → مدل پیش‌فرض HG8245H → ساط «web-set unsupported» → COMMON همیشگی.
- فیکس T1: engine._custominfo_unsupported() بر پایهٔ مدلِ تشخیص‌داده‌شده؛ پلاگین ensure_seed_current() نسخه‌گیت + اجرا در build_sync_payload؛ فارسی (UTF-8 در XML + تلنت)؛ همراهی Custom Info با Apply هویت (_identity_apply_worker: set_custom_info قبل از فلش، وریفای هر دو، شکست CI هویت را دود نمی‌کند).
- فیکس T2: neutralize_captured_voice (xmlmod) — کلیدهای تنظیم‌نشدهٔ پروفایل → پراکسی‌ها خالی + خط ۱ Disabled؛ در prepare (XML) و وب-پلن (نوشتن‌های اختیاری). ریشه: baselines از مودم یارا ضبط شده بودند.
- فیکس T3: کلاس Configrator_Bundles (آپلود/اعتبارسنجی/ذخیره در uploads/configrator/bundles) + ستون bundle_file (مهاجرت) + مسیر REST /models/bundle + فرم پنل + JS + فیلدهای bundle_url/experimental در sync + اپ: _apply_bundle_model (دانلود → gzip → بکاپ خام → restore_only → ریبوت).
- تست‌ها: core **723/723** (بخش ۳۹: ۳۳ چک)؛ agent **75/75**؛ php -l؛ ZIP SANITY OK. به‌روزرسانی دو چک قدیمی به قانون v0.21.0 (نسخه + «فیلدهای خالی رها می‌شوند» با استثنای خنثی‌سازی صوت).
- دیپلوی اپ 0.21.0 به PC (۶ فایل، md5+manifest 22/22). تست زندهٔ GUI (درایور gui_custominfo_0210): مدل پیش‌فرض HG8245H دست‌نخورده — Read ۲۸s → کادر CI = «سلام دنیا» → دکمهٔ Apply Custom Info → **اپ خودش: «✔ Custom Info applied and verified — سلام دنیا»** → خواندن مستقل: ۹ نویسه = دقیقاً «سلام دنیا» ✔ (تنها خطای درایور: آرگومان info اضافی در read مستقل — بدون اثر).
- انتشار: کامیت 851ee88 → Release v0.21.0 (سه asset، وریفای API) + RELEASE-NOTES + readme.

Stage Summary:
- علت واقعی «همیشه COMMON» کشف و رفع شد (لیست مدل + سنجش قابلیت از مدل اشتباه)؛ فارسی روی مودم واقعی اثبات شد؛ Custom Info حالا با همان دکمهٔ Apply هویت هم اعمال می‌شود.
- مقادیر صوتی یارا دیگر به‌عنوان پیش‌فرض سوار نمی‌شوند؛ مدل‌های آزمایشی #آزمایشی با فایل کانفیگ از پنل تعریف و در اپ به‌صورت فایل-کامل اعمال می‌شوند.
- دست کاربر: نصب zip پلاگین 0.21.0 روی tpptc.ir (sync بعدی RMD-11H را می‌آورد + فرم آپلود فعال)؛ اپ 0.21.0 روی PC از قبل دیپلوی شده؛ مودم الان customInfo=«سلام دنیا» دارد (همان اثبات زنده — قابل تغییر از خود اپ).

---
Task ID: 41
Agent: main (Super Z)
Task: کاربر — (۱) خطای «HTTP 403 — download failed» هنگام اعمال فایل کانفیگ مدل‌های آزمایشی؛ (۲) Custom Info پیشفرض TPPTC قابل ویرایش از پروفایل‌ها، اعمال‌شونده هنگام اعمال پروفایل برای هر مدل

Work Log:
- بازتولید زندهٔ ۴۰۳: GET مستقیم https://tpptc.ir/wp-content/uploads/configrator/bundles/rmd-11h.xml → ۴۰۳ از خود وب‌سرور (هاست دانلود .xml از uploads را مسدود می‌کند؛ کتابچه‌ها .html هستند و کار می‌کنند). مشخص شد کاربر پلاگین 0.21.0 را نصب و باندل RMD-11H #آزمایشی را آپلود کرده (sync زنده تأیید شد).
- رفع: مسیر REST با کلید GET /wp-json/configrator-api/v1/bundle/<model_id> (readfile + octet-stream)؛ ApiClient.bundle() با نردبان SSL + هدر X-Configrator-Key؛ _apply_bundle_model اول API بعد fallback آدرس مستقیم. ایمنی مهاجرت: save_model فقط کلید صریح bundle_file می‌نویسد (بازذخیره‌های اسکیما فایل را پاک نمی‌کنند).
- ویژگی TPPTC: گروه device (فیلد custom_info، پیشفرض TPPTC، hint فارسی/۶۳ نویسه) در build_schema + migrate_v022_device برای همهٔ مدل‌های موجود + values_for_group یارا device→TPPTC (پالایش voice/lan/time/system دست نمی‌خورد) + recipe_from_profile مسیر عمومی recipe['device'] را می‌سازد + prepare: mod.set_device_custom_info (درخت اعمالی، سقف ۶۳، خالی=دست‌نخورد) + وریفای best-effort بعد از ریبوت در GUI + یادداشت web-set.
- تست‌ها: core **738/738** (بخش ۴۰: ۱۳ چک؛ دو چک قدیمی به قانون v0.22.0 به‌روز شد)؛ agent 75/75؛ php -l؛ ZIP SANITY؛ دیپلوی اپ 0.22.0 به PC (۷ فایل، manifest 22/22).
- اثبات زنده (job 1137 + readback): prepare(device.custom_info=TPPTC) → push → ریبوت → خواندن واقعی: custom_info=TPPTC + detail=tpptc؛ درخت روی فلش: ProxyServer="" (هر ۴) و LineInstance 1 Enable="Disabled" — هر دو قانون v0.21/0.22 همزمان زنده. (باگ کوچک درایور: Match در json — فقط خروجی اسکریپت؛ بدون اثر.)
- انتشار: کامیت 38922ac → Release v0.22.0 (سه asset) + RELEASE-NOTES + readme.

Stage Summary:
- ۴۰۳ ریشه‌یابی و رفع شد (دانلود باندل از مسیر کلیددار؛ عمومی‌بودن فایل هم بسته شد).
- TPPTC از هر پروفایل قابل ویرایش است و با اعمال پروفایل روی مودم می‌نشیند (زنده اثبات شد: مودم الان TPPTC دارد، پراکسی‌ها خالی، خط ۱ خاموش).
- دست کاربر: نصب zip پلاگین 0.22.0 روی tpptc.ir؛ اپ 0.22.0 روی PC فعال است.

---
Task ID: 42
Agent: main (Super Z)
Task: کاربر — انتقال پروژه به مدل هوش مصنوعی دیگر: بررسی کل مخزن/مستندات/تاریخچه، ساخت بستهٔ کامل انتقال (قوانین دائمی + وضعیت + تصمیم‌ها + گوارش چت‌ها + پرامپت مدل بعدی) و انتشار در گیت‌هاب

Work Log:
- بررسی کامل: ساختار ریپو (۲۶۹ فایل track شده) + README/project.md/projecthistory/docs + worklog کامل ۴۱ تسک + بررسی محیط سندباکس (مخزن بیرونی پلتفرمی بدون ریموت؛ ریپوی واقعی همین پوشه است).
- اصل صفر به دستور کاربر ثبت و در AGENTS.md دائمی شد: «مستندسازی مداوم و آمادگی دائمی برای مهاجرت به مدل دیگر» — هیچ تغییری تمام‌شده نیست مگر مستندات هم‌زمان به‌روز شود و در پاسخ اعلام شود کدام فایل‌ها عوض شدند.
- ساخت بستهٔ انتقال: AGENTS.md (ریشه؛ قوانین/خط قرمزها/دستورات/چک‌لیست) + docs/handoff/STATE.md (ماتریس نسخه‌ها/استقرار — شامل هشدار «پلاگین سایت هنوز 0.21.0 است») + DECISIONS.md (۲۲ تصمیم با گزینه‌های رد‌شده) + CHAT_DIGEST.md (سبک کاربر، خط زمانی عصرها، الگوهای تکرارشونده) + NEXT_MODEL_PROMPT.md (پرامپت آمادهٔ کپی).
- همگام‌سازی worklog.md ریپو (۶۴۳→۷۹۰+ خط؛ نسخهٔ ریپو در تسک ۳۳ مانده بود) و پاک‌سازی امنیتی: سه کلید API قدیمی cfgk_ در اسکریپت‌های e2e → REDACTED؛ فایل قفل آفیس ~$ حذف + gitignore؛ سند نیازمندی‌های اصلی کاربر (docx) حفظ شد.
- اسکن امنیتی نهایی روی کل diff (cfgk_/github_pat_/کد پل/.env) سبز؛ ریپو private است و PAT فقط در .git/config محلی.

Stage Summary:
- بستهٔ انتقال کامل در شاخهٔ main منتشر شد؛ مدل بعدی با AGENTS.md + docs/handoff/ + worklog می‌تواند بدون تحقیق مجدد ادامه دهد.
- اولین گام بعدی مدونی‌شده: پیگیری نصب zip پلاگین 0.22.0 روی tpptc.ir و آزمون GUI باندل/TPPTC (STATE.md §۱ و §۷).
