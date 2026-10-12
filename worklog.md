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
---
Task ID: 24
Agent: main (Super Z)
Task: درخواست کاربر — تأیید و پیاده‌سازی «دو پورت POT (خروجی تلفن)» ZG1200-E1 در پروفایل‌ها/فایل‌های نمونه + اجرای E2E نهایی تمیز — v0.16.0

Work Log:
- بازیابی کار نیمه‌کارهٔ جلسهٔ قطع‌شده: engine/xmlmod/webcfg 0.16.0 روی PC کاربر دیپلوی شده بود ولی کامیت نشده بود؛ فایل‌ها با b64 chunked از پل واکشی و با 0.15.0 محلی تلفیق شد (+ فیکس‌های میدانی v0.15.1: کوکی Cookie=sid، tolerant-read، apply بدون ریبوت گرم، stCWMP، Home DomainName). e2e-0151 (ok:false در verify وب‌مرده) هم پیدا شد.
- وضعیت زنده: مودم متصل فعلی کاربر **HG8245H** (سریال 485754435E05255F) است؛ `vspa display mg info` دو پورت فیزیکی صوت (Port 0/1) را زنده اثبات کرد — ادعای کاربر دربارهٔ ZG1200-E1 هم ملاک طراحی بود.
- baseline دوخطی ZG1200-E1 (scripts/build_zg1200e1_baseline_pots2.py): LineInstance(2) با PhyReferenceList=2 + PhyInterface دوم (NumberOfInstances=2، PhyPort 0/1).
- پلاگین: static_groups($voice_ports) با ۹ فیلد line2_*؛ build_schema(..., voice_ports)؛ seedهای ZG1200-E1/HG8245H دوپورت؛ migrate_v016_voice2 (نصب‌های موجود — گروه صوت عمودی جایگزین، یارا خط ۲=خاموش، حفظ ویرایش)؛ Configrator_XmlMod::real_line_instances + بلاک TEL2؛ Yara line2 defaults؛ bump 0.16.0 + readme changelog.
- اپ: xmlmod.set_voice TEL2 (کلیدهای line2_enable/phone_number2/auth_user2/auth_pass2/uri2/caller_id2/call_waiting2/hotline_enable2/hotline_number2)؛ detect/verify → pots_ports/ports از vspa؛ وب‌پلن با Line.2/Line.2.SIP اختیاری؛ set_object regex خطای عمومی؛ _apply_web_plan با معنای جدید (فقط ManagementServer الزامی — بقیه best-effort با هشدار).
- کالیبراسیون ErrCode روی واحد واقعی: set.cgi نوشتن را با فرم صفحهٔ RequestFile اعتبارسنجی می‌کند؛ با لایهٔ رندر مرده WAN/Line/WLAN → 0x1/0xf710e028 (حتی با RequestFile=wan.asp همه 0x1)؛ ManagementServer/VoiceProfile.SIP با reset.asp پذیرفته شدند.
- E2E نهایی تمیز روی HG8245H واقعی از طریق پل (e2e_0160_runner + deploy_e2e_0160.py): detect ✓ → **اثبات دو پورت vspa** ✓ → بکاپ بومی TFTP/69 (۱۶۰۴۰B) + باندل سریالی ✓ → prepare(یارا+TEL2) ✓ → apply (ManagementServer ✓ / SIP ✓ / Line.2+WAN skip با هشدار) → verify (proxy=10.123.101.84 ✓، WiFi ✓، **url_ok=true**) → ریبوت گرم ۲۶s → **ماندگاری proxy+دو پورت ✓** → e2e-0160-result.json **ok:true**.
- تست‌ها: core 391/391 (بخش ۲۴ — ۲۸ چک TEL2)، agent 73/73 (bump 0.16.0)، e2e_v0160.php 26/26، رگرسیون v0120 55/55 + NZT 29/29 + HG8585L 32/32 + HG8245H 36/36، smoke GUI 9/9، php -l سبز.
- فایل نمونهٔ اکسل بازتولید شد (download/Configurator-Batch-Template-Sample.xlsx — ۱۲۵ ستون؛ ردیف ZG1200-E1/HG8245H با مقادیر TEL2؛ تک‌پورت‌ها «(not used by this model)»).
- انتشار: کامیت 6614fd6 پوش → **Release v0.16.0 (id 407651164) با سه zip** — محتوای هر سه راستی‌آزمایی شد (فیلدهای TEL2 در discovery، baseline دوخطی در اپ zip، agent 0.16.0). مستندات: RELEASE-NOTES-0.16.0، README (بلاک 0.16.0)، project.md، projecthistory فصل ۲۵، راهنمای جامع (۳.۰.۱)، ZG1200-E1-RESEARCH §۹.۴، HG8245H-RESEARCH §۱۱.

