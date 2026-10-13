<?php
/**
 * پل توسعه (Dev-Bridge) — صف فرمان‌های ایجنت پایتونی روی سیستم کاربر.
 *
 * ایجنت (configurator-agent/cfg_agent.py) که کاربر در زمان توسعه روی سیستمِ
 * متصل به مودم اجرا می‌کند، به این REST وصل می‌شود و کارها (telnet/HTTP/TFTP/
 * shell/file) را محلی اجرا و نتیجه را برمی‌گرداند. این مسیر همان الگوی احراز
 * هویت کلید API (X-Configrator-Key) را استفاده می‌کند.
 *
 * مسیرها (namespace configrator-api/v1):
 *   POST /agent/heartbeat  → ثبت حضور ایجنت
 *   POST /agent/poll       → دریافت و قفل کردن کارهای در انتظار
 *   POST /agent/results    → ارسال نتیجه کارها (دسته‌ای)
 *   GET  /agent/jobs       → فهرست کارهای اخیر (برای پایش)
 *   POST /agent/jobs       → درج کار جدید در صف
 *   GET  /agent/jobs/{id}  → جزئیات یک کار
 *   GET  /agent/bridge     → وضعیت پل (نسخه پلاگین، حضور ایجنت، صف)
 *
 * احراز هویت پل (v0.8.0): کلید اختصاصی پل (cfgb_…) از صفحه «پل توسعه» یا
 * همان کلید API لایسنس (cfgk_…). کلید پل مستقل قابل لغو/بازتولید است و
 * ارتباط ایجنت/توسعه‌دهنده را بدون واسطهٔ خارجی (گیت‌هاب) برقرار می‌کند.
 *
 * @package configrator
 */

if ( ! defined( 'ABSPATH' ) ) {
        exit;
}

class Configrator_Agent {

        const NAMESPACE_V1 = 'configrator-api/v1';

        /** ثانیه‌های قفل ادعا؛ بعد از این مدت کارِ بی‌نتیجه دوباره به صف برمی‌گردد. */
        const CLAIM_TTL = 900;

        /** نگهداری کارهای تمام‌شده (روز). */
        const RETENTION_DAYS = 7;

        /** آپشن کلید پل. */
        const BRIDGE_KEY_OPTION = 'configrator_bridge_key';

        /** آپشن رجیستری ماشین‌ها (شناسهٔ پایدار هر سیستم). */
        const MACHINES_OPTION = 'configrator_agent_machines';

        public static function init() {
                // ثبت روتی‌ها در rest_api_init (از configrator.php).
        }

        /* ---------------- کلید پل (Dev-Bridge Key) ---------------- */

        /**
         * کلید فعلی پل (یا رشتهٔ خالی = لغو شده).
         *
         * @return string
         */
        public static function bridge_key() {
                return (string) get_option( self::BRIDGE_KEY_OPTION, '' );
        }

        /**
         * ساخت/بازتولید کلید پل (فرمت cfgb_ + ۴۸ نویسهٔ هگز تصادفی).
         *
         * @return string کلید جدید.
         */
        public static function generate_bridge_key() {
                $key = 'cfgb_' . bin2hex( random_bytes( 24 ) );
                update_option( self::BRIDGE_KEY_OPTION, $key, false );
                Configrator_Plugin::log( 'bridge key generated (v' . CONFIGRATOR_VERSION . ')' );
                return $key;
        }

        /**
         * لغو کلید پل (کلید لایسنس همچنان روی مسیرهای agent کار می‌کند).
         */
        public static function revoke_bridge_key() {
                delete_option( self::BRIDGE_KEY_OPTION );
                Configrator_Plugin::log( 'bridge key revoked' );
        }

        /**
         * کد اتصال پل: <REST public base>#<کلید پل>.
         *
         * @return string رشتهٔ خالی اگر کلیدی نباشد.
         */
        public static function bridge_connection_code() {
                $key = self::bridge_key();
                if ( '' === $key ) {
                        return '';
                }
                return untrailingslashit( get_rest_url( null, self::NAMESPACE_V1 ) ) . '#' . $key;
        }

        /**
         * احراز هویت مخصوص مسیرهای agent: کلید لایسنس یا کلید پل.
         *
         * @param WP_REST_Request $req درخواست.
         * @return true|WP_Error
         */
        public static function auth( $req ) {
                $via_license = Configrator_Api::auth( $req );
                if ( true === $via_license ) {
                        return true;
                }
                $key = $req->get_header( 'X-Configrator-Key' );
                if ( '' === (string) $key && isset( $_SERVER['HTTP_X_CONFIGRATOR_KEY'] ) ) {
                        $key = sanitize_text_field( $_SERVER['HTTP_X_CONFIGRATOR_KEY'] );
                }
                $bridge = self::bridge_key();
                if ( '' !== $bridge && '' !== (string) $key && hash_equals( $bridge, (string) $key ) ) {
                        return true;
                }
                return new WP_Error( 'configrator_agent_auth', 'کلید پل یا کلید API نامعتبر است', array( 'status' => 401 ) );
        }

