<?php
/**
 * دوزبانه‌سازی (فارسی/انگلیسی) — بر اساس زبان کاربر وردپرس.
 *
 * فارسی → RTL، انگلیسی → LTR. همه رشته‌های رابط کاربری از این دیکشنری می‌آیند
 * تا پلاگین با هر دو زبان به‌درستی نمایش داده شود.
 *
 * @package configrator
 */

if ( ! defined( 'ABSPATH' ) ) {
        exit;
}

class Configrator_I18n {

        /** @var string|null */
        private static $lang = null;

        /** @var array|null */
        private static $cache = null;

        public static function lang() {
                if ( null === self::$lang ) {
                        $loc         = function_exists( 'get_user_locale' ) ? get_user_locale() : get_locale();
                        self::$lang  = ( 0 === strpos( (string) $loc, 'fa' ) ) ? 'fa' : 'en';
                }
                return self::$lang;
        }

        public static function dir() {
                return 'fa' === self::lang() ? 'rtl' : 'ltr';
        }

        /**
         * ترجمه یک کلید.
         *
         * @param string $key کلید.
         * @return string
         */
        public static function t( $key ) {
                $d = self::dict();
                return isset( $d[ $key ] ) ? $d[ $key ] : $key;
        }

        /**
         * خروجی مستقیم.
         */
        public static function e( $key ) {
                echo esc_html( self::t( $key ) );
        }

        /**
         * دیکشنری کامل برای جاوااسکریپت.
         *
         * @return array
         */
        public static function js_dict() {
                return self::dict();
        }

