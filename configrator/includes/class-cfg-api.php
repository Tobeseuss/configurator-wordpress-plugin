<?php
/**
 * API مرکزی Configrator برای برنامه‌های کلاینت (دسکتاپ پایتون / اندروید آینده).
 *
 * احراز هویت: هدر `X-Configrator-Key: <کلید>` — کلیدها از پنل «کاربران و کلیدها»
 * ساخته و به هر کاربر اختصاص می‌یابند (هش sha256 در DB).
 *
 * مسیرها:
 *   GET  /wp-json/configrator-api/v1/handshake  → اعتبارسنجی کلید و نسخه‌ها (+ خط‌مشی لایسنس)
 *   GET  /wp-json/configrator-api/v1/sync       → کل دیتابیس مدل‌ها + پروفایل‌ها + کتابچه‌ها
 *   GET  /wp-json/configrator-api/v1/license    → چک‌این سبک لایسنس (اصل ۸ — تمدید ماهانه)
 *   POST /wp-json/configrator-api/v1/backup     → آپلود اختیاری باندل بکاپ (اصل ۸ — فقط آنلاین)
 *
 * @package configrator
 */

if ( ! defined( 'ABSPATH' ) ) {
        exit;
}

class Configrator_Api {

        const NAMESPACE_V1 = 'configrator-api/v1';
        const PROTOCOL     = 1;

        /* اصل ۸ — لایسنسینگ ماهانه: کاربر باید حداقل هر ماه یک‌بار با کلید به سرور
         * وصل شود؛ GRACE روز آخر بازه به‌عنوان هشدار نمایش داده می‌شود. */
        const LICENSE_INTERVAL_DAYS = 30;
        const LICENSE_GRACE_DAYS    = 7;