        public static function register_routes() {
                $auth = array( __CLASS__, 'auth' );
                register_rest_route( self::NAMESPACE_V1, '/agent/heartbeat', array(
                        'methods'             => array( 'GET', 'POST' ),
                        'callback'            => array( __CLASS__, 'route_heartbeat' ),
                        'permission_callback' => $auth,
                ) );
                register_rest_route( self::NAMESPACE_V1, '/agent/poll', array(
                        'methods'             => 'POST',
                        'callback'            => array( __CLASS__, 'route_poll' ),
                        'permission_callback' => $auth,
                ) );
                register_rest_route( self::NAMESPACE_V1, '/agent/results', array(
                        'methods'             => 'POST',
                        'callback'            => array( __CLASS__, 'route_results' ),
                        'permission_callback' => $auth,
                ) );
                register_rest_route( self::NAMESPACE_V1, '/agent/jobs', array(
                        'methods'             => array( 'GET', 'POST' ),
                        'callback'            => array( __CLASS__, 'route_jobs' ),
                        'permission_callback' => $auth,
                ) );
                register_rest_route( self::NAMESPACE_V1, '/agent/jobs/(?P<id>\d+)', array(
                        'methods'             => 'GET',
                        'callback'            => array( __CLASS__, 'route_job_get' ),
                        'permission_callback' => $auth,
                ) );
                register_rest_route( self::NAMESPACE_V1, '/agent/bridge', array(
                        'methods'             => array( 'GET', 'POST' ),
                        'callback'            => array( __CLASS__, 'route_bridge' ),
                        'permission_callback' => $auth,
                ) );
        }

        /* ---------------- صف: ذخیره/ادعا/نتیجه ---------------- */

        /**
         * درج کار جدید در صف.
         *
         * @param string $type    نوع کار (telnet.run, shell.run, ...).
         * @param array  $params  پارامترهای کار.
         * @param int    $timeout سقف اجرا (ثانیه).
         * @return int شناسه کار.
         */
        public static function enqueue( $type, $params = array(), $timeout = 120, $target = '' ) {
                return Configrator_DB::create_agent_job( (string) $type, is_array( $params ) ? $params : array(), max( 5, min( 3600, (int) $timeout ) ), (string) $target );
        }

        /**
         * آخرین حضور ایجنت را ثبت می‌کند (transient + رجیستری ماشین‌ها).
         *
         * v0.17.0 — با یک کلید می‌تواند بیش از یک سیستم متصل باشد؛ هر ماشین
         * با شناسهٔ پایدار خودش (machine ID) در رجیستری ثبت می‌شود تا اپراتور
         * بتواند دقیقاً بگوید کدام سیستم بررسی/تست شود.
         *
         * @param string $agent_id شناسه ایجنت (machine ID یا قدیمی hostname-version).
         * @param string $version  نسخه ایجنت.
         * @param array  $meta     متادیتا (host، mode، ...).
         */
        public static function heartbeat( $agent_id, $version, $meta = array() ) {
                $agent_id = sanitize_text_field( (string) $agent_id );
                set_transient( 'configrator_agent_heartbeat', array(
                        'agent_id' => $agent_id,
                        'version'  => sanitize_text_field( (string) $version ),
                        'meta'     => is_array( $meta ) ? $meta : array(),
                        'at'       => gmdate( 'c' ),
                ), 30 * DAY_IN_SECONDS );
                if ( '' === $agent_id ) {
                        return;
                }
                $machines = get_option( self::MACHINES_OPTION, array() );
                if ( ! is_array( $machines ) ) {
                        $machines = array();
                }
                $now       = time();
                $prev      = isset( $machines[ $agent_id ] ) && is_array( $machines[ $agent_id ] ) ? $machines[ $agent_id ] : array();
                $host      = sanitize_text_field( (string) ( $meta['host'] ?? ( $prev['host'] ?? '' ) ) );
                $machines[ $agent_id ] = array(
                        'version'    => sanitize_text_field( (string) $version ),
                        'host'       => $host,
                        'mode'       => sanitize_text_field( (string) ( $meta['mode'] ?? ( $prev['mode'] ?? '' ) ) ),
                        'label'      => sanitize_text_field( (string) ( $meta['label'] ?? ( $prev['label'] ?? '' ) ) ),
                        'jobs_done'  => max( (int) ( $meta['jobs_done'] ?? 0 ), (int) ( $prev['jobs_done'] ?? 0 ) ),
                        'first_seen' => empty( $prev['first_seen'] ) ? gmdate( 'c' ) : $prev['first_seen'],
                        'at'         => gmdate( 'c' ),
                        'ts'         => $now,
                );
                // garbage-collect: machines silent for 30 days drop out.
                foreach ( $machines as $k => $m ) {
                        if ( (int) ( $m['ts'] ?? 0 ) < $now - 30 * DAY_IN_SECONDS ) {
                                unset( $machines[ $k ] );
                        }
                }
                update_option( self::MACHINES_OPTION, $machines, false );
        }

