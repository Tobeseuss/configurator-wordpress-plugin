<?php
/**
 * API مرکزی Configrator برای برنامه‌های کلاینت (دسکتاپ پایتون / اندروید آینده).
 *
 * احراز هویت: هدر `X-Configrator-Key: <کلید>` — کلیدها از پنل «کاربران و کلیدها»
 * ساخته و به هر کاربر اختصاص می‌یابند (هش sha256 در DB).
 *
 * مسیرها:
 *   GET /wp-json/configrator-api/v1/handshake  → اعتبارسنجی کلید و نسخه‌ها
 *   GET /wp-json/configrator-api/v1/sync       → کل دیتابیس مدل‌ها + پروفایل‌ها + کتابچه‌ها
 *
 * @package configrator
 */

if ( ! defined( 'ABSPATH' ) ) {
        exit;
}

class Configrator_Api {

        const NAMESPACE_V1 = 'configrator-api/v1';
        const PROTOCOL     = 1;

        public static function init() {
                // ثبت روتی‌ها در rest_api_init (از configrator.php).
        }

        /**
         * آدرس کامل پایه API مرکزی (برای نمایش در پنل و ساخت کد اتصال).
         */
        public static function api_base() {
                return rest_url( self::NAMESPACE_V1 );
        }

        /**
         * «کد اتصال» ترکیبی = آدرس API + کلید در یک رشته.
         * فرمت: <api_base>#<key>  (مثل محتوای QR ولی متنی؛ کافی است در برنامه
         * Configurator یک‌جا پیست شود — آدرس و کلید با جداکننده # جدا می‌شوند).
         *
         * @param string $raw_key کلید خام (فقط هنگام ساخت در دسترس است).
         * @return string
         */
        public static function connection_code( $raw_key ) {
                return self::api_base() . '#' . trim( (string) $raw_key );
        }

        public static function register_routes() {
                register_rest_route( self::NAMESPACE_V1, '/handshake', array(
                        'methods'             => array( 'GET', 'POST' ),
                        'callback'            => array( __CLASS__, 'route_handshake' ),
                        'permission_callback' => array( __CLASS__, 'auth' ),
                ) );
                register_rest_route( self::NAMESPACE_V1, '/sync', array(
                        'methods'             => 'GET',
                        'callback'            => array( __CLASS__, 'route_sync' ),
                        'permission_callback' => array( __CLASS__, 'auth' ),
                ) );
        }

        /**
         * احراز هویت با کلید API.
         *
         * @param WP_REST_Request $req درخواست.
         * @return true|WP_Error
         */
        public static function auth( $req ) {
                $key = $req->get_header( 'X-Configrator-Key' );
                if ( '' === (string) $key && isset( $_SERVER['HTTP_X_CONFIGRATOR_KEY'] ) ) {
                        $key = sanitize_text_field( $_SERVER['HTTP_X_CONFIGRATOR_KEY'] );
                }
                $row = Configrator_DB::find_api_key( (string) $key );
                if ( ! $row ) {
                        return new WP_Error( 'configrator_api_auth', 'کلید API نامعتبر یا غیرفعال است', array( 'status' => 401 ) );
                }
                return true;
        }

        private static function current_key_row( $req ) {
                return Configrator_DB::find_api_key( (string) $req->get_header( 'X-Configrator-Key' ) );
        }

        /**
         * ساخت payload کامل sync (مدل‌ها + پروفایل‌های سراسری + پروفایل‌های اختصاصی کاربر).
         *
         * @param int $user_id کاربر متصل.
         * @return array
         */
        public static function build_sync_payload( $user_id ) {
                $models = array();
                foreach ( (array) Configrator_DB::get_models() as $m ) {
                        $models[] = array(
                                'id'           => (int) $m['id'],
                                'slug'         => $m['slug'],
                                'brand'        => $m['brand'],
                                'base_model'   => $m['base_model'],
                                'display_name' => $m['display_name'],
                                'wifi'         => $m['wifi'],
                                'engine'       => $m['engine'],
                                'config'       => array(
                                        'main'   => $m['config_main'],
                                        'backup' => $m['config_backup'],
                                ),
                                'sw_hint'      => $m['sw_hint'],
                                'schema'       => json_decode( (string) $m['schema_json'], true ),
                                'docs'         => (string) $m['docs'],
                                'book_url'     => Configrator_Books::url_for_model( $m ),
                                'access'       => array(
                                        'telnet_user' => Configrator_Settings::get( 'telnet_user' ),
                                        'telnet_pass' => Configrator_Settings::get( 'telnet_pass' ),
                                        'su_pass'     => Configrator_Settings::get( 'su_pass' ),
                                        'tftp_port'   => (int) Configrator_Settings::get( 'tftp_port' ),
                                ),
                        );
                }

                $profiles = array();
                foreach ( (array) Configrator_DB::get_models() as $m ) {
                        foreach ( (array) Configrator_DB::get_profiles( (int) $m['id'] ) as $p ) {
                                $profiles[] = array(
                                        'id'         => (int) $p['id'],
                                        'model_id'   => (int) $p['model_id'],
                                        'name'       => $p['name'],
                                        'is_default' => (int) $p['is_default'],
                                        'scope'      => 'global',
                                        'data'       => json_decode( (string) $p['data_json'], true ),
                                );
                        }
                }

                $assignments = array();
                foreach ( (array) Configrator_DB::get_user_profiles( $user_id ) as $p ) {
                        $assignments[] = array(
                                'id'         => (int) $p['id'],
                                'model_id'   => (int) $p['model_id'],
                                'name'       => $p['name'],
                                'is_default' => (int) $p['is_default'],
                                'scope'      => 'user',
                                'data'       => json_decode( (string) $p['data_json'], true ),
                        );
                }

                $u = get_userdata( $user_id );

                return array(
                        'protocol'     => self::PROTOCOL,
                        'generated_at' => gmdate( 'c' ),
                        'plugin_version' => CONFIGRATOR_VERSION,
                        'site'         => array( 'name' => get_bloginfo( 'name' ), 'url' => home_url( '/' ) ),
                        'user'         => array( 'id' => (int) $user_id, 'login' => $u ? $u->user_login : '', 'display_name' => $u ? $u->display_name : '' ),
                        'models'       => $models,
                        'profiles'     => $profiles,
                        'assignments'  => $assignments,
                );
        }

        public static function route_handshake( WP_REST_Request $req ) {
                $row  = self::current_key_row( $req );
                $user = get_userdata( (int) $row['user_id'] );
                return rest_ensure_response( array(
                        'ok'             => true,
                        'protocol'       => self::PROTOCOL,
                        'plugin_version' => CONFIGRATOR_VERSION,
                        'site'           => array( 'name' => get_bloginfo( 'name' ), 'url' => home_url( '/' ) ),
                        'user'           => array( 'login' => $user ? $user->user_login : '', 'display_name' => $user ? $user->display_name : '' ),
                        'api_base'       => self::api_base(),
                ) );
        }

        public static function route_sync( WP_REST_Request $req ) {
                $row     = self::current_key_row( $req );
                $payload = self::build_sync_payload( (int) $row['user_id'] );
                $payload['sync_hash'] = md5( wp_json_encode( $payload ) );
                return rest_ensure_response( array( 'ok' => true, 'sync' => $payload ) );
        }
}
