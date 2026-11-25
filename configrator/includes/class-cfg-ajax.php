<?php
/**
 * مسیرهای REST پلاگین (صفحه ابزار + پنل مدیریت).
 *
 * احراز هویت: کوکی وردپرس + X-WP-Nonce.
 * صفحات ابزار: اجازه بر اساس تنظیم allow_tool_users؛ مسیرهای مدیریتی: manage_options.
 *
 * @package configrator
 */

if ( ! defined( 'ABSPATH' ) ) {
        exit;
}

class Configrator_Ajax {

        public static function init() {
                // روتی‌ها در rest_api_init (از configrator.php) ثبت می‌شوند.
        }

        public static function register_routes() {
                $common = array(
                        'permission_callback' => array( __CLASS__, 'can_use_tool' ),
                );
                $admin = array(
                        'permission_callback' => array( __CLASS__, 'is_admin_user' ),
                );
                $host_arg = array(
                        'host' => array( 'required' => true, 'sanitize_callback' => 'sanitize_text_field' ),
                );

                register_rest_route( 'configrator/v1', '/detect', array_merge( $common, array(
                        'methods'  => array( 'POST', 'GET' ),
                        'callback' => array( __CLASS__, 'route_detect' ),
                        'args'     => $host_arg,
                ) ) );
                register_rest_route( 'configrator/v1', '/ping', array_merge( $common, array(
                        'methods'  => array( 'POST', 'GET' ),
                        'callback' => array( __CLASS__, 'route_ping' ),
                        'args'     => $host_arg,
                ) ) );
                register_rest_route( 'configrator/v1', '/prepare', array_merge( $common, array(
                        'methods'  => 'POST',
                        'callback' => array( __CLASS__, 'route_prepare' ),
                        'args'     => array_merge( $host_arg, array(
                                'profile_id' => array( 'required' => false, 'sanitize_callback' => 'absint' ),
                        ) ),
                ) ) );
                register_rest_route( 'configrator/v1', '/flash', array_merge( $common, array(
                        'methods'  => 'POST',
                        'callback' => array( __CLASS__, 'route_flash' ),
                        'args'     => $host_arg,
                ) ) );
                register_rest_route( 'configrator/v1', '/verify', array_merge( $common, array(
                        'methods'  => 'POST',
                        'callback' => array( __CLASS__, 'route_verify' ),
                        'args'     => array_merge( $host_arg, array(
                                'profile_id' => array( 'required' => false, 'sanitize_callback' => 'absint' ),
                        ) ),
                ) ) );
                register_rest_route( 'configrator/v1', '/toolmeta', array_merge( $admin, array(
                        'methods'  => 'GET',
                        'callback' => array( __CLASS__, 'route_toolmeta' ),
                ) ) );

                // مسیرهای مدیریتی.
                register_rest_route( 'configrator/v1', '/discover', array_merge( $admin, array(
                        'methods'  => 'POST',
                        'callback' => array( __CLASS__, 'route_discover' ),
                        'args'     => $host_arg,
                ) ) );
                register_rest_route( 'configrator/v1', '/models', array_merge( $admin, array(
                        'methods'             => array( 'GET', 'POST' ),
                        'callback'            => array( __CLASS__, 'route_models' ),
                        'permission_callback' => array( __CLASS__, 'is_admin_user' ),
                ) ) );
                register_rest_route( 'configrator/v1', '/models/(?P<id>\d+)', array_merge( $admin, array(
                        'methods'  => array( 'GET', 'DELETE' ),
                        'callback' => array( __CLASS__, 'route_model_single' ),
                ) ) );
                // v0.21.0 — آپلود فایل کانفیگ → ساخت/به‌روزرسانی مدل آزمایشی.
                register_rest_route( 'configrator/v1', '/models/bundle', array_merge( $admin, array(
                        'methods'  => 'POST',
                        'callback' => array( __CLASS__, 'route_models_bundle' ),
                ) ) );
                register_rest_route( 'configrator/v1', '/profiles', array_merge( $admin, array(
                        'methods'  => array( 'GET', 'POST' ),
                        'callback' => array( __CLASS__, 'route_profiles' ),
                ) ) );
                register_rest_route( 'configrator/v1', '/profiles/(?P<id>\d+)', array_merge( $admin, array(
                        'methods'  => array( 'GET', 'DELETE' ),
                        'callback' => array( __CLASS__, 'route_profile_single' ),
                ) ) );
                // v0.12.0 — بازنشانی پروفایل پیش‌فرض یارا به مقادیر استاندارد یارا.
                register_rest_route( 'configrator/v1', '/profiles/reset-default', array_merge( $admin, array(
                        'methods'  => 'POST',
                        'callback' => array( __CLASS__, 'route_profile_reset_default' ),
                ) ) );
                register_rest_route( 'configrator/v1', '/logs', array_merge( $admin, array(
                        'methods'  => 'GET',
                        'callback' => array( __CLASS__, 'route_logs' ),
                ) ) );
                register_rest_route( 'configrator/v1', '/logs/delete', array_merge( $admin, array(
                        'methods'  => 'POST',
                        'callback' => array( __CLASS__, 'route_logs_delete' ),
                ) ) );
                register_rest_route( 'configrator/v1', '/backups', array_merge( $admin, array(
                        'methods'  => 'GET',
                        'callback' => array( __CLASS__, 'route_backups' ),
                ) ) );
                register_rest_route( 'configrator/v1', '/backups/delete', array_merge( $admin, array(
                        'methods'  => 'POST',
                        'callback' => array( __CLASS__, 'route_backup_delete' ),
                        'args'     => array( 'id' => array( 'required' => true, 'sanitize_callback' => 'sanitize_text_field' ) ),
                ) ) );
                register_rest_route( 'configrator/v1', '/backups/delete-batch', array_merge( $admin, array(
                        'methods'  => 'POST',
                        'callback' => array( __CLASS__, 'route_backup_delete_batch' ),
                ) ) );
                register_rest_route( 'configrator/v1', '/backups/remote-delete', array_merge( $admin, array(
                        'methods'  => 'POST',
                        'callback' => array( __CLASS__, 'route_backup_remote_delete' ),
                        'args'     => array( 'file' => array( 'required' => true, 'sanitize_callback' => 'sanitize_text_field' ) ),
                ) ) );
                register_rest_route( 'configrator/v1', '/backups/restore', array_merge( $admin, array(
                        'methods'  => 'POST',
                        'callback' => array( __CLASS__, 'route_backup_restore' ),
                        'args'     => array(
                                'id'   => array( 'required' => true, 'sanitize_callback' => 'sanitize_text_field' ),
                                'host' => array( 'required' => true, 'sanitize_callback' => 'sanitize_text_field' ),
                        ),
                ) ) );

                // کلیدهای API (مدیر).
                register_rest_route( 'configrator/v1', '/api-keys', array_merge( $admin, array(
                        'methods'  => array( 'GET', 'POST' ),
                        'callback' => array( __CLASS__, 'route_api_keys' ),
                ) ) );
                register_rest_route( 'configrator/v1', '/api-keys/(?P<id>\d+)', array_merge( $admin, array(
                        'methods'  => 'DELETE',
                        'callback' => array( __CLASS__, 'route_api_key_delete' ),
                ) ) );

                // پروفایل‌های اختصاصی کاربر (مدیر).
                register_rest_route( 'configrator/v1', '/user-profiles', array_merge( $admin, array(
                        'methods'  => array( 'GET', 'POST' ),
                        'callback' => array( __CLASS__, 'route_user_profiles' ),
                ) ) );
                register_rest_route( 'configrator/v1', '/user-profiles/(?P<id>\d+)', array_merge( $admin, array(
                        'methods'  => array( 'GET', 'DELETE' ),
                        'callback' => array( __CLASS__, 'route_user_profile_single' ),
                ) ) );
        }