        /**
         * فهرست ماشین‌های شناخته‌شدهٔ پل (برای پنل و هدف‌گیری فرمان‌ها).
         *
         * @return array شناسه => اطلاعات آخرین حضور.
         */
        public static function machines() {
                $machines = get_option( self::MACHINES_OPTION, array() );
                if ( ! is_array( $machines ) ) {
                        return array();
                }
                uasort( $machines, function ( $a, $b ) {
                        return (int) ( $b['ts'] ?? 0 ) <=> (int) ( $a['ts'] ?? 0 );
                } );
                return $machines;
        }

        /**
         * فهرست کارهای اخیر برای پایش.
         *
         * @param int $limit حداکثر تعداد.
         * @return array
         */
        public static function recent_jobs( $limit = 20 ) {
                return Configrator_DB::list_agent_jobs( (int) $limit );
        }

        /* ---------------- REST ---------------- */

        public static function route_heartbeat( WP_REST_Request $req ) {
                $body = $req->get_json_params();
                if ( ! is_array( $body ) ) {
                        $body = array();
                }
                self::heartbeat(
                        (string) ( $body['agent_id'] ?? 'agent' ),
                        (string) ( $body['version'] ?? '' ),
                        (array) ( $body['meta'] ?? array() )
                );
                return rest_ensure_response( array(
                        'ok'   => true,
                        'time' => gmdate( 'c' ),
                        'message' => 'حضور ایجنت ثبت شد',
                ) );
        }

        public static function route_poll( WP_REST_Request $req ) {
                $body = $req->get_json_params();
                if ( ! is_array( $body ) ) {
                        $body = array();
                }
                $agent_id = (string) ( $body['agent_id'] ?? 'agent' );
                $version  = (string) ( $body['version'] ?? '' );
                $limit    = max( 1, min( 10, (int) ( $body['limit'] ?? 5 ) ) );
                self::heartbeat( $agent_id, $version, (array) ( $body['meta'] ?? array() ) );

                $jobs = array();
                foreach ( (array) Configrator_DB::claim_agent_jobs( $agent_id, $limit ) as $j ) {
                        $jobs[] = array(
                                'id'      => (int) $j['id'],
                                'type'    => (string) $j['type'],
                                'params'  => json_decode( (string) $j['payload'], true ),
                                'timeout' => (int) $j['timeout'],
                                'target'  => (string) ( $j['target'] ?? '' ),
                        );
                }
                return rest_ensure_response( array(
                        'ok'        => true,
                        'jobs'      => $jobs,
                        'server_time' => gmdate( 'c' ),
                ) );
        }

        public static function route_results( WP_REST_Request $req ) {
                $body = $req->get_json_params();
                if ( ! is_array( $body ) || empty( $body['results'] ) || ! is_array( $body['results'] ) ) {
                        return new WP_Error( 'configrator_agent_results', 'بدنه درخواست نامعتبر است (results خالی)', array( 'status' => 400 ) );
                }
                $agent_id = (string) ( $body['agent_id'] ?? 'agent' );
                $version  = (string) ( $body['version'] ?? '' );
                $saved    = 0;
                foreach ( (array) $body['results'] as $r ) {
                        if ( empty( $r['id'] ) ) {
                                continue;
                        }
                        $out = array(
                                'ok'          => ! empty( $r['ok'] ) ? 1 : 0,
                                'data'        => $r['data'] ?? null,
                                'error'       => (string) ( $r['error'] ?? '' ),
                                'duration_ms' => (int) ( $r['duration_ms'] ?? 0 ),
                        );
                        Configrator_DB::save_agent_job_result( (int) $r['id'], ! empty( $r['ok'] ), $out, $agent_id, $version );
                        $saved++;
                }
                return rest_ensure_response( array(
                        'ok'      => true,
                        'saved'   => $saved,
                        'message' => 'نتایج ثبت شد',
                ) );
        }

