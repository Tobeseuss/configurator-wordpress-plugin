<?php
/**
 * پنل مدیریت Configrator: منوی مستقل + صفحات مدل‌ها/پروفایل‌ها/لاگ‌ها/تنظیمات.
 *
 * رابط کاربری صفحات داینامیک با REST و جاوااسکریپت (configrator-admin.js) کار می‌کند.
 *
 * @package configrator
 */

if ( ! defined( 'ABSPATH' ) ) {
        exit;
}

class Configrator_Admin {

        public static function init() {
                add_action( 'admin_menu', array( __CLASS__, 'add_menu' ) );
                add_action( 'admin_enqueue_scripts', array( __CLASS__, 'enqueue' ) );
                add_action( 'admin_post_configrator_download_bundle', array( __CLASS__, 'handle_download_bundle' ) );
                add_action( 'admin_post_configrator_download_all', array( __CLASS__, 'handle_download_all' ) );
                add_action( 'admin_post_configrator_download_firmware', array( __CLASS__, 'handle_download_firmware' ) );
                add_action( 'admin_post_configrator_upload_backup', array( __CLASS__, 'handle_upload_backup' ) );
                add_action( 'admin_post_configrator_bridge_key', array( __CLASS__, 'handle_bridge_key' ) );
        }

        public static function add_menu() {
                add_menu_page( 'Configrator', 'Configrator', 'manage_options', 'configrator', array( __CLASS__, 'render_models' ), 'dashicons-networking', 58 );
                add_submenu_page( 'configrator', Configrator_I18n::t( 'models_title' ), Configrator_I18n::t( 'models_title' ), 'manage_options', 'configrator', array( __CLASS__, 'render_models' ) );
                add_submenu_page( 'configrator', Configrator_I18n::t( 'profiles_title' ), Configrator_I18n::t( 'profiles_title' ), 'manage_options', 'configrator-profiles', array( __CLASS__, 'render_profiles' ) );
                add_submenu_page( 'configrator', Configrator_I18n::t( 'backups_title' ), Configrator_I18n::t( 'backups_title' ), 'manage_options', 'configrator-backups', array( __CLASS__, 'render_backups' ) );
                add_submenu_page( 'configrator', Configrator_I18n::t( 'users_title' ), Configrator_I18n::t( 'users_title' ), 'manage_options', 'configrator-users', array( __CLASS__, 'render_users' ) );
                add_submenu_page( 'configrator', Configrator_I18n::t( 'logs_title' ), Configrator_I18n::t( 'logs_title' ), 'manage_options', 'configrator-logs', array( __CLASS__, 'render_logs' ) );
                add_submenu_page( 'configrator', Configrator_I18n::t( 'agent_title' ), Configrator_I18n::t( 'agent_title' ), 'manage_options', 'configrator-agent', array( __CLASS__, 'render_agent' ) );
                add_submenu_page( 'configrator', Configrator_I18n::t( 'menu_settings' ), Configrator_I18n::t( 'menu_settings' ), 'manage_options', 'configrator-settings', array( __CLASS__, 'render_settings' ) );
        }

        /* ---------------- دانلود/آپلود بکاپ (admin-post) ---------------- */

        private static function guard_backup_action( $nonce_action ) {
                if ( ! current_user_can( 'manage_options' ) ) {
                        wp_die( 'دسترسی مجاز نیست' );
                }
                if ( ! isset( $_GET['_wpnonce'] ) || ! wp_verify_nonce( sanitize_text_field( $_GET['_wpnonce'] ), $nonce_action ) ) {
                        wp_die( 'nonce نامعتبر است' );
                }
        }

        private static function stream_file( $path, $download_name ) {
                if ( ! is_file( $path ) ) {
                        wp_die( 'فایل یافت نشد' );
                }
                nocache_headers();
                header( 'Content-Type: application/zip' );
                header( 'Content-Disposition: attachment; filename="' . $download_name . '"' );
                header( 'Content-Length: ' . filesize( $path ) );
                readfile( $path );
                exit;
        }

        public static function handle_download_bundle() {
                self::guard_backup_action( 'cfg_backup_dl' );
                // v0.10.0 — scope=remote → دانلود بکاپ آپلودی برنامهٔ دسکتاپ (user-N/remote-….zip).
                $scope = sanitize_text_field( isset( $_GET['scope'] ) ? $_GET['scope'] : '' );
                if ( 'remote' === $scope ) {
                        $file = isset( $_GET['file'] ) ? sanitize_text_field( $_GET['file'] ) : '';
                        if ( ! preg_match( '/^user-\d+\/remote-[A-Za-z0-9\-\.]+\.zip$/', $file ) ) {
                                wp_die( 'file نامعتبر است' );
                        }
                        self::stream_file( Configrator_Plugin::storage_path( 'remote-backups/' . $file ), basename( $file ) );
                }
                $id = preg_replace( '/[^a-z0-9\-]/i', '', isset( $_GET['id'] ) ? sanitize_text_field( $_GET['id'] ) : '' );
                self::stream_file( Configrator_Backup::dir() . '/' . $id . '.zip', $id . '.zip' );
        }

        public static function handle_download_all() {
                self::guard_backup_action( 'cfg_backup_dl' );
                if ( ! class_exists( 'ZipArchive' ) ) {
                        wp_die( 'افزونه zip در PHP فعال نیست' );
                }
                $tmp = sys_get_temp_dir() . '/configrator-all-' . wp_generate_password( 6, false, false ) . '.zip';
                $zip = new ZipArchive();
                if ( true !== $zip->open( $tmp, ZipArchive::CREATE | ZipArchive::OVERWRITE ) ) {
                        wp_die( 'ساخت zip ناموفق بود' );
                }
                foreach ( Configrator_Backup::list_bundles() as $b ) {
                        $zip->addFile( Configrator_Backup::dir() . '/' . $b['id'] . '.zip', $b['id'] . '.zip' );
                }
                $zip->close();
                self::stream_file( $tmp, 'configrator-backups-' . gmdate( 'Ymd-His' ) . '.zip' );
        }