        /* ---------------- مجوزها ---------------- */

        public static function can_use_tool() {
                if ( ! is_user_logged_in() ) {
                        return false;
                }
                $cap = Configrator_Settings::get( 'allow_tool_users' );
                $cap = $cap ? $cap : 'read';
                return current_user_can( $cap ) || current_user_can( 'manage_options' );
        }

        public static function is_admin_user() {
                return is_user_logged_in() && current_user_can( 'manage_options' );
        }

        /* ---------------- ابزارهای مشترک ---------------- */

        private static function normalize_host( $host ) {
                $host = trim( (string) $host );
                if ( '' === $host ) {
                        $host = Configrator_Settings::get( 'default_modem_ip' );
                }
                if ( ! filter_var( $host, FILTER_VALIDATE_IP ) && ! preg_match( '/^[a-z0-9\.\-]+$/i', $host ) ) {
                        throw new RuntimeException( 'آدرس مودم نامعتبر است' );
                }
                return $host;
        }

        private static function make_driver( $host, $log_id = '' ) {
                $host = self::normalize_host( $host );
                $ctx  = array( 'log_id' => $log_id );
                return Configrator_Driver_HG8120C::from_settings( $host, $ctx );
        }

        private static function build_recipe( $profile_id = 0 ) {
                if ( $profile_id > 0 ) {
                        $profile = Configrator_DB::get_profile( $profile_id );
                        $model   = $profile ? Configrator_DB::get_model( $profile['model_id'] ) : null;
                        $name    = $profile ? $profile['name'] : '';
                        if ( ! $profile ) {
                                // ممکن است پروفایل اختصاصی کاربر باشد.
                                $up = Configrator_DB::get_user_profile( $profile_id );
                                if ( $up ) {
                                        $profile = array( 'model_id' => $up['model_id'], 'data_json' => $up['data_json'] );
                                        $model   = Configrator_DB::get_model( (int) $up['model_id'] );
                                        $name    = $up['name'];
                                }
                        }
                        if ( $profile && $model ) {
                                $recipe = Configrator_DB::recipe_from_profile( $model, array( 'data_json' => $profile['data_json'] ) );
                                if ( ! empty( $recipe ) ) {
                                        $recipe['profile_id']   = (int) $profile_id;
                                        $recipe['profile_name'] = $name;
                                        return $recipe;
                                }
                        }
                }
                // مسیر قبلی: رِسیپی از تنظیمات سراسری.
                $s = Configrator_Settings::all();
                return array(
                        'acs_enable'    => (bool) $s['acs_enable'],
                        'acs_url'       => $s['acs_url'],
                        'acs_user'      => $s['acs_user'],
                        'acs_pass'      => $s['acs_pass'],
                        'cr_user'       => $s['cr_user'],
                        'cr_pass'       => $s['cr_pass'],
                        'inform_interval' => (int) $s['inform_interval'],
                        'wan_internet_enable' => (bool) $s['wan_internet_enable'],
                        'wan_internet_vlan'   => $s['wan_internet_vlan'],
                        'wan_internet_pri'    => $s['wan_internet_pri'],
                        'wan_internet_bind'   => $s['wan_internet_bind'],
                        'wan_internet_ppp_user' => $s['wan_internet_ppp_user'],
                        'wan_internet_ppp_pass' => $s['wan_internet_ppp_pass'],
                        'wan_voip_enable' => (bool) $s['wan_voip_enable'],
                        'wan_voip_vlan'   => $s['wan_voip_vlan'],
                        'wan_voip_pri'    => $s['wan_voip_pri'],
                        'wan_tr069_enable' => (bool) $s['wan_tr069_enable'],
                        'wan_tr069_vlan'   => $s['wan_tr069_vlan'],
                        'wan_tr069_pri'    => $s['wan_tr069_pri'],
                        'wifi_apply'   => (bool) $s['wifi_apply'],
                        'wifi_ssid_prefix' => $s['wifi_ssid_prefix'],
                        'wifi_pass_len'    => (int) $s['wifi_pass_len'],
                );
        }

        private static function err( $code, RuntimeException $e, $log_id = '' ) {
                if ( $log_id ) {
                        Configrator_Logger::error( $log_id, $e->getMessage() );
                        Configrator_Logger::finish( $log_id, 'FAIL', $e->getMessage() );
                }
                Configrator_Plugin::log( $code . ' error: ' . $e->getMessage() );
                return new WP_Error( 'configrator_' . $code, $e->getMessage(), array( 'status' => 200 ) );
        }