        private static function dict() {
                if ( null !== self::$cache ) {
                        return self::$cache;
                }
                $fa = array(
                        'plugin_tagline'    => 'ابزار پیکربندی خودکار مودم‌های فیبر نوری',
                        'menu_models'       => 'مدل‌های مودم',
                        'menu_profiles'     => 'پروفایل‌های تنظیمات',
                        'menu_backups'      => 'بکاپ‌ها و بازیابی',
                        'menu_logs'         => 'لاگ‌های عملیات',
                        'menu_users'        => 'کاربران و کلیدهای API',
                        'menu_settings'     => 'تنظیمات',
                        'users_title'       => 'کاربران و کلیدهای API',
                        'users_hint'        => 'برای هر کاربر یک کلید API بسازید تا برنامه Configurator (دسکتاپ/موبایل) بتواند با این سایت همگام شود. کلید کامل فقط یک‌بار نمایش داده می‌شود.',
                        'api_address'       => 'آدرس API مرکزی',
                        'api_address_hint'  => 'این آدرس پایه REST API برنامه Configurator است. «کد اتصال» ترکیبی که هنگام ساخت کلید نمایش داده می‌شود = همین آدرس + کلید دسترسی (با جداکننده #)؛ در برنامه فقط همان کد را پیست کنید.',
                        'copy'              => 'کپی',
                        'copied'            => 'کپی شد',
                        'copy_failed'       => 'کپی خودکار ممکن نشد — دستی انتخاب و کپی کنید',
                        'connection_code'   => 'کد اتصال (آدرس API + کلید)',
                        'connection_code_hint' => 'این کد شامل آدرس API و کلید دسترسی است؛ در برنامه Configurator فقط همین یک رشته را وارد کنید.',
                        'create_key'        => 'ساخت کلید API',
                        'select_user'       => 'انتخاب کاربر',
                        'key_note'          => 'توضیح (اختیاری)',
                        'key_created'       => 'کلید ساخته شد — از جدول پایین همیشه قابل مشاهده و کپی است:',
                        'key_prefix'        => 'کلید',
                        'key_full'          => 'کلید کامل + کد اتصال',
                        'key_show'          => 'نمایش',
                        'key_hide'          => 'پنهان',
                        'key_legacy_hint'   => 'کلیدهای قدیمی فقط هش شده‌اند و قابل نمایش نیستند — یک کلید جدید بسازید',
                        'key_status'        => 'وضعیت',
                        'key_created_at'    => 'ساخت',
                        'key_last_used'     => 'آخرین استفاده',
                        'log_delete_one'        => 'حذف این لاگ',
                        'log_delete_one_confirm' => 'لاگ %s حذف شود؟',
                        'log_delete_all'        => 'حذف همهٔ لاگ‌ها',
                        'log_delete_all_confirm' => 'همهٔ لاگ‌ها برای همیشه حذف شوند؟',
                        'revoke'            => 'ابطال',
                        'delete'            => 'حذف',
                        'assignments_title' => 'پروفایل‌های اختصاصی کاربران',
                        'assignments_hint'  => 'برای هر کاربر می‌توانید پروفایل تنظیمات اختصاصی تعریف کنید: مدل مودم را انتخاب کنید، نام پروفایل را بنویسید و مقادیر را وارد کنید. این پروفایل‌ها فقط برای همان کاربر در برنامه/صفحه ابزار ظاهر می‌شوند.',
                        'add_user_profile'  => 'افزودن پروفایل برای کاربر',
                        'profile_name'      => 'نام پروفایل',
                        'copy_from_model'   => 'کپی مقادیر از پروفایل مدل (اختیاری)',
                        'save'              => 'ذخیره',
                        'cancel'            => 'انصراف',
                        'loading'           => 'در حال بارگذاری…',
                        'error'             => 'خطا',
                        'confirm_delete'    => 'حذف شود؟',
                        'no_data'           => 'موردی ثبت نشده است.',
                        'download'          => 'دانلود',
                        'refresh'           => 'به‌روزرسانی',
                        'models_title'      => 'مدل‌های مودم',
                        'auto_discover'     => 'شناسایی خودکار مودم',
                        'profiles_title'    => 'پروفایل‌های تنظیمات',
                        'logs_title'        => 'لاگ‌های عملیات',
                        'agent_title'       => 'پل توسعه (ایجنت)',
                        'agent_last_seen'   => 'آخرین حضور ایجنت',
                        'agent_offline'     => 'ایجنت متصل نیست یا هنوز گزارشی نفرستاده است.',
                        'agent_jobs'        => 'کارهای اخیر',
                        'agent_no_jobs'     => 'کاری در صف نیست.',
                        'agent_type'        => 'نوع',
                        'agent_state'       => 'وضعیت',
                        'agent_created'     => 'ایجاد',
                        'agent_result'      => 'نتیجه',
                        'bridge_key_title'  => 'کلید پل (اتصال ایجنت و توسعه‌دهنده)',
                        'bridge_key_desc'   => 'این کلید مستقل از کلید لایسنس است و فقط برای پل توسعه صادر می‌شود. ایجنت روی سیستمِ متصل به مودم با همین کد اتصال به سایت شما وصل می‌شود؛ هر وقت بخواهید می‌توانید کلید را لغو یا بازتولید کنید — بدون دست‌زدن به لایسنس‌ها.',
                        'bridge_status'     => 'وضعیت پل',
                        'bridge_status_online' => 'متصل',
                        'bridge_status_stale'  => 'آخرین حضور قدیمی است (ایجنت احتمالاً خاموش است)',
                        'bridge_code_label' => 'کد اتصال پل (برای ایجنت)',
                        'bridge_copy'       => 'کپی کد اتصال',
                        'bridge_create'     => 'ساخت کلید پل',
                        'bridge_regen'      => 'بازتولید کلید',
                        'bridge_revoke'     => 'لغو کلید',
                        'bridge_regen_confirm' => 'کلید قبلی باطل و کلید جدید ساخته شود؟ (باید در ایجنت هم به‌روزرسانی شود)',
                        'bridge_revoke_confirm' => 'کلید پل لغو شود؟ ایجنت‌های متصل با این کلید قطع می‌شوند.',
                        'bridge_key_missing' => 'هنوز کلیدی برای پل ساخته نشده است. با دکمهٔ زیر کلید بسازید.',
                        'bridge_ssl_note'   => 'اگر گواهی SSL هاست شما معتبر نیست (سلف‌ساین/خطای SSL)، نیازی به تنظیم دستی نیست — برنامه و ایجنت از نسخهٔ 0.8.1 به‌صورت خودکار بدون اعتبارسنجی گواهی و در صورت لزوم روی HTTP وصل می‌شوند. برای امنیت کامل گواهی معتبر (مثل Let\'s Encrypt) نصب کنید.',
                        'bridge_notice_created' => 'کلید پل ساخته شد. کد اتصال را کپی و در ایجنت وارد کنید.',
                        'bridge_notice_revoked' => 'کلید پل لغو شد. ایجنت با این کلید دیگر متصل نمی‌شود.',
                        'bridge_notice_job'  => 'کار #%s در صف پل قرار گرفت — تا اجرای ایجنت در انتظار می‌ماند.',
                        'bridge_manual_title' => 'فرمان دستی به صف پل (بدون ابزار خارجی)',
                        'bridge_manual_desc' => 'اگر توسعه‌دهنده دسترسی شبکه‌ای نداشت یا برای تست سریع، می‌توانید خودتان مستقیماً از همین‌جا کار در صف بگذارید؛ ایجنت در چرخهٔ بعدی برمی‌دارد و نتیجه در جدول زیر ظاهر می‌شود.',
                        'bridge_manual_type' => 'نوع کار',
                        'bridge_manual_params' => 'پارامترها (JSON — اختیاری)',
                        'bridge_manual_send' => 'قرار دادن در صف',
                        'bridge_manual_target' => 'مقصد (شناسهٔ ماشین)',
                        'bridge_manual_target_any' => 'هر سیستمی (اولین ایجنتی که بردارد)',
                        'machines_title'    => 'سیستم‌های متصل (شناسهٔ ماشین)',
                        'machines_desc'     => 'هر سیستم با یک شناسهٔ رندوم پایدار شناخته می‌شود؛ با یک کلید می‌تواند چند سیستم متصل باشد. برای بررسی/تست روی یک سیستم مشخص، همین شناسه را بگویید تا فرمان دقیقاً به همان ماشین برود — نه به سیستم دیگر. از 0.17.0 ایجنت داخل خود برنامهٔ دسکتاپ ادغام شده و پنجرهٔ جداگانه لازم نیست.',
                        'machines_none'     => 'هنوز سیستمی گزارش نداده است (برنامهٔ دسکتاپ یا ایجنت را روی سیستمِ متصل به مودم باز کنید).',
                        'machines_id'       => 'شناسهٔ ماشین',
                        'machines_host'     => 'نام سیستم',
                        'machines_mode'     => 'حالت',
                        'machines_version'  => 'نسخه',
                        'machines_seen'     => 'آخرین حضور',
                        'bridge_steps_title' => 'راه‌اندازی در ۳ گام',
                        'bridge_step1'      => '۱) کد اتصال بالا را کپی کنید (بخش بعد از # همان کلید پل است).',
                        'bridge_step2'      => '۲) روی سیستمِ متصل به مودم، در پوشهٔ ایجنت اجرا کنید: python cfg_agent.py --setup و در مرحلهٔ Transport گزینهٔ http را انتخاب و کد را بچسبانید.',
                        'bridge_step3'      => '۳) ایجنت را اجرا کنید: python cfg_agent.py — اگر وضعیت بالا «متصل» شد، پل برقرار است و توسعه‌دهنده می‌تواند فرمان/بسته بفرستد و لاگ بگیرد.',
                        'backups_title'     => 'بکاپ‌ها و بازیابی',
                        'restore'           => 'بازگردانی',
                        'upload'            => 'آپلود',
                        'host_label'        => 'آدرس مودم',
                        'conn_test'         => 'تست اتصال',
                        'detect_btn'        => '۱. شناسایی مودم',
                        'apply_btn'         => '۲. انجام تنظیمات (بر اساس پروفایل انتخابی)',
                        'profile_select'    => 'پروفایل تنظیمات',
                        'model_manual_admin' => 'مدل مودم (انتخاب دستی — فقط مدیرکل)',
                        'auto_detect_note'  => 'برای کاربران عادی مدل همیشه خودکار از مودم شناسایی می‌شود.',
                        'offline_note'      => 'تمام مراحل روی شبکه محلی و بدون نیاز به اینترنت انجام می‌شود.',
                        'global_profiles'   => 'پروفایل‌های عمومی مدل',
                        'user_profiles'     => 'پروفایل‌های اختصاصی شما',
                        'detecting'         => 'در حال شناسایی مودم...',
                        'preparing'         => 'در حال دریافت و ویرایش کانفیگ...',
                        'flashing'          => 'در حال فلش و ریبوت مودم...',
                        'waiting'           => 'مودم در حال راه‌اندازی مجدد است؛ منتظر بمانید...',
                        'verifying'         => 'در حال راستی‌آزمایی تنظیمات...',
                        'done'              => 'پیکربندی با موفقیت انجام شد',
                        'failed'            => 'عملیات ناموفق بود',
                        'notFound'          => 'مودم شناسایی نشد — اتصال و IP را بررسی کنید',
                        'wifiApplied'       => 'WiFi با مشخصات زیر پیکربندی شد',
                                                'login_required'    => 'برای استفاده از ابزار پیکربندی باید وارد سایت شوید.',
                                                'new_profile'       => 'پروفایل جدید',
                                                'hw_version'        => 'نسخه سخت‌افزار',
                                                'sw_version'        => 'نسخه نرم‌افزار',
                                                'wifi_row'          => 'وایفای',
                                                'wifi_check_later'  => 'در مرحله بعد بررسی می‌شود',
                                                'wifi_has'          => 'دارد',
                                                'wifi_not'          => 'ندارد',
                                                'detected_card'     => 'مودم شناسایی شد',
                                                'band'              => 'باند',
                );
                $en = array(
                        'plugin_tagline'    => 'Automated fiber modem provisioning tool',
                        'menu_models'       => 'Modem Models',
                        'menu_profiles'     => 'Config Profiles',
                        'menu_backups'      => 'Backups & Restore',
                        'menu_logs'         => 'Operation Logs',
                        'menu_users'        => 'Users & API Keys',
                        'menu_settings'     => 'Settings',
                        'users_title'       => 'Users & API Keys',
                        'users_hint'        => 'Create an API key per user so the Configurator app (desktop/mobile) can sync with this site. The full key is shown only once.',
                        'api_address'       => 'Central API address',
                        'api_address_hint'  => 'This is the base REST address of the Configurator app API. The combined "connection code" shown when creating a key = this address + the access key (joined with #); paste just that code in the app.',
                        'copy'              => 'Copy',
                        'copied'            => 'Copied',
                        'copy_failed'       => 'Automatic copy failed — select and copy manually',
                        'connection_code'   => 'Connection code (API address + key)',
                        'connection_code_hint' => 'This code contains the API address and the access key; enter only this single string in the Configurator app.',
                        'create_key'        => 'Create API key',
                        'select_user'       => 'Select user',
                        'key_note'          => 'Note (optional)',
                        'key_created'       => 'Key created — it stays visible and copyable in the table below:',
                        'key_prefix'        => 'Key',
                        'key_full'          => 'Full key + connection code',
                        'key_show'          => 'Show',
                        'key_hide'          => 'Hide',
                        'key_legacy_hint'   => 'Legacy keys are stored hashed and cannot be shown — create a new key',
                        'key_status'        => 'Status',
                        'key_created_at'    => 'Created',
                        'key_last_used'     => 'Last used',
                        'log_delete_one'        => 'Delete this log',
                        'log_delete_one_confirm' => 'Delete log %s?',
                        'log_delete_all'        => 'Delete ALL logs',
                        'log_delete_all_confirm' => 'Permanently delete ALL logs?',
                        'revoke'            => 'Revoke',
                        'delete'            => 'Delete',
                        'assignments_title' => 'Per-user config profiles',
                        'assignments_hint'  => 'Define dedicated profiles per user: pick the modem model, name the profile and fill the values. These appear only for that user in the app/tool page.',
                        'add_user_profile'  => 'Add profile for user',
                        'profile_name'      => 'Profile name',
                        'copy_from_model'   => 'Copy values from model profile (optional)',
                        'save'              => 'Save',
                        'cancel'            => 'Cancel',
                        'loading'           => 'Loading…',
                        'error'             => 'Error',
                        'confirm_delete'    => 'Delete?',
                        'no_data'           => 'Nothing recorded yet.',
                        'download'          => 'Download',
                        'refresh'           => 'Refresh',
                        'models_title'      => 'Modem Models',
                        'auto_discover'     => 'Auto-detect connected modem',
                        'profiles_title'    => 'Config Profiles',
                        'logs_title'        => 'Operation Logs',
                        'agent_title'       => 'Dev Bridge (Agent)',
                        'agent_last_seen'   => 'Agent last seen',
                        'agent_offline'     => 'Agent not connected (no heartbeat yet).',
                        'agent_jobs'        => 'Recent jobs',
                        'agent_no_jobs'     => 'No jobs queued yet.',
                        'agent_type'        => 'Type',
                        'agent_state'       => 'Status',
                        'agent_created'     => 'Created',
                        'agent_result'      => 'Result',
                        'bridge_key_title'  => 'Bridge key (agent ↔ developer link)',
                        'bridge_key_desc'   => 'This key is independent of the license key and is issued only for the dev bridge. The agent on the modem-connected PC connects to your site with this connection code. You can revoke or regenerate it any time — licenses stay untouched.',
                        'bridge_status'     => 'Bridge status',
                        'bridge_status_online' => 'Connected',
                        'bridge_status_stale'  => 'Last heartbeat is old (agent probably stopped)',
                        'bridge_code_label' => 'Bridge connection code (for the agent)',
                        'bridge_copy'       => 'Copy connection code',
                        'bridge_create'     => 'Create bridge key',
                        'bridge_regen'      => 'Regenerate key',
                        'bridge_revoke'     => 'Revoke key',
                        'bridge_regen_confirm' => 'Invalidate the old key and create a new one? (update it in the agent too)',
                        'bridge_revoke_confirm' => 'Revoke the bridge key? Connected agents using it will be cut off.',
                        'bridge_key_missing' => 'No bridge key exists yet. Create one with the button below.',
                        'bridge_ssl_note'   => 'If your host\'s SSL certificate is invalid (self-signed/SSL error), no manual setup is needed — since v0.8.1 the app and agent connect automatically without certificate verification, or over plain HTTP when required. Install a valid certificate (e.g. Let\'s Encrypt) for full security.',
                        'bridge_notice_created' => 'Bridge key created. Copy the connection code into the agent.',
                        'bridge_notice_revoked' => 'Bridge key revoked. Agents using it can no longer connect.',
                        'bridge_notice_job'  => 'Job #%s queued on the bridge — the agent will pick it up on its next poll.',
                        'bridge_manual_title' => 'Manual job to the bridge queue (no external tooling)',
                        'bridge_manual_desc' => 'If the developer has no network access, or for a quick test, you can queue a job right here; the agent picks it up on the next poll and the result appears in the table below.',
                        'bridge_manual_type' => 'Job type',
                        'bridge_manual_params' => 'Params (JSON — optional)',
                        'bridge_manual_send' => 'Queue job',
                        'bridge_manual_target' => 'Target (machine ID)',
                        'bridge_manual_target_any' => 'Any system (first agent to pick it up)',
                        'machines_title'    => 'Connected systems (machine IDs)',
                        'machines_desc'     => 'Every PC gets one stable random ID; several systems may share one key. To inspect/test a SPECIFIC system, quote its ID so the job goes exactly to that machine — never to another. Since 0.17.0 the agent is merged into the desktop app itself (no separate window needed).',
                        'machines_none'     => 'No system has reported yet (open the desktop app or the agent on the modem-connected PC).',
                        'machines_id'       => 'Machine ID',
                        'machines_host'     => 'Host',
                        'machines_mode'     => 'Mode',
                        'machines_version'  => 'Version',
                        'machines_seen'     => 'Last seen',
                        'bridge_steps_title' => 'Setup in 3 steps',
                        'bridge_step1'      => '1) Copy the connection code above (the part after # is the bridge key).',
                        'bridge_step2'      => '2) On the modem-connected PC, run: python cfg_agent.py --setup — choose the http transport and paste the code.',
                        'bridge_step3'      => '3) Run the agent: python cfg_agent.py — once the status above shows Connected, the bridge is live and the developer can send jobs/packages and pull logs.',
                        'backups_title'     => 'Backups & Restore',
                        'restore'           => 'Restore',
                        'upload'            => 'Upload',
                        'host_label'        => 'Modem address',
                        'conn_test'         => 'Connection test',
                        'detect_btn'        => '1. Detect modem',
                        'apply_btn'         => '2. Apply settings (selected profile)',
                        'profile_select'    => 'Config profile',
                        'model_manual_admin' => 'Modem model (manual — admin only)',
                        'auto_detect_note'  => 'For regular users the model is always auto-detected from the modem.',
                        'offline_note'      => 'Everything runs on the local network — no internet needed.',
                        'global_profiles'   => 'Model global profiles',
                        'user_profiles'     => 'Your dedicated profiles',
                        'detecting'         => 'Detecting modem…',
                        'preparing'         => 'Fetching and editing configuration…',
                        'flashing'          => 'Flashing and rebooting modem…',
                        'waiting'           => 'Modem is rebooting; please wait…',
                        'verifying'         => 'Verifying settings…',
                        'done'              => 'Provisioning completed successfully',
                        'failed'            => 'Operation failed',
                        'notFound'          => 'Modem not detected — check connection and IP',
                        'wifiApplied'       => 'WiFi provisioned with the following credentials',
                );
                self::$cache = ( 'fa' === self::lang() ) ? $fa : $en;
                return self::$cache;
        }
}
