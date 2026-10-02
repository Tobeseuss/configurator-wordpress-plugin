<?php
/**
 * تنظیمات پلاگین (wp_options) — مقادیر پیش‌فرض از کالبدشکافی HG8120C مخابرات.
 *
 * @package configrator
 */

if ( ! defined( 'ABSPATH' ) ) {
	exit;
}

class Configrator_Settings {

	const OPTION_KEY = 'configrator_settings';

	/** @var array|null */
	private static $cache = null;

	public static function init() {
		add_action( 'admin_init', array( __CLASS__, 'register_settings' ) );
	}

	/**
	 * مقادیر پیش‌فرض همه تنظیمات.
	 */
	public static function defaults() {
		return array(
			// اتصال مودم.
			'default_modem_ip'  => '192.168.100.1',
			'telnet_user'       => 'root',
			'telnet_pass'       => 'admin',
			'su_pass'           => '',            // در V3R018 سو بدون رمز است؛ برای فریمورهای دیگر.
			'web_fingerprint'   => 1,             // استفاده از صفحه وب برای تشخیص تکمیلی.
			'wp_lan_ip'         => '',            // IP ماشین وردپرس در شبکه مودم (خالی = تشخیص خودکار).
			'tftp_port'         => 1069,
			'reboot_timeout'    => 240,           // حداکثر انتظار برای بالا آمدن مجدد مودم (ثانیه).

			// TR-069 (یارا).
			'acs_enable'        => 1,
			'acs_url'           => 'http://yaraacs.tci.ir:7547',
			'acs_user'          => 'yaraacs',
			'acs_pass'          => '',
			'cr_user'           => 'yaraacs',
			'cr_pass'           => '',
			'inform_interval'   => 30,

			// رِسیپی WAN اینترنت.
			'wan_internet_enable' => 1,
			'wan_internet_vlan'   => '800',
			'wan_internet_pri'    => '0',
			'wan_internet_bind'   => 'LAN1,LAN2',
			'wan_internet_ppp_user' => '',
			'wan_internet_ppp_pass' => '',

			// رِسیپی WAN صوت (برای واحدهایی که داشته باشند؛ update_or_create).
			'wan_voip_enable'   => 0,
			'wan_voip_vlan'     => '700',
			'wan_voip_pri'      => '5',

			// رِسیپی WAN مخصوص TR-069 (قالب؛ پیش‌فرض خاموش تا مدل واقعی تعیین شود).
			'wan_tr069_enable'  => 0,
			'wan_tr069_vlan'    => '300',
			'wan_tr069_pri'     => '0',

			// وایفای (فقط مودم‌های وایفای‌دار).
			'wifi_apply'        => 1,
			'wifi_ssid_prefix'  => 'WiFi',
			'wifi_pass_len'     => 8,

			// امنیت.
			'allow_tool_users'  => 'read',        // حداقل قابلیت برای استفاده از صفحه ابزار.

			// بکاپ‌ها و ایمنی.
			'backup_retention_hours' => 72,       // نگهداری باندل‌های بکاپ روی سرور (ساعت).
			'fw_backup_enable'  => 1,             // بکاپ فریمور (یک‌بار به‌ازای هر نسخه).
		);
	}

	public static function register_settings() {
		register_setting( 'configrator', self::OPTION_KEY, array(
			'type'              => 'array',
			'sanitize_callback' => array( __CLASS__, 'sanitize' ),
			'default'           => self::defaults(),
		) );
	}

	/**
	 * پاک‌سازی ورودی‌های تنظیمات.
	 *
	 * @param array $in ورودی خام.
	 * @return array
	 */
	public static function sanitize( $in ) {
		$out = self::defaults();
		if ( ! is_array( $in ) ) {
			return $out;
		}
		foreach ( $out as $key => $default ) {
			if ( ! isset( $in[ $key ] ) ) {
				continue;
			}
			$val = $in[ $key ];
			if ( is_int( $default ) ) {
				$out[ $key ] = absint( $val );
			} elseif ( 'acs_enable' === $key || 'wan_internet_enable' === $key || 'wan_voip_enable' === $key || 'wan_tr069_enable' === $key || 'wifi_apply' === $key || 'web_fingerprint' === $key || 'fw_backup_enable' === $key ) {
				$out[ $key ] = empty( $val ) ? 0 : 1;
			} else {
				$out[ $key ] = sanitize_text_field( (string) $val );
			}
		}
		// پورت TFTP باید در بازه معتبر باشد.
		$out['tftp_port'] = min( 65535, max( 1024, (int) $out['tftp_port'] ) );
		return $out;
	}

	/**
	 * دریافت همه تنظیمات (ادغام با پیش‌فرض‌ها).
	 *
	 * @return array
	 */
	public static function all() {
		if ( null === self::$cache ) {
			$saved       = get_option( self::OPTION_KEY, array() );
			self::$cache = wp_parse_args( is_array( $saved ) ? $saved : array(), self::defaults() );
		}
		return self::$cache;
	}

	/**
	 * دریافت یک تنظیم.
	 *
	 * @param string $key کلید.
	 * @return mixed
	 */
	public static function get( $key ) {
		$all = self::all();
		return isset( $all[ $key ] ) ? $all[ $key ] : null;
	}
}