        /* ---------------- مسیرهای ابزار ---------------- */

        public static function route_detect( WP_REST_Request $req ) {
                $log_id = Configrator_Logger::start( 'detect', array( 'host' => $req->get_param( 'host' ) ) );
                try {
                        $host = self::normalize_host( $req->get_param( 'host' ) );
                        $pair = Configrator_Driver_Factory::connect_and_detect(
                                $host,
                                Configrator_Settings::get( 'telnet_user' ),
                                Configrator_Settings::get( 'telnet_pass' ),
                                Configrator_Settings::get( 'su_pass' )
                        );
                        $info = $pair['info'];
                        Configrator_Logger::add( $log_id, 'detected: ' . $info['model'] . ' sw=' . $info['sw'] );
                        Configrator_Logger::finish( $log_id, 'OK' );
                        Configrator_Plugin::log( "detect {$host}: model={$info['model']} sw={$info['sw']}" );

                        // تطبیق با مدل‌های ثبت‌شده + پروفایل‌های موجود (عمومی + اختصاصی همین کاربر).
                        $model    = Configrator_DB::get_model_by_base( $info['model'] );
                        $profiles = array();
                        $user_profiles = array();
                        $model_id = 0;
                        if ( $model ) {
                                $model_id = (int) $model['id'];
                                foreach ( Configrator_DB::get_profiles( $model_id ) as $p ) {
                                        $profiles[] = array( 'id' => (int) $p['id'], 'name' => $p['name'], 'is_default' => (int) $p['is_default'], 'scope' => 'global' );
                                }
                                foreach ( Configrator_DB::get_user_profiles( get_current_user_id(), $model_id ) as $p ) {
                                        $user_profiles[] = array( 'id' => (int) $p['id'], 'name' => $p['name'], 'is_default' => (int) $p['is_default'], 'scope' => 'user' );
                                }
                        }
                        return rest_ensure_response( array(
                                'ok'        => true,
                                'host'      => $host,
                                'info'      => $info,
                                'model_id'  => $model_id,
                                'profiles'  => $profiles,
                                'user_profiles' => $user_profiles,
                                'log_id'    => $log_id,
                        ) );
                } catch ( RuntimeException $e ) {
                        return self::err( 'detect', $e, $log_id );
                }
        }

        /**
         * تست دسترسی به مودم: بررسی پورت تلنت و وب (جایگزین امن ping بدون exec).
         */
        public static function route_ping( WP_REST_Request $req ) {
                $log_id = Configrator_Logger::start( 'ping', array( 'host' => $req->get_param( 'host' ) ) );
                try {
                        $host = self::normalize_host( $req->get_param( 'host' ) );
                        $telnet_ok = false;
                        $http_ok   = false;
                        $t = @fsockopen( $host, 23, $en, $es, 2.0 );
                        if ( $t ) { $telnet_ok = true; fclose( $t ); }
                        $h = @fsockopen( $host, 80, $en, $es, 2.0 );
                        if ( $h ) { $http_ok = true; fclose( $h ); }
                        $reachable = $telnet_ok || $http_ok;

                        if ( $reachable ) {
                                $msg = 'مودم در دسترس است (' . ( $telnet_ok ? 'تلنت' : '' ) . ( $telnet_ok && $http_ok ? ' + ' : '' ) . ( $http_ok ? 'وب' : '' ) . '). برای انجام تنظیمات نیازی به قطع اتصال اینترنت نیست.';
                        } else {
                                $msg = 'اتصال به مودم برقرار نشد. اگر آدرس مودم با پیش‌فرض (192.168.100.1) فرق دارد آن را اصلاح کنید؛ در غیر این صورت اتصال اینترنت را قطع کنید و فقط به مودم متصل شوید (کابل LAN یا وایفای مودم) و دوباره تست بگیرید.';
                        }
                        Configrator_Logger::add( $log_id, "telnet=" . var_export( $telnet_ok, true ) . " http=" . var_export( $http_ok, true ) );
                        Configrator_Logger::finish( $log_id, $reachable ? 'OK' : 'FAIL' );
                        return rest_ensure_response( array(
                                'ok'        => true,
                                'reachable' => $reachable,
                                'telnet'    => $telnet_ok,
                                'http'      => $http_ok,
                                'message'   => $msg,
                                'log_id'    => $log_id,
                        ) );
                } catch ( RuntimeException $e ) {
                        return self::err( 'ping', $e, $log_id );
                }
        }

        public static function route_prepare( WP_REST_Request $req ) {
                $log_id = Configrator_Logger::start( 'prepare', array(
                        'host'       => $req->get_param( 'host' ),
                        'profile_id' => (int) $req->get_param( 'profile_id' ),
                ) );
                try {
                        $host = self::normalize_host( $req->get_param( 'host' ) );
                        // شناسایی خودکار مدل قبل از هر تغییری (مدل همیشه از خود مودم خوانده می‌شود).
                        $pair = Configrator_Driver_Factory::connect_and_detect(
                                $host,
                                Configrator_Settings::get( 'telnet_user' ),
                                Configrator_Settings::get( 'telnet_pass' ),
                                Configrator_Settings::get( 'su_pass' ),
                                $log_id
                        );
                        Configrator_Logger::add( $log_id, 'model: ' . $pair['info']['model'] );

                        $recipe           = self::build_recipe( (int) $req->get_param( 'profile_id' ) );
                        $recipe['fw_backup_enable'] = (bool) Configrator_Settings::get( 'fw_backup_enable' );
                        $driver           = $pair['driver'];
                        $result           = $driver->provision_prepare( $recipe );

                        // ساخت باندل بکاپ (zip) با کل محتوای ایمنی.
                        $bundle = null;
                        try {
                                $bundle = Configrator_Backup::create_bundle( array(
                                        'host'          => $host,
                                        'model'         => $pair['info']['model'],
                                        'sw'            => $pair['info']['sw'],
                                        'op'            => 'prepare',
                                        'profile'       => $recipe['profile_name'] ?? 'settings',
                                        'config_xml'    => $result['config_xml'] ?? '',
                                        'config_gz_path'=> $result['config_gz'] ?? '',
                                        'boardinfo_path'=> $result['boardinfo'] ?? '',
                                        'deviceinfo_txt'=> $result['deviceinfo'] ?? '',
                                ) );
                                $result['bundle_id'] = $bundle['id'];
                        } catch ( RuntimeException $e ) {
                                $result['steps'][] = 'ساخت باندل zip ناموفق بود: ' . $e->getMessage();
                        }

                        Configrator_Logger::finish( $log_id, 'OK', 'profile=' . ( $recipe['profile_name'] ?? 'settings' ) . ' bundle=' . ( $bundle['id'] ?? '-' ) );
                        Configrator_Plugin::log( "prepare {$host}: profile=" . ( $recipe['profile_name'] ?? 'settings' ) . ' bundle=' . ( $bundle['id'] ?? '-' ) );
                        return rest_ensure_response( array( 'ok' => true, 'host' => $host, 'result' => $result, 'log_id' => $log_id ) );
                } catch ( RuntimeException $e ) {
                        return self::err( 'prepare', $e, $log_id );
                }
        }

