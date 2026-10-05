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
                        'key_created'       => 'کلید ساخته شد — همین حالا کپی کنید (دوباره نمایش داده نمی‌شود):',
                        'key_prefix'        => 'کلید',
                        'key_status'        => 'وضعیت',
                        'key_created_at'    => 'ساخت',
                        'key_last_used'     => 'آخرین استفاده',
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
                        'key_created'       => 'Key created — copy it now (it will not be shown again):',
                        'key_prefix'        => 'Key',
                        'key_status'        => 'Status',
                        'key_created_at'    => 'Created',
                        'key_last_used'     => 'Last used',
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