        /**
         * خط‌مشی لایسنس ارسالی به کلاینت‌ها (اصل ۸).
         *
         * @return array
         */
        public static function license_policy() {
                return array(
                        'interval_days' => (int) apply_filters( 'configrator_license_interval_days', self::LICENSE_INTERVAL_DAYS ),
                        'grace_days'    => (int) apply_filters( 'configrator_license_grace_days', self::LICENSE_GRACE_DAYS ),
                        'server_time'   => gmdate( 'c' ),
                );
        }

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
                /* v0.22.0 — دانلود فایل کانفیگ مدل‌های آزمایشی از مسیر API با کلید
                 * (دسترسی مستقیم به uploads/configrator/bundles/*.xml روی برخی
                 * هاست‌ها ۴۰۳ می‌شود — یافتهٔ زندهٔ tpptc.ir؛ علاوه بر آن فایل کانفیگ
                 * نباید عمومی باشد). */
                register_rest_route( self::NAMESPACE_V1, '/bundle/(?P<model_id>\d+)', array(
                        'methods'             => 'GET',
                        'callback'            => array( __CLASS__, 'route_bundle_download' ),
                        'permission_callback' => array( __CLASS__, 'auth' ),
                ) );
                /* اصل ۸ — چک‌این سبک لایسنس (تمدید ماهانه بدون sync کامل). */
                register_rest_route( self::NAMESPACE_V1, '/license', array(
                        'methods'             => array( 'GET', 'POST' ),
                        'callback'            => array( __CLASS__, 'route_license' ),
                        'permission_callback' => array( __CLASS__, 'auth' ),
                ) );
                /* اصل ۸ — بکاپ آنلاین اختیاری (فقط وقتی کاربر آنلاین است؛ آفلاین هرگز لازم نیست). */
                register_rest_route( self::NAMESPACE_V1, '/backup', array(
                        'methods'             => 'POST',
                        'callback'            => array( __CLASS__, 'route_backup_upload' ),
                        'permission_callback' => array( __CLASS__, 'auth' ),
                ) );
                /* v0.10.0 — تعریف پروفایل از برنامه دسکتاپ + سینک به پنل کاربر. */
                register_rest_route( self::NAMESPACE_V1, '/user-profile', array(
                        'methods'             => array( 'POST', 'PUT' ),
                        'callback'            => array( __CLASS__, 'route_user_profile_save' ),
                        'permission_callback' => array( __CLASS__, 'auth' ),
                ) );
                register_rest_route( self::NAMESPACE_V1, '/user-profiles', array(
                        'methods'             => 'GET',
                        'callback'            => array( __CLASS__, 'route_user_profile_list' ),
                        'permission_callback' => array( __CLASS__, 'auth' ),
                ) );
                register_rest_route( self::NAMESPACE_V1, '/user-profile/(?P<id>\d+)', array(
                        'methods'             => 'DELETE',
                        'callback'            => array( __CLASS__, 'route_user_profile_delete' ),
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
                // v0.21.0 — seed نسخه‌گیت‌شده: مسیر sync هم مدل‌های تازه را
                // می‌سازد (رفع RMD-11H مفقود در نصب بدون بازدید wp-admin).
                Configrator_Discovery::ensure_seed_current();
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
                                // v0.21.0 — مدل‌های آزمایشیِ فایل کانفیگ
                                'bundle_url'   => Configrator_Bundles::url_for_model( $m ),
                                'experimental' => ( Configrator_Bundles::ENGINE === ( $m['engine'] ?? '' ) ),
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
                        'license'      => self::license_policy(),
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
                        'license'        => self::license_policy(),
                        'last_used_at'   => isset( $row['last_used_at'] ) ? $row['last_used_at'] : null,
                ) );
        }

        /**
         * چک‌این سبک لایسنس (اصل ۸) — تمدید ماهانه بدون دانلود کل دیتابیس.
         */
        public static function route_license( WP_REST_Request $req ) {
                $row  = self::current_key_row( $req );
                $user = get_userdata( (int) $row['user_id'] );
                return rest_ensure_response( array(
                        'ok'           => true,
                        'license'      => self::license_policy(),
                        'last_used_at' => isset( $row['last_used_at'] ) ? $row['last_used_at'] : null,
                        'user'         => array( 'login' => $user ? $user->user_login : '' ),
                        'message'      => 'لایسنس تمدید شد',
                ) );
        }

        /**
         * آپلود اختیاری باندل بکاپ از برنامه دسکتاپ (اصل ۸ — فقط آنلاین؛ آفلاین مشکلی ایجاد نمی‌کند).
         *
         * بدنه JSON: { host, model, created, bundle_b64 (zip باندل محلی), note? }
         * ذخیره: uploads/configrator/remote-backups/user-{id}/remote-{host}-{stamp}.zip
         */
        public static function route_backup_upload( WP_REST_Request $req ) {
                $row  = self::current_key_row( $req );
                $user = get_userdata( (int) $row['user_id'] );
                $body = $req->get_json_params();
                if ( ! is_array( $body ) || empty( $body['bundle_b64'] ) ) {
                        return new WP_Error( 'configrator_api_backup', 'بدنه درخواست نامعتبر است (bundle_b64 خالی)', array( 'status' => 400 ) );
                }
                $bin = base64_decode( (string) $body['bundle_b64'], true ); // phpcs:ignore WordPress.PHP.DiscouragedPHPFunctions.obfuscation_base64_decode
                if ( false === $bin || '' === $bin ) {
                        return new WP_Error( 'configrator_api_backup', 'باندل base64 معتبر نیست', array( 'status' => 400 ) );
                }
                if ( strlen( $bin ) > 8 * 1024 * 1024 ) {
                        return new WP_Error( 'configrator_api_backup', 'باندل بزرگ‌تر از سقف ۸ مگابایت است', array( 'status' => 413 ) );
                }
                if ( 'PK' !== substr( $bin, 0, 2 ) ) {
                        return new WP_Error( 'configrator_api_backup', 'فایل باید zip باشد', array( 'status' => 400 ) );
                }
                $dir = Configrator_Plugin::storage_path( 'remote-backups/user-' . (int) $row['user_id'] );
                if ( ! is_dir( $dir ) ) {
                        wp_mkdir_p( $dir );
                }
                $host  = preg_replace( '/[^a-z0-9\-\.]/i', '', (string) ( $body['host'] ?? 'modem' ) );
                $host  = '' === $host ? 'modem' : $host;
                $stamp = gmdate( 'Ymd-His' );
                // v0.10.0 — بکاپ‌ها با شماره سریال مودم ثبت شوند (fallback: هاست).
                $serial = preg_replace( '/[^A-Za-z0-9\-]/', '', (string) ( $body['serial'] ?? '' ) );
                $note  = sanitize_text_field( (string) ( $body['note'] ?? '' ) );
                $key   = ( '' !== $serial ) ? $serial : $host;
                if ( 'firmware' === $note ) {
                        $name = 'remote-firmware-' . $key . '-' . $stamp . '.zip';
                } else {
                        $name = 'remote-' . $key . '-' . $stamp . '.zip';
                }
                $path  = $dir . '/' . $name;
                file_put_contents( $path, $bin );
                @file_put_contents( $dir . '/' . $name . '.json', wp_json_encode( array(
                        'host'    => sanitize_text_field( (string) ( $body['host'] ?? '' ) ),
                        'model'   => sanitize_text_field( (string) ( $body['model'] ?? '' ) ),
                        'serial'  => sanitize_text_field( (string) ( $body['serial'] ?? '' ) ),
                        'created' => sanitize_text_field( (string) ( $body['created'] ?? '' ) ),
                        'note'    => $note,
                        'user'    => $user ? $user->user_login : '',
                        'bytes'   => strlen( $bin ),
                ) ) );
                self::prune_remote_backups( $dir );
                Configrator_Plugin::log( sprintf( 'remote backup uploaded: user=%d file=%s bytes=%d', (int) $row['user_id'], $name, strlen( $bin ) ) );
                return rest_ensure_response( array(
                        'ok'    => true,
                        'saved' => true,
                        'file'  => $name,
                        'bytes' => strlen( $bin ),
                        'message' => 'بکاپ روی سایت ذخیره شد',
                ) );
        }

        /**
         * نگهداری حداکثر ۵۰ باندل جدید به‌ازای هر کاربر (بقیه حذف می‌شوند).
         *
         * @param string $dir پوشه بکاپ‌های ریموت کاربر.
         * @return int تعداد حذف‌شده.
         */
        private static function prune_remote_backups( $dir ) {
                $files = glob( $dir . '/remote-*.zip' );
                if ( ! $files || count( $files ) <= 50 ) {
                        return 0;
                }
                usort( $files, function ( $a, $b ) {
                        return filemtime( $b ) - filemtime( $a );
                } );
                $n = 0;
                foreach ( array_slice( $files, 50 ) as $old ) {
                        @unlink( $old );
                        @unlink( $old . '.json' );
                        $n++;
                }
                return $n;
        }

        public static function route_sync( WP_REST_Request $req ) {
                $row     = self::current_key_row( $req );
                $payload = self::build_sync_payload( (int) $row['user_id'] );
                $payload['sync_hash'] = md5( wp_json_encode( $payload ) );
                return rest_ensure_response( array( 'ok' => true, 'sync' => $payload ) );
        }

        /**
         * v0.22.0 — دانلود فایل کانفیگ یک مدل آزمایشی (#آزمایشی) از مسیر API
         * با کلید. پاسخ خودِ فایل XML است (نه JSON).
         */
        public static function route_bundle_download( WP_REST_Request $req ) {
                $model_id = (int) $req->get_param( 'model_id' );
                $m        = Configrator_DB::get_model( $model_id );
                if ( ! $m ) {
                        return new WP_Error( 'configrator_bundle', 'مدل یافت نشد', array( 'status' => 404 ) );
                }
                if ( ( $m['engine'] ?? '' ) !== Configrator_Bundles::ENGINE || empty( $m['bundle_file'] ) ) {
                        return new WP_Error( 'configrator_bundle', 'این مدل فایل کانفیگ ثبت‌شده ندارد', array( 'status' => 404 ) );
                }
                $slug = preg_replace( '/[^a-z0-9\-]/i', '', (string) $m['slug'] );
                $path = Configrator_Bundles::dir() . '/' . $slug . '.xml';
                if ( '' === $slug || ! is_readable( $path ) ) {
                        return new WP_Error( 'configrator_bundle', 'فایل کانفیگ روی سرور یافت نشد — دوباره از پنل آپلود کنید', array( 'status' => 404 ) );
                }
                Configrator_Plugin::log( "bundle downloaded: model_id={$model_id} ({$slug}.xml)" );
                header( 'Content-Type: application/octet-stream' );
                header( 'Content-Length: ' . (string) filesize( $path ) );
                header( 'Content-Disposition: attachment; filename="' . $slug . '.xml"' );
                readfile( $path ); // phpcs:ignore WordPress.WP.AlternativeFunctions.file_system_operations_readfile
                exit;
        }

        /* ------------- v0.10.0 — پروفایل کاربر از برنامه دسکتاپ ------------- */

        /**
         * ذخیره پروفایل اختصاصی کاربر (از برنامه Configurator).
         * بدنه: { id?, model_id, name, is_default?, data }
         */
        public static function route_user_profile_save( WP_REST_Request $req ) {
                $row  = self::current_key_row( $req );
                $user_id = (int) $row['user_id'];
                $body = $req->get_json_params();
                if ( ! is_array( $body ) || empty( $body['model_id'] ) || empty( $body['name'] ) ) {
                        return new WP_Error( 'configrator_api_uprof', 'نام پروفایل و مدل الزامی است', array( 'status' => 200 ) );
                }
                $id = Configrator_DB::save_user_profile( array(
                        'id'         => (int) ( $body['id'] ?? 0 ),
                        'user_id'    => $user_id,
                        'model_id'   => (int) $body['model_id'],
                        'name'       => (string) $body['name'],
                        'is_default' => (int) ( $body['is_default'] ?? 0 ),
                        'data'       => (array) ( $body['data'] ?? array() ),
                ) );
                Configrator_Plugin::log( sprintf( 'api user-profile saved: id=%d user=%d model=%d name=%s', $id, $user_id, (int) $body['model_id'], (string) $body['name'] ) );
                return rest_ensure_response( array(
                        'ok'      => true,
                        'id'      => $id,
                        'message' => 'پروفایل ذخیره شد',
                ) );
        }

        /**
         * فهرست پروفایل‌های کاربر کلید (اختیاری: ?model_id=).
         */
        public static function route_user_profile_list( WP_REST_Request $req ) {
                $row      = self::current_key_row( $req );
                $model_id = (int) $req->get_param( 'model_id' );
                $out = array();
                foreach ( (array) Configrator_DB::get_user_profiles( (int) $row['user_id'], $model_id ) as $p ) {
                        $out[] = array(
                                'id'         => (int) $p['id'],
                                'model_id'   => (int) $p['model_id'],
                                'name'       => $p['name'],
                                'is_default' => (int) $p['is_default'],
                                'data'       => json_decode( (string) $p['data_json'], true ),
                        );
                }
                return rest_ensure_response( array( 'ok' => true, 'profiles' => $out ) );
        }

        /**
         * حذف پروفایل کاربر — فقط مالکش (پروفایل‌های global از برنامه حذف نمی‌شوند).
         */
        public static function route_user_profile_delete( WP_REST_Request $req ) {
                $row  = self::current_key_row( $req );
                $p = Configrator_DB::get_user_profile( (int) $req->get_param( 'id' ) );
                if ( ! $p || (int) $p['user_id'] !== (int) $row['user_id'] ) {
                        return new WP_Error( 'configrator_api_uprof', 'پروفایل یافت نشد', array( 'status' => 200 ) );
                }
                Configrator_DB::delete_user_profile( (int) $p['id'] );
                Configrator_Plugin::log( sprintf( 'api user-profile deleted: id=%d user=%d', (int) $p['id'], (int) $row['user_id'] ) );
                return rest_ensure_response( array( 'ok' => true ) );
        }
}