        public static function route_flash( WP_REST_Request $req ) {
                $log_id = Configrator_Logger::start( 'flash', array( 'host' => $req->get_param( 'host' ) ) );
                try {
                        $host   = self::normalize_host( $req->get_param( 'host' ) );
                        $driver = self::make_driver( $host, $log_id );
                        $result = $driver->provision_flash();
                        Configrator_Logger::finish( $log_id, $result['ok'] ? 'OK' : 'FAIL', (string) $result['message'] );
                        Configrator_Plugin::log( "flash {$host}: " . ( $result['ok'] ? 'reboot sent' : $result['message'] ) );
                        return rest_ensure_response( array( 'ok' => true, 'host' => $host, 'result' => $result, 'log_id' => $log_id ) );
                } catch ( RuntimeException $e ) {
                        return self::err( 'flash', $e, $log_id );
                }
        }

        public static function route_verify( WP_REST_Request $req ) {
                $log_id = Configrator_Logger::start( 'verify', array( 'host' => $req->get_param( 'host' ) ) );
                try {
                        $host   = self::normalize_host( $req->get_param( 'host' ) );
                        $recipe = self::build_recipe( (int) $req->get_param( 'profile_id' ) );
                        $driver = self::make_driver( $host, $log_id );
                        $result = $driver->provision_verify( $recipe );
                        Configrator_Logger::finish( $log_id, ! empty( $result['ok'] ) ? 'OK' : 'FAIL' );
                        Configrator_Plugin::log( "verify {$host}: ok=" . ( ! empty( $result['ok'] ) ? '1' : '0' ) );
                        return rest_ensure_response( array( 'ok' => true, 'host' => $host, 'result' => $result, 'log_id' => $log_id ) );
                } catch ( RuntimeException $e ) {
                        return self::err( 'verify', $e, $log_id );
                }
        }

        /**
         * متادیتای مدل‌ها/پروفایل‌ها — فقط مدیرکل (قفل شناسایی خودکار مدل برای کاربران عادی).
         */
        public static function route_toolmeta() {
                $models = Configrator_DB::get_models();
                $out    = array();
                foreach ( (array) $models as $m ) {
                        $profiles = array();
                        foreach ( Configrator_DB::get_profiles( (int) $m['id'] ) as $p ) {
                                $profiles[] = array( 'id' => (int) $p['id'], 'name' => $p['name'], 'is_default' => (int) $p['is_default'] );
                        }
                        $out[] = array(
                                'id'           => (int) $m['id'],
                                'display_name' => $m['display_name'],
                                'base_model'   => $m['base_model'],
                                'profiles'     => $profiles,
                        );
                }
                return rest_ensure_response( array(
                        'ok'          => true,
                        'default_ip'  => Configrator_Settings::get( 'default_modem_ip' ),
                        'reboot_timeout' => (int) Configrator_Settings::get( 'reboot_timeout' ),
                        'models'      => $out,
                ) );
        }

        /* ---------------- مسیرهای مدیریتی ---------------- */

        public static function route_discover( WP_REST_Request $req ) {
                try {
                        $host = self::normalize_host( $req->get_param( 'host' ) );
                        $res  = Configrator_Discovery::discover( $host );
                        return rest_ensure_response( array( 'ok' => true, 'discovery' => $res ) );
                } catch ( RuntimeException $e ) {
                        return self::err( 'discover', $e );
                }
        }

        public static function route_models( WP_REST_Request $req ) {
                if ( 'POST' === $req->get_method() ) {
                        $data = $req->get_json_params();
                        if ( ! is_array( $data ) || empty( $data['base_model'] ) ) {
                                return new WP_Error( 'configrator_models', 'داده مدل ناقص است', array( 'status' => 200 ) );
                        }
                        $id = Configrator_DB::save_model( array(
                                'id'            => $data['id'] ?? 0,
                                'slug'          => $data['slug'] ?? '',
                                'brand'         => $data['brand'] ?? '',
                                'base_model'    => $data['base_model'],
                                'display_name'  => $data['display_name'] ?? ( ( $data['brand'] ?? '' ) . ' ' . $data['base_model'] ),
                                'wifi'          => $data['wifi'] ?? null,
                                'engine'        => $data['engine'] ?? 'huawei_igd_xml',
                                'config_main'   => $data['config_main'] ?? '',
                                'config_backup' => $data['config_backup'] ?? '',
                                'sw_hint'       => $data['sw_hint'] ?? '',
                                'schema_json'   => $data['schema'] ?? array(),
                                'docs'          => $data['docs'] ?? '',
                        ) );
                        Configrator_Plugin::log( "model saved: id={$id} base={$data['base_model']}" );
                        // پروفایل پیش‌فرض یارا برای مدل تازه (اصل مقادیر یارا برای همه مدل‌ها).
                        try {
                                Configrator_Yara::ensure_default_profile( $id );
                        } catch ( Exception $e ) {
                                Configrator_Plugin::log( 'yara default profile failed: ' . $e->getMessage() );
                        }
                        return rest_ensure_response( array( 'ok' => true, 'id' => $id ) );
                }
                // v0.10.0 — شناسه‌ها به‌صورت عددی برگردند (SQLite/PDO رشته برمی‌گرداند
                // و مقایسهٔ سخت‌گیرانهٔ JS روی پروفایل‌ها را می‌شکست — باگ «خطای انتخاب مدل»). 
                $models = array();
                foreach ( (array) Configrator_DB::get_models() as $m ) {
                        $models[] = self::normalize_model_row( $m );
                }
                return rest_ensure_response( array( 'ok' => true, 'models' => $models ) );
        }