        public static function handle_download_firmware() {
                self::guard_backup_action( 'cfg_backup_dl' );
                $fwid = preg_replace( '/[^a-z0-9\-]/i', '', isset( $_GET['fwid'] ) ? sanitize_text_field( $_GET['fwid'] ) : '' );
                self::stream_file( Configrator_Backup::fw_archive_path( $fwid ), 'firmware-' . $fwid . '.zip' );
        }

        public static function handle_upload_backup() {
                if ( ! current_user_can( 'manage_options' ) ) {
                        wp_die( 'دسترسی مجاز نیست' );
                }
                $back = admin_url( 'admin.php?page=configrator-backups' );
                try {
                        check_admin_referer( 'cfg_backup_upload' );
                        if ( empty( $_FILES['backupzip'] ) || ! is_uploaded_file( $_FILES['backupzip']['tmp_name'] ) ) {
                                throw new RuntimeException( 'فایلی آپلود نشد' );
                        }
                        $res = Configrator_Backup::save_uploaded( $_FILES['backupzip']['tmp_name'], sanitize_file_name( $_FILES['backupzip']['name'] ) );
                        Configrator_Plugin::log( 'backup uploaded: ' . $res['id'] );
                        wp_safe_redirect( add_query_arg( 'cfg_uploaded', $res['id'], $back ) );
                } catch ( RuntimeException $e ) {
                        wp_safe_redirect( add_query_arg( 'cfg_upload_error', rawurlencode( $e->getMessage() ), $back ) );
                }
                exit;
        }

        public static function enqueue( $hook ) {
                if ( false === strpos( (string) $hook, 'configrator' ) ) {
                        return;
                }
                wp_enqueue_style( 'configrator-admin', CONFIGRATOR_URL . 'assets/css/configrator.css', array(), CONFIGRATOR_VERSION );
                wp_enqueue_script( 'configrator-admin', CONFIGRATOR_URL . 'assets/js/configrator-admin.js', array(), CONFIGRATOR_VERSION, true );
                wp_localize_script( 'configrator-admin', 'ConfigratorAdminCfg', array(
                        'rest'     => esc_url_raw( rest_url( 'configrator/v1' ) ),
                        'api_base' => esc_url_raw( Configrator_Api::api_base() ),
                        'nonce'    => wp_create_nonce( 'wp_rest' ),
                        'page'     => isset( $_GET['page'] ) ? sanitize_key( $_GET['page'] ) : 'configrator',
                        'i18n'     => Configrator_I18n::js_dict(),
                        'dir'      => Configrator_I18n::dir(),
                        'lang'     => Configrator_I18n::lang(),
                ) );
                wp_localize_script( 'configrator-admin', 'ConfigratorAdminUrls', array(
                        'admin' => esc_url_raw( admin_url( 'admin-post.php' ) ),
                ) );
        }

        /**
         * صفحه مدل‌های مودم: فهرست + تعریف با شناسایی خودکار + مستندات هر مدل.
         */
        public static function render_models() {
                if ( ! current_user_can( 'manage_options' ) ) {
                        return;
                }
                ?>
                <div class="wrap cfg-admin" dir="rtl" id="cfg-models-page">
                        <h1><?php Configrator_I18n::e( 'models_title' ); ?></h1>
                        <p class="cfg-hint">برای هر مدل مودم، ساختار دسترسی، محل فایل تنظیمات و اسکیمای تنظیماتِ قابل اعمال اینجا ثبت می‌شود. مدل‌ها را می‌توانید با اتصال همان مودم به این سیستم و کلیک «شناسایی خودکار» بسازید.</p>

                        <div class="cfg-card">
                                <h2 style="margin-top:0"><?php Configrator_I18n::e( 'auto_discover' ); ?></h2>
                                <div class="cfg-row">
                                        <label>آدرس مودم متصل به این سیستم:</label>
                                        <input type="text" id="cfg-disc-host" class="cfg-input" value="<?php echo esc_attr( Configrator_Settings::get( 'default_modem_ip' ) ); ?>">
                                        <button type="button" class="cfg-btn cfg-primary" id="cfg-disc-run"><?php Configrator_I18n::e( 'auto_discover' ); ?></button>
                                </div>
                                <div id="cfg-disc-progress" class="cfg-progress cfg-hidden"><div class="cfg-progress-bar"></div></div>
                                <div id="cfg-disc-log" class="cfg-log cfg-hidden"></div>
                        </div>

                        <div id="cfg-disc-result" class="cfg-hidden"></div>

                        <div class="cfg-card" style="margin-top:24px">
                                <h2 style="margin-top:0">مدل آزمایشی با فایل کانفیگ <span style="color:#d63638">#آزمایشی</span></h2>
                                <p class="cfg-hint">فایل بکاپ کانفیگ مودم (خروجی Export Configuration مودم‌های هوآوی — XML) را آپلود کنید؛ مدل جدید با هشتگ #آزمایشی ساخته می‌شود و وقتی در اپ دسکتاپ انتخاب و اعمال شود، همین فایل روی مودم نوشته می‌شود (کل کانفیگ جایگزین می‌شود + ریبوت). آپلود مجدد با همان نام مدل، فایل را به‌روز می‌کند.</p>
                                <div class="cfg-row">
                                        <label>نام مدل (Base Model):</label>
                                        <input type="text" id="cfg-bundle-model" class="cfg-input" placeholder="EG8145X6">
                                </div>
                                <div class="cfg-row">
                                        <label>نام نمایشی (اختیاری):</label>
                                        <input type="text" id="cfg-bundle-display" class="cfg-input" placeholder="Huawei EG8145X6">
                                </div>
                                <div class="cfg-row">
                                        <label>فریمور (اختیاری):</label>
                                        <input type="text" id="cfg-bundle-sw" class="cfg-input" placeholder="V3R017C10S120">
                                </div>
                                <div class="cfg-row">
                                        <label>فایل کانفیگ XML:</label>
                                        <input type="file" id="cfg-bundle-file" accept=".xml,text/xml" style="max-width:340px">
                                        <button type="button" class="cfg-btn cfg-primary" id="cfg-bundle-upload">آپلود و ساخت مدل</button>
                                </div>
                                <div id="cfg-bundle-result" class="cfg-log cfg-hidden"></div>
                        </div>

                        <h2 style="margin-top:28px">مدل‌های ثبت‌شده</h2>
                        <div id="cfg-models-list"><p>در حال بارگذاری…</p></div>
                </div>
                <?php
        }