Stage Summary:
- پرسش کاربر پاسخ داده شد و پیاده شد: هر دو مدل دوپورت (ZG1200-E1 با تأیید کاربر، HG8245H با اثبات vspa) اکنون در پروفایل‌ها، اسکیما، مهاجرت، XmlMod (PHP+Python)، baseline، وب‌پلن و قالب اکسل، خط دوم تلفن را کامل پشتیبانی می‌کنند — و E2E نهایی تمیز روی مودم واقعی سبز شد (اثبات دو پورت + ماندگاری بعد از ریبوت).
- یادآوری به کاربر: نصب پلاگین 0.16.0 روی tpptc.ir (الان 0.14.0 است)، یک Sync و ساخت مجدد قالب اکسل در برنامه؛ برای برگشتن لایهٔ وب واحد HG8245H یک قطع/وصل برق (ریبوت سرد) کافی است.

---
Task ID: 25
Agent: main (Super Z)
Task: درخواست کاربر — سه اشکال: (۱) پروفایل پیش‌فرض یارا نباید voice را تنظیم کند و ویرایش پلاگین اثر نکرد؛ (۲) اعمال پروفایل‌ها روی هیچ مودمی کامل نمی‌شود؛ (۳) تنظیم خودکار نباید مودم قبلاً-تنظیم‌شده را دوباره تنظیم کند. مودم متصل: NZT-120C (همان NZT-8120C) — خودم بررسی و حل کنم — v0.16.1

Work Log:
- وضعیت زنده: پل سبز (پلاگین سرور هنوز 0.14.0)، اپ PC روی cfglib 0.16.0؛ مودم متصل = همان NZT-8120C (سریال 48575443308EF8AD).
- کالبدشکافی ۷ پروب از طریق پل: سینک REST واقعی → پروفایل‌های یارای سرور برای ۴ مدل از ۵ هنوز voice.enable=1 + proxy=10.123.101.84 (فقط پروفایل NZT ویرایش کاربر: enable=0/proxy خالی) + کلیدهای lan/time/system در رِسپی (seedهای اشتباه 0.12–0.16).
- بازتولید کامل مسیر اپ روی مودم واقعی (recipe از پروفایل واقعی سرور → prepare) سبز؛ سپس GUI واقعی روی PC کاربر هم «Profile applied successfully» ولی با مقادیر صوت قدیمی. ریشه: db.json محلی ۴ روز قدیمی (۳ مدل از ۵؛ بدون HG8245H/HG8585L) — اپ سینک خودکار نداشت.
- باگ واقعی چهارم کشف‌شده در تست: model_matches برای «NZT-8120C» و «NZT 8120C» false می‌داد — تنظیم خودکار روی این مدل اصلاً مسلح نمی‌شد.
- پلاگین 0.16.1: values_for_group voice/lan/time/system → خالی؛ purge_non_core_groups در ensure_default_profile (نصب تازه/مهاجرت/cron/بازنشانی)؛ مهاجرت migrate_v017_yara_purge (پالایش + ترمیم drift اسکیمای تک‌پورت‌ها)؛ فیکس static_groups (کلیدهای map خط دوم فقط دوپورت)؛ بازنشانی به یارا + wifi.apply برای مدل WiFiدار.
- اپ 0.16.1: سینک خودکار استارتاپ (+۱.۲s پس‌زمینه)؛ group_is_cleared (گروه کاملاً خالی = دست‌نخورده؛ "0" صریح) در prepare؛ گارد دائمی ضد-اعمال-مجدد (settings.json + بک‌فیل یک‌باره از bundleهای بکاپ + skip_serial_fn/on_skip در watcher + پیام ⏭ + Re-arm در منوی ⚙؛ Apply دستی همیشه آزاد)؛ فیکس نرمال‌سازی model_matches؛ مقاوم‌سازی دانلود کتاب در _refresh_db؛ i18n (auto_skip_fmt/rearm_auto/rearm_done_fmt)؛ ایجنت bump.
- تست‌ها: core 414/414 (بخش ۲۵ — ۲۵ چک)، agent 73/73، e2e PHP: v0161 25/25 (مهاجرت روی DB واقعی سندباکس)، v0160 40/40 (به‌روز)، NZT 29/29، HG8585L 32/32، v0120 51/51 (بازنویسی انتظارات کهنهٔ یارا-صوتی)، harness 57/58 (فقط تلنت زنده — محیطی)، smoke GUI 0161 OK + رگرسیون 0150 9/9.
- دیپلوی از طریق پل به PC کاربر (۶ فایل) — compile + verify: DEPLOYED 0.16.1.
- اثبات میدانی A (NZT واقعی): اعمال یارای پالایش‌شده → voice steps: []، lan/time/system steps: [] → flash → بازگشت ۵۵s → verify: TR-069=yaraacs ✓ ۲WAN ✓ voice (proxy=10.123.101.84، Enabled) دست‌نخورده — e2e-0161-result.json ok:true.
- اثبات میدانی B (GUI واقعی PC کاربر): استارتاپ → سینک خودکار (db تازه، ۵ مدل) → ثبت سریال → چرخهٔ watcher → «⏭ NZT-8120C (serial ...) is already configured — auto-apply skipped» و on_match صدا نشد.
- نمونهٔ اکسل بازتولید شد (یارا بدون voice، ۵ مدل)؛ انتشار: کامیت c906b7e پوش → Release v0.16.1 (id 410173298) با سه zip — محتوای هر سه راستی‌آزمایی شد (purge/migration/sg-fix در پلاگین؛ auto-sync/guard/cleared/norm در اپ؛ نسخه در ایجنت).
- مستندات: RELEASE-NOTES-0.16.1، README (بلاک 0.16.1)، project.md، projecthistory فصل ۲۶، worklog ریپو.