        /**
         * ردیف مدل با تایپ‌های درست (id/wifi عددی، schema آرایه) — v0.10.0.
         */
        public static function normalize_model_row( $m ) {
                return array(
                        'id'           => (int) $m['id'],
                        'slug'         => $m['slug'],
                        'brand'        => $m['brand'],
                        'base_model'   => $m['base_model'],
                        'display_name' => $m['display_name'],
                        'wifi'         => ( $m['wifi'] === null ? null : (int) $m['wifi'] ),
                        'engine'       => $m['engine'],
                        'config_main'  => $m['config_main'],
                        'config_backup' => $m['config_backup'],
                        'sw_hint'      => $m['sw_hint'],
                        'schema_json'  => $m['schema_json'],
                        'docs'         => $m['docs'],
                        'created_at'   => $m['created_at'] ?? '',
                        'updated_at'   => $m['updated_at'] ?? '',
                );
        }

        public static function route_model_single( WP_REST_Request $req ) {
                $id = (int) $req->get_param( 'id' );
                if ( 'DELETE' === $req->get_method() ) {
                        Configrator_DB::delete_model( $id );
                        Configrator_Plugin::log( "model deleted: id={$id}" );
                        return rest_ensure_response( array( 'ok' => true ) );
                }
                $model = Configrator_DB::get_model( $id );
                if ( ! $model ) {
                        return new WP_Error( 'configrator_models', 'مدل یافت نشد', array( 'status' => 200 ) );
                }
                return rest_ensure_response( array( 'ok' => true, 'model' => $model ) );
        }

        /**
         * v0.21.0 — آپلود فایل کانفیگ (multipart) و ساخت/به‌روزرسانی مدل
         * آزمایشی #آزمایشی. فایل XML از $_FILES['bundle'] یا متن خام
         * پارامتر xml خوانده می‌شود.
         */
        public static function route_models_bundle( WP_REST_Request $req ) {
                $log_id = Configrator_Logger::start( 'bundle-upload', array() );
                try {
                        $xml = '';
                        if ( ! empty( $_FILES['bundle']['tmp_name'] ) && is_uploaded_file( $_FILES['bundle']['tmp_name'] ) ) { // phpcs:ignore WordPress.Security.NonceVerification.Missing
                                if ( (int) $_FILES['bundle']['error'] !== UPLOAD_ERR_OK ) { // phpcs:ignore WordPress.Security.NonceVerification.Missing
                                        throw new RuntimeException( 'آپلود فایل ناموفق بود (کد ' . (int) $_FILES['bundle']['error'] . ')' ); // phpcs:ignore WordPress.Security.NonceVerification.Missing
                                }
                                $size = (int) $_FILES['bundle']['size']; // phpcs:ignore WordPress.Security.NonceVerification.Missing
                                if ( $size < 1 || $size > Configrator_Bundles::MAX_BYTES ) {
                                        throw new RuntimeException( 'حجم فایل باید بین ۱ بایت تا ۲ مگابایت باشد' );
                                }
                                $xml = (string) file_get_contents( $_FILES['bundle']['tmp_name'] ); // phpcs:ignore WordPress.Security.NonceVerification.Missing
                        } else {
                                $xml = (string) ( $req->get_param( 'xml' ) ?? '' );
                        }
                        if ( '' === trim( $xml ) ) {
                                throw new RuntimeException( 'فایل کانفیگ ارسال نشد — فایل XML را انتخاب کنید یا محتوای آن را در پارامتر xml بفرستید' );
                        }
                        $f = array(
                                'base_model'   => (string) ( $req->get_param( 'base_model' ) ?? '' ),
                                'display_name' => (string) ( $req->get_param( 'display_name' ) ?? '' ),
                                'brand'        => (string) ( $req->get_param( 'brand' ) ?? '' ),
                                'sw_hint'      => (string) ( $req->get_param( 'sw_hint' ) ?? '' ),
                                'xml'          => $xml,
                        );
                        $r = Configrator_Bundles::create_or_update_model( $f );
                        if ( empty( $r['ok'] ) ) {
                                throw new RuntimeException( (string) $r['err'] );
                        }
                        Configrator_Logger::add( $log_id, 'bundle model saved: ' . $f['base_model'] . ' (id=' . $r['id'] . ')' );
                        Configrator_Logger::finish( $log_id, 'OK' );
                        Configrator_Plugin::log( 'bundle model saved: ' . $f['base_model'] . ' (id=' . $r['id'] . ')' );
                        return rest_ensure_response( array( 'ok' => true, 'id' => (int) $r['id'] ) );
                } catch ( RuntimeException $e ) {
                        return self::err( 'bundle', $e, $log_id );
                }
        }