        /**
         * صفحه پروفایل‌ها: برای هر مدل چند پروفایل (پیش‌فرض، مرکز ۱، ...) با فرم داینامیک.
         */
        public static function render_profiles() {
                if ( ! current_user_can( 'manage_options' ) ) {
                        return;
                }
                ?>
                <div class="wrap cfg-admin" dir="rtl" id="cfg-profiles-page">
                        <h1><?php Configrator_I18n::e( 'profiles_title' ); ?></h1>
                        <p class="cfg-hint">برای هر مدل مودم می‌توانید چند پروفایل تعریف کنید (مثلاً «تنظیمات پیش‌فرض»، «مرکز ۱»، «مرکز ۲»). مقادیر پیش‌فرض هر فیلد از خود مودم آمده و در صفحه ابزار، تکنسین پروفایل موردنظر را انتخاب می‌کند.</p>

                        <div class="cfg-card">
                                <div class="cfg-row">
                                        <label>مدل مودم:</label>
                                        <select id="cfg-prof-model" class="cfg-input"></select>
                                        <button type="button" class="cfg-btn" id="cfg-prof-new"><?php Configrator_I18n::e( 'add_user_profile' ); ?></button>
                                </div>
                                <div class="cfg-row">
                                        <label>آدرس مودم متصل به این سیستم (برای شناسایی خودکار):</label>
                                        <input type="text" id="cfg-autodisc-host" class="cfg-input" value="<?php echo esc_attr( Configrator_Settings::get( 'default_modem_ip' ) ); ?>">
                                </div>
                        </div>

                        <div id="cfg-prof-list"></div>
                        <div id="cfg-prof-editor" class="cfg-hidden"></div>
                </div>
                <?php
        }

        /**
         * صفحه بکاپ‌ها و بازیابی.
         */
        public static function render_backups() {
                if ( ! current_user_can( 'manage_options' ) ) {
                        return;
                }
                $dl_nonce = wp_create_nonce( 'cfg_backup_dl' );
                $notice   = '';
                if ( isset( $_GET['cfg_uploaded'] ) ) {
                        $notice = '<div class="notice notice-success"><p>بکاپ با شناسه <strong>' . esc_html( sanitize_text_field( $_GET['cfg_uploaded'] ) ) . '</strong> آپلود و ثبت شد.</p></div>';
                } elseif ( isset( $_GET['cfg_upload_error'] ) ) {
                        $notice = '<div class="notice notice-error"><p>خطای آپلود: ' . esc_html( sanitize_text_field( rawurldecode( $_GET['cfg_upload_error'] ) ) ) . '</p></div>';
                }
                ?>
                <div class="wrap cfg-admin" dir="rtl" id="cfg-backups-page" data-dlnonce="<?php echo esc_attr( $dl_nonce ); ?>">
                        <h1><?php Configrator_I18n::e( 'backups_title' ); ?></h1>
                        <?php echo $notice; // phpcs:ignore ?>
                        <p class="cfg-hint">بعد از هر عملیات، یک باندل zip (کانفیگ XML، فایل بارگذاری‌شده، hw_boardinfo، مشخصات دستگاه و جدول پارتیشن‌ها) ساخته می‌شود. باندل‌ها <?php echo esc_html( Configrator_Settings::get( 'backup_retention_hours' ) ); ?> ساعت نگهداری می‌شوند (قابل تغییر در تنظیمات). آرشیو فریمور به‌ازای هر نسخه، جداگانه و بدون انقضا ذخیره می‌شود.</p>

                        <div class="cfg-card">
                                <h2 style="margin-top:0">آپلود بکاپ برای بازیابی</h2>
                                <form method="post" action="<?php echo esc_url( admin_url( 'admin-post.php' ) ); ?>" enctype="multipart/form-data">
                                        <input type="hidden" name="action" value="configrator_upload_backup">
                                        <?php wp_nonce_field( 'cfg_backup_upload' ); ?>
                                        <input type="file" name="backupzip" accept=".zip" required>
                                        <button type="submit" class="cfg-btn">آپلود</button>
                                </form>
                        </div>

                        <div class="cfg-card">
                                <h2 style="margin-top:0">بازگردانی از باندل</h2>
                                <div class="cfg-row">
                                        <label>آدرس مودم مقصد:</label>
                                        <input type="text" id="cfg-restore-host" class="cfg-input" value="<?php echo esc_attr( Configrator_Settings::get( 'default_modem_ip' ) ); ?>">
                                </div>
                                <p class="cfg-hint">قبل از بازگردانی، وضعیت فعلی مودم به‌صورت باندل جداگانه بکاپ گرفته می‌شود (بازیابیِ خودش هم قابل برگشت است)؛ سپس کانفیگ باندل اعمال و مودم ریبوت می‌شود. مدل مودم همیشه خودکار از مودم شناسایی می‌شود.</p>
                        </div>

                        <h2>باندل‌های بکاپ</h2>
                        <div class="cfg-row">
                                <a class="cfg-btn" href="<?php echo esc_url( wp_nonce_url( admin_url( 'admin-post.php?action=configrator_download_all' ), 'cfg_backup_dl' ) ); ?>"><?php Configrator_I18n::e( 'download' ); ?> (zip)</a>
                                <button type="button" class="cfg-btn" id="cfg-bk-refresh"><?php Configrator_I18n::e( 'refresh' ); ?></button>
                        </div>
                        <div id="cfg-bk-list"><p>در حال بارگذاری…</p></div>

                        <h2>بکاپ‌های آپلودی برنامهٔ دسکتاپ (بر اساس سریال مودم)</h2>
                        <div id="cfg-bk-remote-list"><p>در حال بارگذاری…</p></div>

                        <h2>آرشیو فریمور</h2>
                        <div id="cfg-fw-list"><p>در حال بارگذاری…</p></div>
                </div>
                <?php
        }

