<?php
/**
 * Plugin Name:       Configrator
 * Plugin URI:        https://example.com/configrator
 * Description:       پیکربندی خودکار مودم‌های فیبر نوری (هوآوی و سایر برندها) از طریق تلنت؛ شناسایی مدل، تنظیم TR-069 (یارا)، ساخت WAN و مدیریت وایفای.
 * Version:           0.22.0
 * Requires at least: 5.8
 * Requires PHP:      7.4
 * Author:            Configrator
 * Text Domain:       configrator
 * License:           GPL-2.0-or-later
 */

if ( ! defined( 'ABSPATH' ) ) {
        exit;
}

define( 'CONFIGRATOR_VERSION', '0.22.0' );
define( 'CONFIGRATOR_FILE', __FILE__ );
define( 'CONFIGRATOR_DIR', plugin_dir_path( __FILE__ ) );
define( 'CONFIGRATOR_URL', plugin_dir_url( __FILE__ ) );

require_once CONFIGRATOR_DIR . 'includes/class-cfg-settings.php';
require_once CONFIGRATOR_DIR . 'includes/class-cfg-i18n.php';
require_once CONFIGRATOR_DIR . 'includes/class-cfg-logger.php';
require_once CONFIGRATOR_DIR . 'includes/class-cfg-db.php';
require_once CONFIGRATOR_DIR . 'includes/class-cfg-backup.php';
require_once CONFIGRATOR_DIR . 'includes/class-cfg-books.php';
require_once CONFIGRATOR_DIR . 'includes/class-cfg-discovery.php';
require_once CONFIGRATOR_DIR . 'includes/class-cfg-telnet.php';
require_once CONFIGRATOR_DIR . 'includes/class-cfg-tftp.php';
require_once CONFIGRATOR_DIR . 'includes/class-cfg-xmlmod.php';
require_once CONFIGRATOR_DIR . 'includes/class-cfg-yara.php';
require_once CONFIGRATOR_DIR . 'includes/class-cfg-bundles.php';
require_once CONFIGRATOR_DIR . 'includes/class-cfg-driver.php';
require_once CONFIGRATOR_DIR . 'includes/class-cfg-driver-hg8120c.php';
require_once CONFIGRATOR_DIR . 'includes/class-cfg-driver-zg1200e1.php';
require_once CONFIGRATOR_DIR . 'includes/class-cfg-driver-nzt8120c.php';
require_once CONFIGRATOR_DIR . 'includes/class-cfg-driver-hg8585l.php';
require_once CONFIGRATOR_DIR . 'includes/class-cfg-driver-rmd11h.php';
require_once CONFIGRATOR_DIR . 'includes/class-cfg-driver-hg8245h.php';
require_once CONFIGRATOR_DIR . 'includes/class-cfg-api.php';
require_once CONFIGRATOR_DIR . 'includes/class-cfg-agent.php';
require_once CONFIGRATOR_DIR . 'includes/class-cfg-ajax.php';
require_once CONFIGRATOR_DIR . 'admin/class-cfg-admin.php';
require_once CONFIGRATOR_DIR . 'public/class-cfg-shortcode.php';

/**
 * راه‌اندازی اصلی پلاگین.
 */
final class Configrator_Plugin {

        /** @var Configrator_Plugin|null */
        private static $instance = null;

        public static function instance() {
                if ( null === self::$instance ) {
                        self::$instance = new self();
                }
                return self::$instance;
        }

        private function __construct() {
                add_action( 'init', array( $this, 'load_textdomain' ) );
                add_action( 'rest_api_init', array( 'Configrator_Ajax', 'register_routes' ) );
                add_action( 'rest_api_init', array( 'Configrator_Api', 'register_routes' ) );
                add_action( 'rest_api_init', array( 'Configrator_Agent', 'register_routes' ) );
                add_action( 'admin_init', array( $this, 'bootstrap_db' ) );
                add_action( 'init', array( $this, 'maybe_upgrade' ) );

                Configrator_Settings::init();
                Configrator_Ajax::init();
                Configrator_Admin::init();
                Configrator_Shortcode::init();

                register_activation_hook( CONFIGRATOR_FILE, array( 'Configrator_DB', 'install' ) );
        }

        /**
         * مهاجرت دیتابیس در ارتقای نسخه (بدون نیاز به غیرفعال/فعال کردن).
         */
        public function maybe_upgrade() {
                if ( get_option( 'configrator_db_version' ) !== CONFIGRATOR_VERSION ) {
                        Configrator_DB::install();
                        update_option( 'configrator_db_version', CONFIGRATOR_VERSION );
                }
        }

        /**
         * اطمینان از جداول و seed مدل‌های شناخته‌شده (یک بار در روز نگهداری لاگ‌ها).
         */
        public function bootstrap_db() {
                Configrator_DB::ensure();
                Configrator_Discovery::ensure_seed_current();
                Configrator_Backup::prune( (int) Configrator_Settings::get( 'backup_retention_hours' ) );
                if ( ! get_transient( 'configrator_prune_done' ) ) {
                        Configrator_Logger::prune( 30 );
                        Configrator_DB::purge_agent_jobs( 7 );
                        // پروفایل پیش‌فرض یارا را برای همه مدل‌ها می‌سازد/همگام می‌کند (اصل مقادیر یارا).
                        try {
                                Configrator_Yara::ensure_for_all_models();
                        } catch ( Exception $e ) {
                                Configrator_Plugin::log( 'yara default profile sync failed: ' . $e->getMessage() );
                        }
                        set_transient( 'configrator_prune_done', 1, DAY_IN_SECONDS );
                }
        }

        public function load_textdomain() {
                load_plugin_textdomain( 'configrator', false, dirname( plugin_basename( CONFIGRATOR_FILE ) ) . '/languages' );
        }

        /**
         * پوشه‌های پشتیبان/لاگ را می‌سازد و از دسترسی مستقیم وب محافظت می‌کند.
         */
        public static function ensure_storage_dirs() {
                $upload = wp_upload_dir();
                $base   = trailingslashit( $upload['basedir'] ) . 'configrator';
                $dirs   = array( $base, $base . '/backups', $base . '/logs', $base . '/tmp' );
                foreach ( $dirs as $dir ) {
                        if ( ! is_dir( $dir ) ) {
                                wp_mkdir_p( $dir );
                        }
                }
                $guard = $base . '/.htaccess';
                if ( ! file_exists( $guard ) ) {
                        @file_put_contents( $guard, "Deny from all\n" );
                }
                $index = $base . '/index.php';
                if ( ! file_exists( $index ) ) {
                        @file_put_contents( $index, "<?php // silence\n" );
                }
                return $base;
        }

        public static function storage_path( $sub ) {
                $upload = wp_upload_dir();
                return trailingslashit( $upload['basedir'] ) . 'configrator/' . ltrim( $sub, '/' );
        }

        /**
         * ثبت یک خط در لاگ عملیات.
         */
        public static function log( $message ) {
                self::ensure_storage_dirs();
                $file = self::storage_path( 'logs/configrator-' . gmdate( 'Y-m' ) . '.log' );
                $user = get_current_user_id();
                $line = sprintf( "[%s] [user:%d] %s\n", gmdate( 'Y-m-d H:i:s' ), $user, $message );
                @file_put_contents( $file, $line, FILE_APPEND | LOCK_EX );
        }
}

/**
 * دسترسی سریع به نمونه پلاگین.
 */
function configrator() {
        return Configrator_Plugin::instance();
}

configrator();