        public static function route_profiles( WP_REST_Request $req ) {
                if ( 'POST' === $req->get_method() ) {
                        $data = $req->get_json_params();
                        if ( ! is_array( $data ) || empty( $data['model_id'] ) || empty( $data['name'] ) ) {
                                return new WP_Error( 'configrator_profiles', 'نام پروفایل و مدل الزامی است', array( 'status' => 200 ) );
                        }
                        $id = Configrator_DB::save_profile( array(
                                'id'         => $data['id'] ?? 0,
                                'model_id'   => $data['model_id'],
                                'name'       => $data['name'],
                                'is_default' => $data['is_default'] ?? 0,
                                'data'       => $data['data'] ?? array(),
                        ) );
                        Configrator_Plugin::log( "profile saved: id={$id} model={$data['model_id']} name={$data['name']}" );
                        return rest_ensure_response( array( 'ok' => true, 'id' => $id ) );
                }
                $model_id = (int) $req->get_param( 'model_id' );
                if ( $model_id > 0 ) {
                        // v0.10.0 — id/model_id عددی باشند (سازگاری SQLite/PDO با JS).
                        $profiles = array();
                        foreach ( (array) Configrator_DB::get_profiles( $model_id ) as $p ) {
                                $profiles[] = self::normalize_profile_row( $p );
                        }
                        return rest_ensure_response( array( 'ok' => true, 'profiles' => $profiles ) );
                }
                return new WP_Error( 'configrator_profiles', 'model_id الزامی است', array( 'status' => 200 ) );
        }

        /**
         * ردیف پروفایل با تایپ‌های درست — v0.10.0.
         */
        public static function normalize_profile_row( $p ) {
                return array(
                        'id'         => (int) $p['id'],
                        'model_id'   => (int) $p['model_id'],
                        'name'       => $p['name'],
                        'is_default' => (int) $p['is_default'],
                        'data_json'  => $p['data_json'],
                        'created_at' => $p['created_at'] ?? '',
                        'updated_at' => $p['updated_at'] ?? '',
                );
        }

        public static function route_profile_single( WP_REST_Request $req ) {
                $id = (int) $req->get_param( 'id' );
                if ( 'DELETE' === $req->get_method() ) {
                        Configrator_DB::delete_profile( $id );
                        Configrator_Plugin::log( "profile deleted: id={$id}" );
                        return rest_ensure_response( array( 'ok' => true ) );
                }
                $profile = Configrator_DB::get_profile( $id );
                if ( ! $profile ) {
                        return new WP_Error( 'configrator_profiles', 'پروفایل یافت نشد', array( 'status' => 200 ) );
                }
                return rest_ensure_response( array( 'ok' => true, 'profile' => $profile ) );
        }

        /**
         * v0.12.0 — بازنشانی پروفایل پیش‌فرض یارا به مقادیر استاندارد یارا.
         * بدنه: {model_id}. پروفایل «یارا (پیش‌فرض)» همان مدل با دادهٔ کامل یارا
         * (از اسکیمای فعلی مدل) بازنویسی می‌شود — برای زمانی که ویرایش مدیر
         * پروفایل را به‌هم ریخته است. اگر پروفایلی نباشد ساخته می‌شود.
         */
        public static function route_profile_reset_default( WP_REST_Request $req ) {
                $model_id = (int) $req->get_param( 'model_id' );
                $model    = Configrator_DB::get_model( $model_id );
                if ( ! $model ) {
                        return new WP_Error( 'configrator_profiles', 'مدل یافت نشد', array( 'status' => 200 ) );
                }
                $schema = json_decode( (string) ( $model['schema_json'] ?? '' ), true );
                if ( ! is_array( $schema ) ) {
                        return new WP_Error( 'configrator_profiles', 'این مدل اسکیمای تنظیمات ندارد', array( 'status' => 200 ) );
                }
                $data = Configrator_Yara::profile_data_for_schema( $schema );
                if ( empty( $data ) ) {
                        return new WP_Error( 'configrator_profiles', 'مقادیر یارا برای این اسکیما تولید نشد', array( 'status' => 200 ) );
                }
                // v0.15.0/v0.16.1 — مدل‌های WiFiدار: «بازنشانی به یارا» هم wifi.apply را
                // دارد؛ و داده همیشه پالایش می‌شود (voice/lan/time/system جزو یارا نیستند).
                if ( (int) ( $model['wifi'] ?? 0 ) === 1 ) {
                        $data += array(
                                'wifi.apply'       => '1',
                                'wifi.ssid_prefix' => 'WiFi',
                                'wifi.pass_len'    => '8',
                        );
                }
                $data = Configrator_Yara::purge_non_core_groups( $data );
                $name     = 'یارا (پیش‌فرض)';
                $existing = null;
                foreach ( (array) Configrator_DB::get_profiles( $model_id ) as $p ) {
                        if ( trim( (string) $p['name'] ) === $name ) {
                                $existing = $p;
                                break;
                        }
                }
                $payload = array(
                        'model_id'   => $model_id,
                        'name'       => $name,
                        'is_default' => 1,
                        'data'       => $data,
                );
                if ( $existing ) {
                        $payload['id'] = (int) $existing['id'];
                }
                $id = Configrator_DB::save_profile( $payload );
                Configrator_Plugin::log( "profile reset to Yara defaults: id={$id} model={$model_id}" );
                return rest_ensure_response( array( 'ok' => true, 'id' => $id ) );
        }

        public static function route_logs( WP_REST_Request $req ) {
                $id      = preg_replace( '/[^a-z0-9\-]/i', '', (string) $req->get_param( 'id' ) );
                $logs    = Configrator_Logger::list_logs();
                $content = '' !== $id ? Configrator_Logger::read( $id ) : null;
                return rest_ensure_response( array( 'ok' => true, 'logs' => $logs, 'content' => $content, 'selected' => $id ) );
        }

        /**
         * حذف لاگ‌ها (v0.16.4 — درخواست مالک). با id = حذف همان لاگ، بدون id = حذف همه.
         */
        public static function route_logs_delete( WP_REST_Request $req ) {
                $id = preg_replace( '/[^a-z0-9\-]/i', '', (string) $req->get_param( 'id' ) );
                if ( '' !== $id ) {
                        $ok = Configrator_Logger::delete( $id );
                        Configrator_Plugin::log( "log deleted: {$id}" );
                        return rest_ensure_response( array( 'ok' => true, 'deleted' => $ok ? 1 : 0 ) );
                }
                $n = Configrator_Logger::delete_all();
                Configrator_Plugin::log( "all logs deleted: {$n} file(s)" );
                return rest_ensure_response( array( 'ok' => true, 'deleted' => $n ) );
        }

