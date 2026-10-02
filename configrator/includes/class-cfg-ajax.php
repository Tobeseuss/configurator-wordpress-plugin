<?php
/**
 * مسیرهای REST برای صفحه ابزار (شناسایی/پیکربندی).
 *
 * احراز هویت: کوکی وردپرس + X-WP-Nonce؛ اجازه بر اساس تنظیم allow_tool_users.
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
		register_rest_route( 'configrator/v1', '/detect', array(
			'methods'             => array( 'POST', 'GET' ),
			'callback'            => array( __CLASS__, 'route_detect' ),
			'permission_callback' => array( __CLASS__, 'can_use_tool' ),
			'args'                => array(
				'host' => array( 'required' => true, 'sanitize_callback' => 'sanitize_text_field' ),
			),
		) );
		register_rest_route( 'configrator/v1', '/prepare', array(
			'methods'             => 'POST',
			'callback'            => array( __CLASS__, 'route_prepare' ),
			'permission_callback' => array( __CLASS__, 'can_use_tool' ),
			'args'                => array(
				'host' => array( 'required' => true, 'sanitize_callback' => 'sanitize_text_field' ),
			),
		) );
		register_rest_route( 'configrator/v1', '/flash', array(
			'methods'             => 'POST',
			'callback'            => array( __CLASS__, 'route_flash' ),
			'permission_callback' => array( __CLASS__, 'can_use_tool' ),
			'args'                => array(
				'host' => array( 'required' => true, 'sanitize_callback' => 'sanitize_text_field' ),
			),
		) );
		register_rest_route( 'configrator/v1', '/verify', array(
			'methods'             => 'POST',
			'callback'            => array( __CLASS__, 'route_verify' ),
			'permission_callback' => array( __CLASS__, 'can_use_tool' ),
			'args'                => array(
				'host' => array( 'required' => true, 'sanitize_callback' => 'sanitize_text_field' ),
			),
		) );
	}

	/**
	 * اجازه استفاده از ابزار.
	 *
	 * @return bool
	 */
	public static function can_use_tool() {
		if ( ! is_user_logged_in() ) {
			return false;
		}
		$cap = Configrator_Settings::get( 'allow_tool_users' );
		$cap = $cap ? $cap : 'read';
		return current_user_can( $cap ) || current_user_can( 'manage_options' );
	}

	private static function make_driver( $host ) {
		$host = self::normalize_host( $host );
		return Configrator_Driver_HG8120C::from_settings( $host );
	}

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

	private static function build_recipe() {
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

	public static function route_detect( WP_REST_Request $req ) {
		try {
			$host = self::normalize_host( $req->get_param( 'host' ) );
			$pair = Configrator_Driver_Factory::connect_and_detect(
				$host,
				Configrator_Settings::get( 'telnet_user' ),
				Configrator_Settings::get( 'telnet_pass' ),
				Configrator_Settings::get( 'su_pass' )
			);
			Configrator_Plugin::log( "detect {$host}: model={$pair['info']['model']} sw={$pair['info']['sw']}" );
			return rest_ensure_response( array( 'ok' => true, 'host' => $host, 'info' => $pair['info'] ) );
		} catch ( RuntimeException $e ) {
			Configrator_Plugin::log( 'detect error: ' . $e->getMessage() );
			return new WP_Error( 'configrator_detect', $e->getMessage(), array( 'status' => 200 ) );
		}
	}

	public static function route_prepare( WP_REST_Request $req ) {
		try {
			$host   = self::normalize_host( $req->get_param( 'host' ) );
			$driver = self::make_driver( $host );
			$result = $driver->provision_prepare( self::build_recipe() );
			Configrator_Plugin::log( "prepare {$host}: " . count( $result['steps'] ) . ' steps, backup=' . $result['backup'] );
			return rest_ensure_response( array( 'ok' => true, 'host' => $host, 'result' => $result ) );
		} catch ( RuntimeException $e ) {
			Configrator_Plugin::log( 'prepare error: ' . $e->getMessage() );
			return new WP_Error( 'configrator_prepare', $e->getMessage(), array( 'status' => 200 ) );
		}
	}

	public static function route_flash( WP_REST_Request $req ) {
		try {
			$host   = self::normalize_host( $req->get_param( 'host' ) );
			$driver = self::make_driver( $host );
			$result = $driver->provision_flash();
			Configrator_Plugin::log( "flash {$host}: " . ( $result['ok'] ? 'reboot sent' : $result['message'] ) );
			return rest_ensure_response( array( 'ok' => true, 'host' => $host, 'result' => $result ) );
		} catch ( RuntimeException $e ) {
			Configrator_Plugin::log( 'flash error: ' . $e->getMessage() );
			return new WP_Error( 'configrator_flash', $e->getMessage(), array( 'status' => 200 ) );
		}
	}

	public static function route_verify( WP_REST_Request $req ) {
		try {
			$host   = self::normalize_host( $req->get_param( 'host' ) );
			$driver = self::make_driver( $host );
			$result = $driver->provision_verify( self::build_recipe() );
			Configrator_Plugin::log( "verify {$host}: ok=" . ( $result['ok'] ? '1' : '0' ) );
			return rest_ensure_response( array( 'ok' => true, 'host' => $host, 'result' => $result ) );
		} catch ( RuntimeException $e ) {
			Configrator_Plugin::log( 'verify error: ' . $e->getMessage() );
			return new WP_Error( 'configrator_verify', $e->getMessage(), array( 'status' => 200 ) );
		}
	}
}