        /**
         * صفحه کاربران و کلیدهای API + پروفایل اختصاصی هر کاربر.
         */
        public static function render_users() {
                if ( ! current_user_can( 'manage_options' ) ) {
                        return;
                }
                ?>
                <div class="wrap cfg-admin" dir="<?php echo esc_attr( Configrator_I18n::dir() ); ?>" id="cfg-users-page">
                        <h1><?php Configrator_I18n::e( 'users_title' ); ?></h1>
                        <p class="cfg-hint"><?php Configrator_I18n::e( 'users_hint' ); ?></p>

                        <div class="cfg-card">
                                <h2 style="margin-top:0"><?php Configrator_I18n::e( 'api_address' ); ?></h2>
                                <p class="cfg-hint"><?php Configrator_I18n::e( 'api_address_hint' ); ?></p>
                                <div class="cfg-row">
                                        <input type="text" id="cfg-api-base" class="cfg-input" readonly style="direction:ltr;min-width:420px" value="<?php echo esc_attr( Configrator_Api::api_base() ); ?>">
                                        <button type="button" class="cfg-btn" id="cfg-api-base-copy"><?php Configrator_I18n::e( 'copy' ); ?></button>
                                </div>
                        </div>

                        <div class="cfg-card">
                                <h2 style="margin-top:0"><?php Configrator_I18n::e( 'create_key' ); ?></h2>
                                <div class="cfg-row">
                                        <select id="cfg-key-user" class="cfg-input" style="min-width:220px"></select>
                                        <input type="text" id="cfg-key-note" class="cfg-input" placeholder="<?php Configrator_I18n::e( 'key_note' ); ?>">
                                        <button type="button" class="cfg-btn cfg-primary" id="cfg-key-create"><?php Configrator_I18n::e( 'create_key' ); ?></button>
                                </div>
                                <div id="cfg-key-new" class="cfg-card cfg-ok cfg-hidden"></div>
                        </div>

                        <h2><?php Configrator_I18n::e( 'key_prefix' ); ?>s</h2>
                        <div id="cfg-keys-list"><p><?php Configrator_I18n::e( 'loading' ); ?></p></div>

                        <h2 style="margin-top:28px"><?php Configrator_I18n::e( 'assignments_title' ); ?></h2>
                        <p class="cfg-hint"><?php Configrator_I18n::e( 'assignments_hint' ); ?></p>
                        <div class="cfg-card">
                                <div class="cfg-row">
                                        <label><?php Configrator_I18n::e( 'select_user' ); ?>:</label>
                                        <select id="cfg-up-user" class="cfg-input" style="min-width:220px"></select>
                                        <button type="button" class="cfg-btn" id="cfg-up-new"><?php Configrator_I18n::e( 'add_user_profile' ); ?></button>
                                </div>
                        </div>
                        <div id="cfg-up-list"></div>
                        <div id="cfg-up-editor" class="cfg-hidden"></div>
                </div>
                <?php
        }

        /**
         * صفحه لاگ‌ها.
         */
        public static function render_logs() {
                if ( ! current_user_can( 'manage_options' ) ) {
                        return;
                }
                ?>
                <div class="wrap cfg-admin" dir="rtl" id="cfg-logs-page">
                        <h1><?php Configrator_I18n::e( 'logs_title' ); ?></h1>
                        <p class="cfg-hint">کل مکالمه تلنت، گام‌ها و خطاهای هر عملیات اینجا ذخیره می‌شود. هنگام بروز مشکل، لاگ عملیات مربوطه را باز کرده و محتوای آن را ارسال کنید. (لاگ‌های قدیمی‌تر از ۳۰ روز خودکار حذف می‌شوند)</p>
                        <div class="cfg-row">
                                <select id="cfg-log-select" class="cfg-input" style="min-width:340px"></select>
                                <button type="button" class="cfg-btn" id="cfg-log-refresh"><?php Configrator_I18n::e( 'refresh' ); ?></button>
                        </div>
                        <pre id="cfg-log-content" class="cfg-log" style="max-height:520px">لاگی انتخاب نشده است.</pre>
                </div>
                <?php
        }

        /**
         * مدیریت کلید پل (ساخت/بازتولید/لغو) — admin-post با nonce.
         */
        public static function handle_bridge_key() {
                if ( ! current_user_can( 'manage_options' ) ) {
                        wp_die( 'دسترسی مجاز نیست' );
                }
                if ( ! isset( $_POST['_wpnonce'] ) || ! wp_verify_nonce( sanitize_text_field( wp_unslash( $_POST['_wpnonce'] ) ), 'cfg_bridge_manage' ) ) {
                        wp_die( 'nonce نامعتبر است' );
                }
                $action = isset( $_POST['bridge_action'] ) ? sanitize_key( wp_unslash( $_POST['bridge_action'] ) ) : '';
                $status = '';
                if ( 'create' === $action || 'regen' === $action ) {
                        Configrator_Agent::generate_bridge_key();
                        $status = 'created';
                } elseif ( 'revoke' === $action ) {
                        Configrator_Agent::revoke_bridge_key();
                        $status = 'revoked';
                } elseif ( 'manual_job' === $action ) {
                        $type   = isset( $_POST['job_type'] ) ? sanitize_text_field( wp_unslash( $_POST['job_type'] ) ) : '';
                        $params = array();
                        if ( ! empty( $_POST['job_params'] ) ) {
                                $decoded = json_decode( wp_unslash( (string) $_POST['job_params'] ), true );
                                if ( is_array( $decoded ) ) {
                                        $params = $decoded;
                                }
                        }
                        if ( '' !== $type ) {
                                $target = isset( $_POST['job_target'] ) ? sanitize_text_field( wp_unslash( $_POST['job_target'] ) ) : '';
                                $jid    = Configrator_Agent::enqueue( $type, $params, 300, $target );
                                $status = 'job' . (int) $jid;
                        }
                }
                wp_safe_redirect( admin_url( 'admin.php?page=configrator-agent&bridge=' . rawurlencode( $status ) ) );
                exit;
        }

