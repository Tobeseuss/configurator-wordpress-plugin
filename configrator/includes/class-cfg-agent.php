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

	public static function init() {
		// ثبت روتی‌ها در rest_api_init (از configrator.php).
	}

	public static function register_routes() {
		register_rest_route( self::NAMESPACE_V1, '/agent/heartbeat', array(
			'methods'             => array( 'GET', 'POST' ),
			'callback'            => array( __CLASS__, 'route_heartbeat' ),
			'permission_callback' => array( 'Configrator_Api', 'auth' ),
		) );
		register_rest_route( self::NAMESPACE_V1, '/agent/poll', array(
			'methods'             => 'POST',
			'callback'            => array( __CLASS__, 'route_poll' ),
			'permission_callback' => array( 'Configrator_Api', 'auth' ),
		) );
		register_rest_route( self::NAMESPACE_V1, '/agent/results', array(
			'methods'             => 'POST',
			'callback'            => array( __CLASS__, 'route_results' ),
			'permission_callback' => array( 'Configrator_Api', 'auth' ),
		) );
		register_rest_route( self::NAMESPACE_V1, '/agent/jobs', array(
			'methods'             => array( 'GET', 'POST' ),
			'callback'            => array( __CLASS__, 'route_jobs' ),
			'permission_callback' => array( 'Configrator_Api', 'auth' ),
		) );
		register_rest_route( self::NAMESPACE_V1, '/agent/jobs/(?P<id>\d+)', array(
			'methods'             => 'GET',
			'callback'            => array( __CLASS__, 'route_job_get' ),
			'permission_callback' => array( 'Configrator_Api', 'auth' ),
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
	public static function enqueue( $type, $params = array(), $timeout = 120 ) {
		return Configrator_DB::create_agent_job( (string) $type, is_array( $params ) ? $params : array(), max( 5, min( 3600, (int) $timeout ) ) );
	}

	/**
	 * آخرین حضور ایجنت را ثبت می‌کند (transient).
	 *
	 * @param string $agent_id شناسه ایجنت.
	 * @param string $version  نسخه ایجنت.
	 * @param array  $meta     متادیتا (host، os، ...).
	 */
	public static function heartbeat( $agent_id, $version, $meta = array() ) {
		set_transient( 'configrator_agent_heartbeat', array(
			'agent_id' => sanitize_text_field( (string) $agent_id ),
			'version'  => sanitize_text_field( (string) $version ),
			'meta'     => is_array( $meta ) ? $meta : array(),
			'at'       => gmdate( 'c' ),
		), 30 * DAY_IN_SECONDS );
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
			$id = self::enqueue( (string) $body['type'], (array) ( $body['params'] ?? array() ), (int) ( $body['timeout'] ?? 120 ) );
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
				'created_at'  => (string) $j['created_at'],
				'claimed_at'  => (string) $j['claimed_at'],
				'finished_at' => (string) $j['finished_at'],
			),
		) );
	}
}
