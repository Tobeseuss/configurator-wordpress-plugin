<?php
/**
 * شورت‌کد صفحه ابزار [configrator_tool].
 *
 * @package configrator
 */

if ( ! defined( 'ABSPATH' ) ) {
	exit;
}

class Configrator_Shortcode {

	public static function init() {
		add_shortcode( 'configrator_tool', array( __CLASS__, 'render' ) );
		add_action( 'wp_enqueue_scripts', array( __CLASS__, 'enqueue' ) );
	}

	public static function enqueue() {
		wp_register_style( 'configrator', CONFIGRATOR_URL . 'assets/css/configrator.css', array(), CONFIGRATOR_VERSION );
		wp_register_script( 'configrator', CONFIGRATOR_URL . 'assets/js/configrator.js', array(), CONFIGRATOR_VERSION, true );
	}

	public static function render() {
		if ( ! is_user_logged_in() ) {
			return '<div class="cfg-tool" dir="rtl"><p>برای استفاده از ابزار پیکربندی باید وارد سایت شوید.</p></div>';
		}
		wp_enqueue_style( 'configrator' );
		wp_enqueue_script( 'configrator' );

		$s = Configrator_Settings::all();
		$auto_ip = '' !== $s['wp_lan_ip'] ? $s['wp_lan_ip'] : ( isset( $_SERVER['SERVER_ADDR'] ) ? $_SERVER['SERVER_ADDR'] : '' );
		$is_admin = current_user_can( 'manage_options' );

		wp_localize_script( 'configrator', 'ConfigratorCfg', array(
			'rest'      => esc_url_raw( rest_url( 'configrator/v1' ) ),
			'nonce'     => wp_create_nonce( 'wp_rest' ),
			'defaultIp' => $s['default_modem_ip'],
			'wpIp'      => $auto_ip,
			'rebootTimeout' => (int) $s['reboot_timeout'],
			'isAdmin'   => $is_admin ? 1 : 0,
			'i18n'      => array(
				'detecting'   => 'در حال شناسایی مودم...',
				'preparing'   => 'در حال دریافت و ویرایش کانفیگ...',
				'flashing'    => 'در حال فلش و ریبوت مودم...',
				'waiting'     => 'مودم در حال راه‌اندازی مجدد است؛ منتظر بمانید...',
				'verifying'   => 'در حال راستی‌آزمایی تنظیمات...',
				'done'        => 'پیکربندی با موفقیت انجام شد',
				'failed'      => 'عملیات ناموفق بود',
				'notFound'    => 'مودم شناسایی نشد — اتصال و IP را بررسی کنید',
				'wifiApplied' => 'WiFi با مشخصات زیر پیکربندی شد',
			),
		) );

		ob_start();
		?>
		<div class="cfg-tool" dir="rtl" id="cfg-tool">
			<div class="cfg-head">
				<h3>ابزار پیکربندی مودم فیبر نوری</h3>
				<p class="cfg-hint">تمام مراحل روی همین شبکه و بدون نیاز به اینترنت انجام می‌شود. مودم را با کابل LAN به این سیستم متصل کنید.</p>
			</div>

			<div class="cfg-row">
				<label for="cfg-host">آدرس مودم:</label>
				<input type="text" id="cfg-host" value="<?php echo esc_attr( $s['default_modem_ip'] ); ?>">
				<button type="button" class="cfg-btn" id="cfg-ping">تست اتصال</button>
				<button type="button" class="cfg-btn" id="cfg-detect">۱. شناسایی مودم</button>
			</div>
			<div id="cfg-ping-result" class="cfg-ping cfg-hidden"></div>

			<div id="cfg-detect-result" class="cfg-card cfg-hidden"></div>

			<div class="cfg-row" id="cfg-model-row" style="display:none">
				<label for="cfg-model-manual">مدل مودم (انتخاب دستی — فقط مدیرکل):</label>
				<select id="cfg-model-manual" class="cfg-profile-select"></select>
				<span class="cfg-hint">برای کاربران عادی مدل همیشه خودکار از مودم شناسایی می‌شود.</span>
			</div>

			<div class="cfg-row" id="cfg-profile-row" style="display:none">
				<label for="cfg-profile">پروفایل تنظیمات:</label>
				<select id="cfg-profile" class="cfg-profile-select"></select>
			</div>

			<div class="cfg-row">
				<button type="button" class="cfg-btn cfg-primary" id="cfg-apply" disabled>۲. انجام تنظیمات (بر اساس پروفایل انتخابی)</button>
			</div>

			<div id="cfg-progress" class="cfg-hidden">
				<div class="cfg-progress"><div class="cfg-progress-bar" id="cfg-progress-bar"></div></div>
				<ul class="cfg-steps">
					<li data-step="prepare">دریافت و ویرایش کانفیگ</li>
					<li data-step="flash">فلش و راه‌اندازی مجدد</li>
					<li data-step="wait">انتظار برای بالا آمدن مودم</li>
					<li data-step="verify">راستی‌آزمایی</li>
				</ul>
				<div id="cfg-progress-log" class="cfg-log"></div>
			</div>

			<div id="cfg-final" class="cfg-hidden"></div>
		</div>
		<?php
		return ob_get_clean();
	}
}