        /**
         * صفحه پایش پل توسعه (ایجنت) — کلید پل + حضور + کارهای اخیر.
         */
        public static function render_agent() {
                if ( ! current_user_can( 'manage_options' ) ) {
                        return;
                }
                $hb    = get_transient( 'configrator_agent_heartbeat' );
                $jobs  = Configrator_Agent::recent_jobs( 30 );
                $bkey  = Configrator_Agent::bridge_key();
                $bcode = Configrator_Agent::bridge_connection_code();
                $fresh = is_array( $hb ) && ( time() - (int) strtotime( (string) ( $hb['at'] ?? '' ) ) ) < 10 * MINUTE_IN_SECONDS;
                ?>
                <div class="wrap cfg-admin" dir="rtl">
                        <h1><?php Configrator_I18n::e( 'agent_title' ); ?></h1>
                        <?php if ( isset( $_GET['bridge'] ) && 'created' === $_GET['bridge'] ) : ?>
                                <div class="notice notice-success"><p><?php Configrator_I18n::e( 'bridge_notice_created' ); ?></p></div>
                        <?php elseif ( isset( $_GET['bridge'] ) && 'revoked' === $_GET['bridge'] ) : ?>
                                <div class="notice notice-warning"><p><?php Configrator_I18n::e( 'bridge_notice_revoked' ); ?></p></div>
                        <?php elseif ( isset( $_GET['bridge'] ) && 0 === strpos( (string) $_GET['bridge'], 'job' ) ) : ?>
                                <div class="notice notice-success"><p><?php echo esc_html( sprintf( Configrator_I18n::t( 'bridge_notice_job' ), (string) substr( sanitize_text_field( $_GET['bridge'] ), 3 ) ) ); ?></p></div>
                        <?php endif; ?>

                        <h2 class="cfg-sec" style="margin-top:14px"><?php Configrator_I18n::e( 'bridge_key_title' ); ?></h2>
                        <p class="cfg-hint"><?php Configrator_I18n::e( 'bridge_key_desc' ); ?></p>
                        <p class="cfg-hint" style="border-right:3px solid #dba617;padding-right:8px"><?php Configrator_I18n::e( 'bridge_ssl_note' ); ?></p>
                        <table class="widefat striped" style="max-width:860px">
                                <tbody>
                                        <tr>
                                                <th style="width:180px"><?php Configrator_I18n::e( 'bridge_status' ); ?></th>
                                                <td><?php
                                                if ( $fresh ) {
                                                        echo '<span style="color:#00a32a;font-weight:600">● ' . esc_html( Configrator_I18n::t( 'bridge_status_online' ) ) . '</span> — '
                                                                . esc_html( ( $hb['agent_id'] ?? '' ) . ' v' . ( $hb['version'] ?? '' ) . ' · ' . ( $hb['at'] ?? '' ) );
                                                } elseif ( is_array( $hb ) ) {
                                                        echo '<span style="color:#dba617;font-weight:600">○ ' . esc_html( Configrator_I18n::t( 'bridge_status_stale' ) ) . '</span> — '
                                                                . esc_html( ( $hb['agent_id'] ?? '' ) . ' v' . ( $hb['version'] ?? '' ) . ' · ' . ( $hb['at'] ?? '' ) );
                                                } else {
                                                        echo '<span style="color:#8c8f94">○</span> ' . esc_html( Configrator_I18n::t( 'agent_offline' ) );
                                                }
                                                ?></td>
                                        </tr>
                                        <?php if ( '' !== $bcode ) : ?>
                                        <tr>
                                                <th><?php Configrator_I18n::e( 'bridge_code_label' ); ?></th>
                                                <td>
                                                        <input type="text" readonly class="cfg-input" id="cfg-bridge-code" style="width:100%;max-width:720px;direction:ltr;font-family:monospace" value="<?php echo esc_attr( $bcode ); ?>" onclick="this.select()">
                                                        <p>
                                                                <button type="button" class="button button-primary" onclick="var e=document.getElementById('cfg-bridge-code');e.select();try{document.execCommand('copy');}catch(err){}if(navigator.clipboard){navigator.clipboard.writeText(e.value);}"><?php Configrator_I18n::e( 'bridge_copy' ); ?></button>
                                                                <form method="post" action="<?php echo esc_url( admin_url( 'admin-post.php' ) ); ?>" style="display:inline" onsubmit="return confirm('<?php echo esc_js( Configrator_I18n::t( 'bridge_regen_confirm' ) ); ?>');">
                                                                        <input type="hidden" name="action" value="configrator_bridge_key">
                                                                        <input type="hidden" name="bridge_action" value="regen">
                                                                        <?php wp_nonce_field( 'cfg_bridge_manage' ); ?>
                                                                        <button type="submit" class="button"><?php Configrator_I18n::e( 'bridge_regen' ); ?></button>
                                                                </form>
                                                                <form method="post" action="<?php echo esc_url( admin_url( 'admin-post.php' ) ); ?>" style="display:inline" onsubmit="return confirm('<?php echo esc_js( Configrator_I18n::t( 'bridge_revoke_confirm' ) ); ?>');">
                                                                        <input type="hidden" name="action" value="configrator_bridge_key">
                                                                        <input type="hidden" name="bridge_action" value="revoke">
                                                                        <?php wp_nonce_field( 'cfg_bridge_manage' ); ?>
                                                                        <button type="submit" class="button button-link-delete"><?php Configrator_I18n::e( 'bridge_revoke' ); ?></button>
                                                                </form>
                                                        </p>
                                                </td>
                                        </tr>
                                        <?php else : ?>
                                        <tr>
                                                <th><?php Configrator_I18n::e( 'bridge_status' ); ?></th>
                                                <td>
                                                        <?php Configrator_I18n::e( 'bridge_key_missing' ); ?>
                                                        <form method="post" action="<?php echo esc_url( admin_url( 'admin-post.php' ) ); ?>" style="margin-top:8px">
                                                                <input type="hidden" name="action" value="configrator_bridge_key">
                                                                <input type="hidden" name="bridge_action" value="create">
                                                                <?php wp_nonce_field( 'cfg_bridge_manage' ); ?>
                                                                <button type="submit" class="button button-primary"><?php Configrator_I18n::e( 'bridge_create' ); ?></button>
                                                        </form>
                                                </td>
                                        </tr>
                                        <?php endif; ?>
                                </tbody>
                        </table>

                        <h2 class="cfg-sec" style="margin-top:18px"><?php Configrator_I18n::e( 'machines_title' ); ?></h2>
                        <p class="cfg-hint"><?php Configrator_I18n::e( 'machines_desc' ); ?></p>
                        <?php $machines = Configrator_Agent::machines(); ?>
                        <table class="widefat striped" style="max-width:860px">
                                <thead><tr>
                                        <th><?php Configrator_I18n::e( 'machines_id' ); ?></th>
                                        <th><?php Configrator_I18n::e( 'machines_host' ); ?></th>
                                        <th><?php Configrator_I18n::e( 'machines_mode' ); ?></th>
                                        <th><?php Configrator_I18n::e( 'machines_version' ); ?></th>
                                        <th><?php Configrator_I18n::e( 'machines_seen' ); ?></th>
                                </tr></thead>
                                <tbody>
                                <?php if ( ! $machines ) : ?>
                                        <tr><td colspan="5"><?php Configrator_I18n::e( 'machines_none' ); ?></td></tr>
                                <?php else : foreach ( (array) $machines as $mid => $m ) : ?>
                                        <tr>
                                                <td><code style="direction:ltr;display:inline-block;font-weight:600"><?php echo esc_html( $mid ); ?></code>
                                                        <button type="button" class="button button-small" onclick="var c='<?php echo esc_js( $mid ); ?>';if(navigator.clipboard){navigator.clipboard.writeText(c);}else{var i=document.createElement('input');i.value=c;document.body.appendChild(i);i.select();document.execCommand('copy');i.remove();}"><?php esc_html_e( 'کپی', 'configrator' ); ?></button>
                                                </td>
                                                <td><?php echo esc_html( $m['host'] ?? '' ); ?></td>
                                                <td><?php echo esc_html( $m['mode'] ?? '' ); ?></td>
                                                <td><?php echo esc_html( $m['version'] ?? '' ); ?></td>
                                                <td><?php echo esc_html( $m['at'] ?? '' ); ?></td>
                                        </tr>
                                <?php endforeach; endif; ?>
                                </tbody>
                        </table>

                        <h2 class="cfg-sec" style="margin-top:18px"><?php Configrator_I18n::e( 'bridge_steps_title' ); ?></h2>
                        <ol style="max-width:860px">
                                <li><?php Configrator_I18n::e( 'bridge_step1' ); ?></li>
                                <li><?php Configrator_I18n::e( 'bridge_step2' ); ?></li>
                                <li><?php Configrator_I18n::e( 'bridge_step3' ); ?></li>
                        </ol>

                        <h2 class="cfg-sec" style="margin-top:18px"><?php Configrator_I18n::e( 'bridge_manual_title' ); ?></h2>
                        <p class="cfg-hint"><?php Configrator_I18n::e( 'bridge_manual_desc' ); ?></p>
                        <form method="post" action="<?php echo esc_url( admin_url( 'admin-post.php' ) ); ?>" style="max-width:860px">
                                <input type="hidden" name="action" value="configrator_bridge_key">
                                <input type="hidden" name="bridge_action" value="manual_job">
                                <?php wp_nonce_field( 'cfg_bridge_manage' ); ?>
                                <table class="form-table" role="presentation">
                                        <tr><th><?php Configrator_I18n::e( 'bridge_manual_target' ); ?></th>
                                                <td><select name="job_target" style="width:auto;max-width:420px">
                                                        <option value=""><?php Configrator_I18n::e( 'bridge_manual_target_any' ); ?></option>
                                                        <?php foreach ( (array) Configrator_Agent::machines() as $mid => $m ) : ?>
                                                                <option value="<?php echo esc_attr( $mid ); ?>"><?php echo esc_html( $mid . ' — ' . ( $m['host'] ?? '' ) . ' (' . ( $m['version'] ?? '' ) . ')' ); ?></option>
                                                        <?php endforeach; ?>
                                                </select></td></tr>
                                        <tr><th><?php Configrator_I18n::e( 'bridge_manual_type' ); ?></th>
                                                <td><input type="text" name="job_type" class="regular-text" placeholder="sys.info" required></td></tr>
                                        <tr><th><?php Configrator_I18n::e( 'bridge_manual_params' ); ?></th>
                                                <td><textarea name="job_params" rows="3" class="large-text code" placeholder='{"host":"192.168.100.1"}'></textarea></td></tr>
                                </table>
                                <?php submit_button( Configrator_I18n::t( 'bridge_manual_send' ), 'primary', 'submit', false ); ?>
                        </form>

                        <h2 style="margin-top:18px"><?php Configrator_I18n::e( 'agent_jobs' ); ?></h2>
                        <table class="widefat striped">
                                <thead><tr>
                                        <th>ID</th><th><?php Configrator_I18n::e( 'agent_type' ); ?></th><th><?php Configrator_I18n::e( 'agent_state' ); ?></th><th><?php Configrator_I18n::e( 'agent_created' ); ?></th><th><?php Configrator_I18n::e( 'agent_result' ); ?></th>
                                </tr></thead>
                                <tbody>
                                <?php if ( ! $jobs ) : ?>
                                        <tr><td colspan="5"><?php Configrator_I18n::e( 'agent_no_jobs' ); ?></td></tr>
                                <?php else : foreach ( (array) $jobs as $j ) : ?>
                                        <tr>
                                                <td><?php echo (int) $j['id']; ?></td>
                                                <td><code><?php echo esc_html( $j['type'] ); ?></code></td>
                                                <td><?php echo esc_html( $j['status'] . ( null !== $j['ok'] && '' !== $j['ok'] ? ' (' . ( $j['ok'] ? 'ok' : 'fail' ) . ')' : '' ) ); ?></td>
                                                <td><?php echo esc_html( (string) $j['created_at'] ); ?></td>
                                                <td><code style="white-space:pre-wrap;max-width:520px;display:block;max-height:140px;overflow:auto"><?php
                                                        echo esc_html( wp_html_excerpt( (string) wp_json_encode( json_decode( (string) $j['result'], true ), JSON_UNESCAPED_UNICODE ), 1200, '…' ) );
                                                ?></code></td>
                                        </tr>
                                <?php endforeach; endif; ?>
                                </tbody>
                        </table>
                </div>
                <?php
        }