        /* ---------------- کلیدهای API و پروفایل کاربران ---------------- */

        public static function route_api_keys( WP_REST_Request $req ) {
                if ( 'POST' === $req->get_method() ) {
                        $data = $req->get_json_params();
                        if ( ! is_array( $data ) || empty( $data['user_id'] ) ) {
                                return new WP_Error( 'configrator_keys', 'user_id الزامی است', array( 'status' => 200 ) );
                        }
                        $created = Configrator_DB::create_api_key( (int) $data['user_id'], (string) ( $data['note'] ?? '' ) );
                        $created['connection_code'] = Configrator_Api::connection_code( $created['key'] );
                        Configrator_Plugin::log( "api key created: id={$created['id']} user={$data['user_id']}" );
                        return rest_ensure_response( array( 'ok' => true, 'created' => $created ) );
                }
                return rest_ensure_response( array( 'ok' => true, 'keys' => Configrator_DB::list_api_keys() ) );
        }

        public static function route_api_key_delete( WP_REST_Request $req ) {
                $id = (int) $req->get_param( 'id' );
                if ( $req->get_param( 'revoke' ) ) {
                        Configrator_DB::revoke_api_key( $id );
                        Configrator_Plugin::log( "api key revoked: id={$id}" );
                } else {
                        Configrator_DB::delete_api_key( $id );
                        Configrator_Plugin::log( "api key deleted: id={$id}" );
                }
                return rest_ensure_response( array( 'ok' => true ) );
        }

        public static function route_user_profiles( WP_REST_Request $req ) {
                if ( 'POST' === $req->get_method() ) {
                        $data = $req->get_json_params();
                        if ( ! is_array( $data ) || empty( $data['user_id'] ) || empty( $data['model_id'] ) || empty( $data['name'] ) ) {
                                return new WP_Error( 'configrator_uprof', 'user_id، model_id و نام الزامی است', array( 'status' => 200 ) );
                        }
                        $id = Configrator_DB::save_user_profile( $data );
                        Configrator_Plugin::log( "user profile saved: id={$id} user={$data['user_id']} model={$data['model_id']}" );
                        return rest_ensure_response( array( 'ok' => true, 'id' => $id ) );
                }
                $user_id = (int) $req->get_param( 'user_id' );
                if ( $user_id <= 0 ) {
                        return new WP_Error( 'configrator_uprof', 'user_id الزامی است', array( 'status' => 200 ) );
                }
                $profiles = array();
                foreach ( (array) Configrator_DB::get_user_profiles( $user_id ) as $p ) {
                        $profiles[] = self::normalize_profile_row( $p );
                }
                return rest_ensure_response( array( 'ok' => true, 'profiles' => $profiles ) );
        }

        public static function route_user_profile_single( WP_REST_Request $req ) {
                $id = (int) $req->get_param( 'id' );
                if ( 'DELETE' === $req->get_method() ) {
                        Configrator_DB::delete_user_profile( $id );
                        Configrator_Plugin::log( "user profile deleted: id={$id}" );
                        return rest_ensure_response( array( 'ok' => true ) );
                }
                $p = Configrator_DB::get_user_profile( $id );
                return $p ? rest_ensure_response( array( 'ok' => true, 'profile' => $p ) )
                        : new WP_Error( 'configrator_uprof', 'یافت نشد', array( 'status' => 200 ) );
        }

        /* ---------------- بکاپ‌ها و بازیابی ---------------- */

        public static function route_backups() {
                // v0.10.0 — بکاپ‌های آپلودی برنامهٔ دسکتاپ (remote-backups هر کاربر)
                // هم در همین صفحه فهرست و قابل مدیریت می‌شوند.
                $remote = array();
                $base = Configrator_Plugin::storage_path( 'remote-backups' );
                foreach ( (array) glob( $base . '/user-*/remote-*.zip' ) as $f ) {
                        $meta = array();
                        $meta_file = $f . '.json';
                        if ( is_file( $meta_file ) ) {
                                $meta = json_decode( (string) file_get_contents( $meta_file ), true ) ?: array();
                        }
                        $rel = substr( $f, strlen( $base ) + 1 ); // user-N/remote-…zip
                        $user = '';
                        if ( preg_match( '/user-(\d+)/', $rel, $mm ) ) {
                                $u = get_userdata( (int) $mm[1] );
                                $user = $u ? $u->user_login : ( 'user-' . $mm[1] );
                        }
                        $remote[] = array(
                                'file'   => $rel,
                                'serial' => (string) ( $meta['serial'] ?? '' ),
                                'model'  => (string) ( $meta['model'] ?? '' ),
                                'host'   => (string) ( $meta['host'] ?? '' ),
                                'created' => (string) ( $meta['created'] ?? gmdate( 'Y-m-d H:i:s', (int) filemtime( $f ) ) ),
                                'user'   => $user,
                                'size'   => (int) filesize( $f ),
                        );
                }
                usort( $remote, function ( $a, $b ) { return strcmp( $b['created'], $a['created'] ); } );
                return rest_ensure_response( array(
                        'ok'       => true,
                        'bundles'  => Configrator_Backup::list_bundles(),
                        'firmware' => Configrator_Backup::fw_list(),
                        'remote'   => $remote,
                        'retention' => (int) Configrator_Settings::get( 'backup_retention_hours' ),
                ) );
        }

        /**
         * حذف بکاپ آپلودی برنامهٔ دسکتاپ (admin) — v0.10.0.
         */
        public static function route_backup_remote_delete( WP_REST_Request $req ) {
                $file = (string) $req->get_param( 'file' );
                // فقط user-N/remote-…zip مجاز است (ضد path traversal).
                if ( ! preg_match( '/^user-\d+\/remote-[A-Za-z0-9\-\.]+\.zip$/', $file ) ) {
                        return new WP_Error( 'configrator_backups', 'file نامعتبر است', array( 'status' => 200 ) );
                }
                $path = Configrator_Plugin::storage_path( 'remote-backups/' . $file );
                $deleted = is_file( $path ) ? @unlink( $path ) : false;
                if ( $deleted && is_file( $path . '.json' ) ) {
                        @unlink( $path . '.json' );
                }
                return rest_ensure_response( array( 'ok' => $deleted ) );
        }

