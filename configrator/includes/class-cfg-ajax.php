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
		register_rest_route( 'configrator/v1', '/toolmeta', array_merge( $common, array(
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
		register_rest_route( 'configrator/v1', '/profiles', array_merge( $admin, array(
			'methods'  => array( 'GET', 'POST' ),
			'callback' => array( __CLASS__, 'route_profiles' ),
		) ) );
		register_rest_route( 'configrator/v1', '/profiles/(?P<id>\d+)', array_merge( $admin, array(
			'methods'  => array( 'GET', 'DELETE' ),
			'callback' => array( __CLASS__, 'route_profile_single' ),
		) ) );
		register_rest_route( 'configrator/v1', '/logs', array_merge( $admin, array(
			'methods'  => 'GET',
			'callback' => array( __CLASS__, 'route_logs' ),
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
			if ( $profile && $model ) {
				$recipe = Configrator_DB::recipe_from_profile( $model, $profile );
				if ( ! empty( $recipe ) ) {
					$recipe['profile_id']   = (int) $profile_id;
					$recipe['profile_name'] = $profile['name'];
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

			// تطبیق با مدل‌های ثبت‌شده + پروفایل‌های موجود.
			$model    = Configrator_DB::get_model_by_base( $info['model'] );
			$profiles = array();
			$model_id = 0;
			if ( $model ) {
				$model_id = (int) $model['id'];
				foreach ( Configrator_DB::get_profiles( $model_id ) as $p ) {
					$profiles[] = array( 'id' => (int) $p['id'], 'name' => $p['name'], 'is_default' => (int) $p['is_default'] );
				}
			}
			return rest_ensure_response( array(
				'ok'        => true,
				'host'      => $host,
				'info'      => $info,
				'model_id'  => $model_id,
				'profiles'  => $profiles,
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
			$host   = self::normalize_host( $req->get_param( 'host' ) );
			$recipe = self::build_recipe( (int) $req->get_param( 'profile_id' ) );
			$driver = self::make_driver( $host, $log_id );
			$result = $driver->provision_prepare( $recipe );
			Configrator_Logger::finish( $log_id, 'OK', 'profile=' . ( $recipe['profile_name'] ?? 'settings' ) );
			Configrator_Plugin::log( "prepare {$host}: profile=" . ( $recipe['profile_name'] ?? 'settings' ) );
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
	 * متادیتای صفحه ابزار برای کاربران عادی: مدل‌ها + پروفایل‌های هر مدل.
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
			return rest_ensure_response( array( 'ok' => true, 'id' => $id ) );
		}
		return rest_ensure_response( array( 'ok' => true, 'models' => Configrator_DB::get_models() ) );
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
			return rest_ensure_response( array( 'ok' => true, 'profiles' => Configrator_DB::get_profiles( $model_id ) ) );
		}
		return new WP_Error( 'configrator_profiles', 'model_id الزامی است', array( 'status' => 200 ) );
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

	public static function route_logs( WP_REST_Request $req ) {
		$id      = preg_replace( '/[^a-z0-9\-]/i', '', (string) $req->get_param( 'id' ) );
		$logs    = Configrator_Logger::list_logs();
		$content = '' !== $id ? Configrator_Logger::read( $id ) : null;
		return rest_ensure_response( array( 'ok' => true, 'logs' => $logs, 'content' => $content, 'selected' => $id ) );
	}
}