        /**
         * GET → فهرست کارهای اخیر؛ POST → درج کار جدید.
         */
        public static function route_jobs( WP_REST_Request $req ) {
                if ( 'POST' === $req->get_method() ) {
                        $body = $req->get_json_params();
                        if ( ! is_array( $body ) || empty( $body['type'] ) ) {
                                return new WP_Error( 'configrator_agent_jobs', 'نوع کار (type) الزامی است', array( 'status' => 400 ) );
                        }
                        $id = self::enqueue( (string) $body['type'], (array) ( $body['params'] ?? array() ), (int) ( $body['timeout'] ?? 120 ), (string) ( $body['target'] ?? '' ) );
                        return rest_ensure_response( array(
                                'ok'   => true,
                                'id'   => $id,
                                'state' => 'pending',
                        ) );
                }
                $limit = max( 1, min( 100, (int) ( $req->get_param( 'per_page' ) ?: 20 ) ) );
                $jobs  = array();
                foreach ( (array) self::recent_jobs( $limit ) as $j ) {
                        $jobs[] = array(
                                'id'          => (int) $j['id'],
                                'type'        => (string) $j['type'],
                                'status'      => (string) $j['status'],
                                'ok'          => null === $j['ok'] ? null : (int) $j['ok'],
                                'agent_id'    => (string) $j['agent_id'],
                                'created_at'  => (string) $j['created_at'],
                                'finished_at' => (string) $j['finished_at'],
                                'result'      => json_decode( (string) $j['result'], true ),
                        );
                }
                return rest_ensure_response( array( 'ok' => true, 'jobs' => $jobs ) );
        }

        /**
         * GET /agent/bridge — وضعیت پل برای ایجنت/اپراتور (بدون افشای کلید).
         * v0.17.0 — فهرست ماشین‌های متصل هم برگردانده می‌شود.
         */
        public static function route_bridge( WP_REST_Request $req ) {
                $hb = get_transient( 'configrator_agent_heartbeat' );
                $machines = array();
                foreach ( self::machines() as $mid => $m ) {
                        $machines[] = array(
                                'machine_id' => (string) $mid,
                                'version'    => (string) ( $m['version'] ?? '' ),
                                'host'       => (string) ( $m['host'] ?? '' ),
                                'mode'       => (string) ( $m['mode'] ?? '' ),
                                'label'      => (string) ( $m['label'] ?? '' ),
                                'jobs_done'  => (int) ( $m['jobs_done'] ?? 0 ),
                                'first_seen' => (string) ( $m['first_seen'] ?? '' ),
                                'at'         => (string) ( $m['at'] ?? '' ),
                        );
                }
                return rest_ensure_response( array(
                        'ok'           => true,
                        'plugin'       => (string) CONFIGRATOR_VERSION,
                        'bridge_key'   => '' !== self::bridge_key() ? 'active' : 'revoked',
                        'agent'        => is_array( $hb ) ? array(
                                'agent_id' => (string) ( $hb['agent_id'] ?? '' ),
                                'version'  => (string) ( $hb['version'] ?? '' ),
                                'meta'     => (array) ( $hb['meta'] ?? array() ),
                                'at'       => (string) ( $hb['at'] ?? '' ),
                        ) : null,
                        'machines'     => $machines,
                        'pending'      => (int) Configrator_DB::count_agent_jobs( 'pending' ),
                        'server_time'  => gmdate( 'c' ),
                ) );
        }

        public static function route_job_get( WP_REST_Request $req ) {
                $j = Configrator_DB::get_agent_job( (int) $req['id'] );
                if ( ! $j ) {
                        return new WP_Error( 'configrator_agent_jobs', 'کار یافت نشد', array( 'status' => 404 ) );
                }
                return rest_ensure_response( array(
                        'ok'          => true,
                        'job'         => array(
                                'id'          => (int) $j['id'],
                                'type'        => (string) $j['type'],
                                'status'      => (string) $j['status'],
                                'params'      => json_decode( (string) $j['payload'], true ),
                                'result'      => json_decode( (string) $j['result'], true ),
                                'agent_id'    => (string) $j['agent_id'],
                                'target'      => (string) ( $j['target'] ?? '' ),
                                'created_at'  => (string) $j['created_at'],
                                'claimed_at'  => (string) $j['claimed_at'],
                                'finished_at' => (string) $j['finished_at'],
                        ),
                ) );
        }
}