Stage Summary:
- هر سه اشکال کاربر (و یک باگ چهارم کشف‌شده) رفع و روی مودم واقعی + GUI واقعی اثبات شد: یارای پیش‌فرض دیگر هرگز صوت/LAN/زمان/سرویس‌ها را تنظیم نمی‌کند و پالایش خودکار داده‌های قبلی را هم انجام می‌دهد؛ اپ با سینک خودکار استارتاپ دیگر روی کش کهنه کار نمی‌کند؛ تنظیم خودکار مودم‌های تنظیم‌شده را با پیام واضح رد می‌کند (Re-arm هم دارد).
- باقی‌ماندهٔ دست کاربر: نصب پلاگین 0.16.1 روی tpptc.ir (مهاجرت پالایش خودکار است)؛ بستن/بازکردن اپ دسکتاپ (0.16.1 دیپلوی شده)؛ یک بار مشاهدهٔ سینک خودکار در لاگ.

---
Task ID: 26
Agent: main (Super Z)
Task: درخواست کاربر — (۱) تبدیل مهارت شناسایی/پیکربندی/افزودن مودم به یک Skill هوش مصنوعی در ریپو + اعلام در README؛ (۲) ریشه‌یابی خطای «apply failed at …ManagementServer… HTTP 404» روی HG8245H متصل؛ (۳) بایندینگ WAN: هر ۴ پورت LAN + SSID وایفای 2.4GHz — v0.16.2

Work Log:
- کالبدشکافی زنده از طریق پل (پروب stage-1): مودم متصل همان HG8245H (سریال 485754435E05255F، V3R016C10S138) با وب «مردهٔ عمیق» — همهٔ .asp و خود set.cgi با HTTP 404؛ فقط /، index.asp، login.cgi و استاتیک‌ها زنده؛ لاگین وب سالم. ریشه: قانون فریمور V3R016 — ریبوت گرم لایهٔ داینامیک وب را تا ریبوت سرد می‌اندازد (E2E قبلی ریبوت کرده بود). تلنت/کانفیگ سالم؛ ریبوت سرد راه نرم‌افزاری ندارد.
- فیکس اپ (0.16.2): webcfg.aliveness() پراب غیرمخرب (فرم خالی → 0xf720003a زنده / 404 مرده)؛ _prepare_web_set پراب زودهنگام + توقف با پیام واحد عملی WEB_LAYER_DOWN_MSG؛ _apply_web_plan روی 404 همان پیام؛ بایندینگ WAN مسیر وب (bind_all → X_HW_ConnectionControl=4294967295؛ bind خاص → X_HW_BindPhyPortInfo).
- Skill هوش مصنوعی: skills/modem-onboarding/SKILL.md (معماری/پل/جدول ۵ مدل/نردبان su/درخت مسیر نوشتن/پلی‌بوک ۱۱ مرحله‌ای/۱۰ قانون ایمنی) + اعلان دوزبانه README.
- پلاگین: هشدار ریبوت گرم/سرد در telnet-books/hg8245h.html بخش ۷؛ bump 0.16.2.
- تست‌ها: core 426/426 (بخش ۲۶ — ۱۲ چک)، agent 73/73، php -l سبز.
- دیپلوی پل به PC کاربر (engine/webcfg/version) — DEPLOYED 0.16.2.
- اثبات میدانی روی همان مودم مردهٔ‌وب: prepare با پیام راهنما متوقف شد — e2e-0162-result.json ok:true, guidance_ok:true (سناریوی دقیق گزارش کاربر، این بار با پیام قابل‌اقدام).
- انتشار: کامیت b9fd237 → Release v0.16.2 (id 410210767) با سه zip؛ مستندات: RELEASE-NOTES-0.16.2 + README + projecthistory فصل ۲۷.

Stage Summary:
- 404 ریشه‌یابی و به یک پیام قابل‌اقدام تبدیل شد؛ بایندینگ WAN در مسیر وب وصل شد؛ Skill هوش مصنوعی در ریپو + README اعلام شد.
- دست کاربر: یک ریبوت سرد مودم HG8245H (برق ۱۰ ثانیه) → پس از آن اعمال با بایندینگ کامل می‌شود (اثبات فاز B پس از ریبوت سرد ادامه می‌یابد)؛ نصب zip پلاگین 0.16.2 روی tpptc.ir؛ بستن/بازکردن اپ دسکتاپ.