        /**
         * صفحه تنظیمات (فرم قبلی).
         */
        public static function render_settings() {
                if ( ! current_user_can( 'manage_options' ) ) {
                        return;
                }
                $s = Configrator_Settings::all();
                ?>
                <div class="wrap" dir="rtl">
                        <h1>تنظیمات Configrator</h1>
                        <p class="cfg-hint">این تنظیمات به‌عنوان مقادیر سراسری/پیش‌فرض استفاده می‌شوند. برای تنظیمات مخصوص هر مرکز، از «پروفایل‌های تنظیمات» استفاده کنید.</p>
                        <form method="post" action="options.php">
                                <?php settings_fields( 'configrator' ); ?>
                                <h2 class="cfg-sec">اتصال مودم</h2>
                                <table class="form-table" role="presentation">
                                        <tr><th>IP پیش‌فرض مودم</th>
                                                <td><input type="text" name="<?php echo esc_attr( Configrator_Settings::OPTION_KEY ); ?>[default_modem_ip]" value="<?php echo esc_attr( $s['default_modem_ip'] ); ?>" class="regular-text"></td></tr>
                                        <tr><th>کاربر/رمز تلنت</th>
                                                <td>
                                                        <input type="text" name="<?php echo esc_attr( Configrator_Settings::OPTION_KEY ); ?>[telnet_user]" value="<?php echo esc_attr( $s['telnet_user'] ); ?>" class="small-text">
                                                        <input type="text" name="<?php echo esc_attr( Configrator_Settings::OPTION_KEY ); ?>[telnet_pass]" value="<?php echo esc_attr( $s['telnet_pass'] ); ?>" class="small-text">
                                                        <p class="description">پیش‌فرض هوآوی: root / admin</p>
                                                </td></tr>
                                        <tr><th>رمز su (اختیاری)</th>
                                                <td><input type="text" name="<?php echo esc_attr( Configrator_Settings::OPTION_KEY ); ?>[su_pass]" value="<?php echo esc_attr( $s['su_pass'] ); ?>" class="small-text">
                                                        <p class="description">در فریمورهای V3R018 ورود su بدون رمز است؛ فقط برای فریمورهایی که رمز می‌خواهند.</p></td></tr>
                                        <tr><th>IP این ماشین در شبکه مودم</th>
                                                <td><input type="text" name="<?php echo esc_attr( Configrator_Settings::OPTION_KEY ); ?>[wp_lan_ip]" value="<?php echo esc_attr( $s['wp_lan_ip'] ); ?>" class="regular-text" placeholder="مثلاً 192.168.100.56">
                                                        <p class="description">برای انتقال فایل کانفیگ با TFTP لازم است. خالی بگذارید تا از SERVER_ADDR تشخیص داده شود؛ در صورت خطا دستی وارد کنید.</p></td></tr>
                                        <tr><th>پورت TFTP</th>
                                                <td><input type="number" min="1024" max="65535" name="<?php echo esc_attr( Configrator_Settings::OPTION_KEY ); ?>[tftp_port]" value="<?php echo esc_attr( $s['tftp_port'] ); ?>" class="small-text"></td></tr>
                                        <tr><th>حداکثر انتظار برای ریبوت (ثانیه)</th>
                                                <td><input type="number" min="60" max="600" name="<?php echo esc_attr( Configrator_Settings::OPTION_KEY ); ?>[reboot_timeout]" value="<?php echo esc_attr( $s['reboot_timeout'] ); ?>" class="small-text"></td></tr>
                                </table>

                                <h2 class="cfg-sec">بکاپ‌ها و ایمنی</h2>
                                <table class="form-table" role="presentation">
                                        <tr><th>مدت نگهداری بکاپ‌ها روی سرور</th>
                                                <td><input type="number" min="1" max="720" name="<?php echo esc_attr( Configrator_Settings::OPTION_KEY ); ?>[backup_retention_hours]" value="<?php echo esc_attr( $s['backup_retention_hours'] ); ?>" class="small-text"> ساعت
                                                        <p class="description">پیش‌فرض ۷۲ ساعت. بعد از این مدت، باندل‌های بکاپ خودکار حذف می‌شوند (آرشیوهای فریمور مشمول حذف زمانی نمی‌شوند).</p></td></tr>
                                        <tr><th>بکاپ فریمور</th>
                                                <td><label><input type="checkbox" name="<?php echo esc_attr( Configrator_Settings::OPTION_KEY ); ?>[fw_backup_enable]" value="1" <?php checked( $s['fw_backup_enable'], 1 ); ?>> قبل از اعمال تنظیمات، از پارتیشن‌های فریمور بکاپ بگیر</label>
                                                        <p class="description">یک‌بار به‌ازای هر نسخه فریمور ذخیره می‌شود (dedup). فریمور هرگز توسط پلاگین تغییر نمی‌کند؛ این بکاپ برای امکان بازسازی کامل در سطح فلش است.</p></td></tr>
                                </table>

                                <h2 class="cfg-sec">TR-069 پیش‌فرض (یارا) — وقتی پروفایل انتخاب نشود استفاده می‌شود</h2>
                                <table class="form-table" role="presentation">
                                        <tr><th>فعال‌سازی CWMP</th>
                                                <td><label><input type="checkbox" name="<?php echo esc_attr( Configrator_Settings::OPTION_KEY ); ?>[acs_enable]" value="1" <?php checked( $s['acs_enable'], 1 ); ?>> فعال باشد</label></td></tr>
                                        <tr><th>URL سرور ACS</th>
                                                <td><input type="text" name="<?php echo esc_attr( Configrator_Settings::OPTION_KEY ); ?>[acs_url]" value="<?php echo esc_attr( $s['acs_url'] ); ?>" class="regular-text"></td></tr>
                                        <tr><th>کاربر/رمز ACS</th>
                                                <td>
                                                        <input type="text" name="<?php echo esc_attr( Configrator_Settings::OPTION_KEY ); ?>[acs_user]" value="<?php echo esc_attr( $s['acs_user'] ); ?>" class="small-text">
                                                        <input type="text" name="<?php echo esc_attr( Configrator_Settings::OPTION_KEY ); ?>[acs_pass]" value="<?php echo esc_attr( $s['acs_pass'] ); ?>" class="small-text">
                                                </td></tr>
                                        <tr><th>کاربر/رمز Connection Request</th>
                                                <td>
                                                        <input type="text" name="<?php echo esc_attr( Configrator_Settings::OPTION_KEY ); ?>[cr_user]" value="<?php echo esc_attr( $s['cr_user'] ); ?>" class="small-text">
                                                        <input type="text" name="<?php echo esc_attr( Configrator_Settings::OPTION_KEY ); ?>[cr_pass]" value="<?php echo esc_attr( $s['cr_pass'] ); ?>" class="small-text">
                                                </td></tr>
                                        <tr><th>فاصله Inform دوره‌ای (ثانیه)</th>
                                                <td><input type="number" min="10" max="86400" name="<?php echo esc_attr( Configrator_Settings::OPTION_KEY ); ?>[inform_interval]" value="<?php echo esc_attr( $s['inform_interval'] ); ?>" class="small-text"></td></tr>
                                </table>

                                <h2 class="cfg-sec">رِسیپی WAN پیش‌فرض</h2>
                                <table class="form-table" role="presentation">
                                        <tr><th>WAN اینترنت (PPPoE)</th>
                                                <td>
                                                        <label><input type="checkbox" name="<?php echo esc_attr( Configrator_Settings::OPTION_KEY ); ?>[wan_internet_enable]" value="1" <?php checked( $s['wan_internet_enable'], 1 ); ?>> اعمال شود</label><br>
                                                        VLAN <input type="text" class="small-text" name="<?php echo esc_attr( Configrator_Settings::OPTION_KEY ); ?>[wan_internet_vlan]" value="<?php echo esc_attr( $s['wan_internet_vlan'] ); ?>">
                                                        PRI <input type="text" class="small-text" name="<?php echo esc_attr( Configrator_Settings::OPTION_KEY ); ?>[wan_internet_pri]" value="<?php echo esc_attr( $s['wan_internet_pri'] ); ?>">
                                                        اتصال به <input type="text" class="regular-text" name="<?php echo esc_attr( Configrator_Settings::OPTION_KEY ); ?>[wan_internet_bind]" value="<?php echo esc_attr( $s['wan_internet_bind'] ); ?>"><br>
                                                        کاربر PPP <input type="text" class="regular-text" name="<?php echo esc_attr( Configrator_Settings::OPTION_KEY ); ?>[wan_internet_ppp_user]" value="<?php echo esc_attr( $s['wan_internet_ppp_user'] ); ?>" placeholder="خالی = حفظ مقدار موجود">
                                                        رمز PPP <input type="text" class="regular-text" name="<?php echo esc_attr( Configrator_Settings::OPTION_KEY ); ?>[wan_internet_ppp_pass]" value="<?php echo esc_attr( $s['wan_internet_ppp_pass'] ); ?>" placeholder="خالی = حفظ مقدار موجود">
                                                </td></tr>
                                        <tr><th>WAN صوت (VOIP/DHCP)</th>
                                                <td>
                                                        <label><input type="checkbox" name="<?php echo esc_attr( Configrator_Settings::OPTION_KEY ); ?>[wan_voip_enable]" value="1" <?php checked( $s['wan_voip_enable'], 1 ); ?>> اعمال شود (در نبودِ آن ساخته می‌شود)</label><br>
                                                        VLAN <input type="text" class="small-text" name="<?php echo esc_attr( Configrator_Settings::OPTION_KEY ); ?>[wan_voip_vlan]" value="<?php echo esc_attr( $s['wan_voip_vlan'] ); ?>">
                                                        PRI <input type="text" class="small-text" name="<?php echo esc_attr( Configrator_Settings::OPTION_KEY ); ?>[wan_voip_pri]" value="<?php echo esc_attr( $s['wan_voip_pri'] ); ?>">
                                                </td></tr>
                                        <tr><th>WAN مخصوص TR-069</th>
                                                <td>
                                                        <label><input type="checkbox" name="<?php echo esc_attr( Configrator_Settings::OPTION_KEY ); ?>[wan_tr069_enable]" value="1" <?php checked( $s['wan_tr069_enable'], 1 ); ?>> اعمال شود (در نبودِ آن ساخته می‌شود)</label><br>
                                                        VLAN <input type="text" class="small-text" name="<?php echo esc_attr( Configrator_Settings::OPTION_KEY ); ?>[wan_tr069_vlan]" value="<?php echo esc_attr( $s['wan_tr069_vlan'] ); ?>">
                                                        PRI <input type="text" class="small-text" name="<?php echo esc_attr( Configrator_Settings::OPTION_KEY ); ?>[wan_tr069_pri]" value="<?php echo esc_attr( $s['wan_tr069_pri'] ); ?>">
                                                </td></tr>
                                </table>

                                <h2 class="cfg-sec">وایفای پیش‌فرض (فقط مودم‌های WiFiدار)</h2>
                                <table class="form-table" role="presentation">
                                        <tr><th>اعمال وایفای رندوم</th>
                                                <td>
                                                        <label><input type="checkbox" name="<?php echo esc_attr( Configrator_Settings::OPTION_KEY ); ?>[wifi_apply]" value="1" <?php checked( $s['wifi_apply'], 1 ); ?>> در صورت وجود وایفای، SSID و رمز رندوم بسازد</label><br>
                                                        پیشوند SSID <input type="text" class="small-text" name="<?php echo esc_attr( Configrator_Settings::OPTION_KEY ); ?>[wifi_ssid_prefix]" value="<?php echo esc_attr( $s['wifi_ssid_prefix'] ); ?>">
                                                        طول رمز <input type="number" min="8" max="12" class="small-text" name="<?php echo esc_attr( Configrator_Settings::OPTION_KEY ); ?>[wifi_pass_len]" value="<?php echo esc_attr( $s['wifi_pass_len'] ); ?>">
                                                </td></tr>
                                </table>

                                <h2 class="cfg-sec">دسترسی</h2>
                                <table class="form-table" role="presentation">
                                        <tr><th>حداقل قابلیت کاربران برای صفحه ابزار</th>
                                                <td>
                                                        <select name="<?php echo esc_attr( Configrator_Settings::OPTION_KEY ); ?>[allow_tool_users]">
                                                                <option value="read" <?php selected( $s['allow_tool_users'], 'read' ); ?>>هر کاربر واردشده</option>
                                                                <option value="manage_options" <?php selected( $s['allow_tool_users'], 'manage_options' ); ?>>فقط مدیران</option>
                                                        </select>
                                                </td></tr>
                                </table>

                                <?php submit_button( 'ذخیره تنظیمات' ); ?>
                        </form>
                </div>
                <?php
        }
}