        public static function route_backup_delete( WP_REST_Request $req ) {
                $id = sanitize_text_field( $req->get_param( 'id' ) );
                Configrator_Backup::delete( $id );
                Configrator_Plugin::log( "backup deleted: {$id}" );
                return rest_ensure_response( array( 'ok' => true ) );
        }

        /**
         * حذف گروهی بکاپ‌ها (v0.16.4 — درخواست مالک).
         * بدنه: { ids: [..], remote_files: [..] } — هر کدام اختیاری.
         */
        public static function route_backup_delete_batch( WP_REST_Request $req ) {
                $data  = $req->get_json_params();
                $data  = is_array( $data ) ? $data : array();
                $ids   = isset( $data['ids'] ) && is_array( $data['ids'] ) ? $data['ids'] : array();
                $files = isset( $data['remote_files'] ) && is_array( $data['remote_files'] ) ? $data['remote_files'] : array();
                $n     = 0;
                foreach ( $ids as $id ) {
                        $id = sanitize_text_field( (string) $id );
                        if ( '' !== $id ) {
                                Configrator_Backup::delete( $id );
                                $n++;
                        }
                }
                foreach ( $files as $f ) {
                        $f = (string) $f;
                        // فقط user-N/remote-…zip مجاز است (ضد path traversal).
                        if ( ! preg_match( '/^user-\d+\/remote-[A-Za-z0-9\-\.]+\.zip$/', $f ) ) {
                                continue;
                        }
                        $path = Configrator_Plugin::storage_path( 'remote-backups/' . $f );
                        $deleted = is_file( $path ) ? @unlink( $path ) : false;
                        if ( $deleted && is_file( $path . '.json' ) ) {
                                @unlink( $path . '.json' );
                        }
                        if ( $deleted ) {
                                $n++;
                        }
                }
                Configrator_Plugin::log( "backup batch delete: {$n} item(s)" );
                return rest_ensure_response( array( 'ok' => true, 'deleted' => $n ) );
        }

        /**
         * بازگردانی کانفیگ از باندل: اول بکاپ وضعیت فعلی مودم (تا بازیابی خودش قابل
         * برگشت باشد)، سپس بارگذاری کانفیگ باندل و ریبوت.
         */
        public static function route_backup_restore( WP_REST_Request $req ) {
                $log_id = Configrator_Logger::start( 'restore', array(
                        'host' => $req->get_param( 'host' ),
                        'bundle' => $req->get_param( 'id' ),
                ) );
                $steps = array();
                try {
                        $host = self::normalize_host( $req->get_param( 'host' ) );
                        $id   = sanitize_text_field( $req->get_param( 'id' ) );

                        // استخراج کانفیگ از باندل.
                        $tmp   = rtrim( (string) sys_get_temp_dir(), '/\\' );
                        $gz    = $tmp . '/configrator-restore-' . wp_generate_password( 6, false, false ) . '.xml.gz';
                        if ( ! Configrator_Backup::extract_entry( $id, 'hw_ctree.xml.gz', $gz ) ) {
                                throw new RuntimeException( 'استخراج hw_ctree.xml.gz از باندل ناموفق بود' );
                        }
                        $xml   = gzdecode( file_get_contents( $gz ) );
                        if ( false === $xml || false === strpos( $xml, '<InternetGatewayDevice' ) ) {
                                throw new RuntimeException( 'کانفیگ داخل باندل معتبر نیست' );
                        }

                        $s = Configrator_Settings::all();
                        $driver = Configrator_Driver_HG8120C::from_settings( $host, array( 'log_id' => $log_id ) );

                        // گام ایمنی: بکاپ وضعیت فعلی مودم قبل از بازگردانی.
                        $steps[] = 'بکاپ وضعیت فعلی مودم قبل از بازگردانی...';
                        $pre = $driver->provision_prepare( array(
                                'acs_enable' => false, 'wan_internet_enable' => false, 'wan_voip_enable' => false,
                                'wan_tr069_enable' => false, 'wifi_apply' => false, 'fw_backup_enable' => false,
                                'inform_interval' => 0,
                        ) );
                        $steps = array_merge( $steps, $pre['steps'] );
                        $pre_bundle = null;
                        try {
                                $pre_bundle = Configrator_Backup::create_bundle( array(
                                        'host' => $host, 'model' => $req->get_param( 'model' ) ?? '', 'sw' => '', 'op' => 'pre-restore',
                                        'config_xml' => $pre['config_xml'] ?? '', 'config_gz_path' => $pre['config_gz'] ?? '',
                                        'boardinfo_path' => $pre['boardinfo'] ?? '', 'deviceinfo_txt' => $pre['deviceinfo'] ?? '',
                                ) );
                                $steps[] = 'باندل وضعیت فعلی: ' . $pre_bundle['id'];
                        } catch ( RuntimeException $e ) {
                                $steps[] = 'ساخت باندل پیش از بازگردانی ناموفق: ' . $e->getMessage();
                        }

                        // بازگردانی کانفیگ باندل + ریبوت.
                        $steps[] = 'بارگذاری کانفیگ باندل ' . $id . ' روی مودم...';
                        $driver->restore_config( $gz, $steps );
                        $fl = $driver->provision_flash();
                        $steps[] = $fl['message'];
                        Configrator_Logger::finish( $log_id, $fl['ok'] ? 'OK' : 'FAIL', 'pre_bundle=' . ( $pre_bundle['id'] ?? '-' ) );
                        Configrator_Plugin::log( "restore {$host}: bundle={$id} pre_bundle=" . ( $pre_bundle['id'] ?? '-' ) );
                        return rest_ensure_response( array( 'ok' => true, 'steps' => $steps, 'log_id' => $log_id ) );
                } catch ( RuntimeException $e ) {
                        return self::err( 'restore', $e, $log_id );
                }
        }
}
