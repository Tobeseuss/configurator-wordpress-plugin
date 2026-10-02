<?php
/**
 * صفحه تنظیمات مدیریت.
 *
 * @package configrator
 */

if ( ! defined( 'ABSPATH' ) ) {
	exit;
}

class Configrator_Admin {

	public static function init() {
		add_action( 'admin_menu', array( __CLASS__, 'add_menu' ) );
		add_action( 'admin_enqueue_scripts', array( __CLASS__, 'enqueue' ) );
	}

	public static function add_menu() {
		add_options_page(
			'Configrator',
			'Configrator',
			'manage_options',
			'configrator',
			array( __CLASS__, 'render_page' )
		);
	}

	public static function enqueue( $hook ) {
		if ( 'settings_page_configrator' !== $hook ) {
			return;
		}
		wp_enqueue_style( 'configrator-admin', CONFIGRATOR_URL . 'assets/css/configrator.css', array(), CONFIGRATOR_VERSION );
	}

	public static function render_page() {
		if ( ! current_user_can( 'manage_options' ) ) {
			return;
		}
		$s = Configrator_Settings::all();
		?>
		<div class="wrap" dir="rtl">
			<h1>تنظیمات Configrator</h1>
			<p class="cfg-hint">پیکربندی خودکار مودم‌های فیبر نوری. صفحه ابزار برای تکنسین‌ها با شورت‌کد <code>[configrator_tool]</code> در دسترس است.</p>
			<form method="post" action="options.php">
				<?php settings_fields( 'configrator' ); ?>
				<h2 class="cfg-sec">اتصال مودم</h2>
				<table class="form-table" role="presentation">
					<tr><th>IP پیش‌فرض مودم</th>
						<td><input type="text" name="<?php echo esc_attr( Configrator_Settings::OPTION_KEY ); ?>[default_modem_ip]" value="<?php echo esc_attr( $s['default_modem_ip'] ); ?>" class="regular-text"></td></tr>
					<tr><th>کاربر/رمز تلنت</th>
						<td>
							<input type="text" name="<?php echo esc_attr( Configrator_Settings::OPTION_KEY ); ?>[telnet_user]" value="<?php echo esc_attr( $s['telnet_user'] ); ?>" class="small-text">
							<input type="text" name="<?php echo esc_attr( Configrator_Settings::OPTION_KEY ); ?>[telnet_pass]" value="<?php echo esc_attr( $s['telnet_pass'] ); ?>" class="small-text">
							<p class="description">پیش‌فرض هوآوی: root / admin</p>
						</td></tr>
					<tr><th>رمز su (اختیاری)</th>
						<td><input type="text" name="<?php echo esc_attr( Configrator_Settings::OPTION_KEY ); ?>[su_pass]" value="<?php echo esc_attr( $s['su_pass'] ); ?>" class="small-text">
							<p class="description">در فریمورهای V3R018 ورود su بدون رمز است؛ فقط برای فریمورهایی که رمز می‌خواهند.</p></td></tr>
					<tr><th>IP این ماشین در شبکه مودم</th>
						<td><input type="text" name="<?php echo esc_attr( Configrator_Settings::OPTION_KEY ); ?>[wp_lan_ip]" value="<?php echo esc_attr( $s['wp_lan_ip'] ); ?>" class="regular-text" placeholder="مثلاً 192.168.100.56">
							<p class="description">برای انتقال فایل کانفیگ با TFTP لازم است. خالی بگذارید تا از SERVER_ADDR تشخیص داده شود؛ در صورت خطا دستی وارد کنید.</p></td></tr>
					<tr><th>پورت TFTP</th>
						<td><input type="number" min="1024" max="65535" name="<?php echo esc_attr( Configrator_Settings::OPTION_KEY ); ?>[tftp_port]" value="<?php echo esc_attr( $s['tftp_port'] ); ?>" class="small-text"></td></tr>
				</table>

				<h2 class="cfg-sec">TR-069 (یارا)</h2>
				<table class="form-table" role="presentation">
					<tr><th>فعال‌سازی CWMP</th>
						<td><label><input type="checkbox" name="<?php echo esc_attr( Configrator_Settings::OPTION_KEY ); ?>[acs_enable]" value="1" <?php checked( $s['acs_enable'], 1 ); ?>> فعال باشد</label></td></tr>
					<tr><th>URL سرور ACS</th>
						<td><input type="text" name="<?php echo esc_attr( Configrator_Settings::OPTION_KEY ); ?>[acs_url]" value="<?php echo esc_attr( $s['acs_url'] ); ?>" class="regular-text"></td></tr>
					<tr><th>کاربر/رمز ACS</th>
						<td>
							<input type="text" name="<?php echo esc_attr( Configrator_Settings::OPTION_KEY ); ?>[acs_user]" value="<?php echo esc_attr( $s['acs_user'] ); ?>" class="small-text">
							<input type="text" name="<?php echo esc_attr( Configrator_Settings::OPTION_KEY ); ?>[acs_pass]" value="<?php echo esc_attr( $s['acs_pass'] ); ?>" class="small-text">
						</td></tr>
					<tr><th>کاربر/رمز Connection Request</th>
						<td>
							<input type="text" name="<?php echo esc_attr( Configrator_Settings::OPTION_KEY ); ?>[cr_user]" value="<?php echo esc_attr( $s['cr_user'] ); ?>" class="small-text">
							<input type="text" name="<?php echo esc_attr( Configrator_Settings::OPTION_KEY ); ?>[cr_pass]" value="<?php echo esc_attr( $s['cr_pass'] ); ?>" class="small-text">
						</td></tr>
					<tr><th>فاصله Inform دوره‌ای (ثانیه)</th>
						<td><input type="number" min="10" max="86400" name="<?php echo esc_attr( Configrator_Settings::OPTION_KEY ); ?>[inform_interval]" value="<?php echo esc_attr( $s['inform_interval'] ); ?>" class="small-text"></td></tr>
				</table>

				<h2 class="cfg-sec">رِسیپی WANها</h2>
				<table class="form-table" role="presentation">
					<tr><th>WAN اینترنت (PPPoE)</th>
						<td>
							<label><input type="checkbox" name="<?php echo esc_attr( Configrator_Settings::OPTION_KEY ); ?>[wan_internet_enable]" value="1" <?php checked( $s['wan_internet_enable'], 1 ); ?>> اعمال شود</label><br>
							VLAN <input type="text" class="small-text" name="<?php echo esc_attr( Configrator_Settings::OPTION_KEY ); ?>[wan_internet_vlan]" value="<?php echo esc_attr( $s['wan_internet_vlan'] ); ?>">
							PRI <input type="text" class="small-text" name="<?php echo esc_attr( Configrator_Settings::OPTION_KEY ); ?>[wan_internet_pri]" value="<?php echo esc_attr( $s['wan_internet_pri'] ); ?>">
							اتصال به <input type="text" class="regular-text" name="<?php echo esc_attr( Configrator_Settings::OPTION_KEY ); ?>[wan_internet_bind]" value="<?php echo esc_attr( $s['wan_internet_bind'] ); ?>"><br>
							کاربر PPP <input type="text" class="regular-text" name="<?php echo esc_attr( Configrator_Settings::OPTION_KEY ); ?>[wan_internet_ppp_user]" value="<?php echo esc_attr( $s['wan_internet_ppp_user'] ); ?>" placeholder="خالی = حفظ مقدار موجود">
							رمز PPP <input type="text" class="regular-text" name="<?php echo esc_attr( Configrator_Settings::OPTION_KEY ); ?>[wan_internet_ppp_pass]" value="<?php echo esc_attr( $s['wan_internet_ppp_pass'] ); ?>" placeholder="خالی = حفظ مقدار موجود">
						</td></tr>
					<tr><th>WAN صوت (VOIP/DHCP)</th>
						<td>
							<label><input type="checkbox" name="<?php echo esc_attr( Configrator_Settings::OPTION_KEY ); ?>[wan_voip_enable]" value="1" <?php checked( $s['wan_voip_enable'], 1 ); ?>> اعمال شود (در نبودِ آن ساخته می‌شود)</label><br>
							VLAN <input type="text" class="small-text" name="<?php echo esc_attr( Configrator_Settings::OPTION_KEY ); ?>[wan_voip_vlan]" value="<?php echo esc_attr( $s['wan_voip_vlan'] ); ?>">
							PRI <input type="text" class="small-text" name="<?php echo esc_attr( Configrator_Settings::OPTION_KEY ); ?>[wan_voip_pri]" value="<?php echo esc_attr( $s['wan_voip_pri'] ); ?>">
						</td></tr>
					<tr><th>WAN مخصوص TR-069</th>
						<td>
							<label><input type="checkbox" name="<?php echo esc_attr( Configrator_Settings::OPTION_KEY ); ?>[wan_tr069_enable]" value="1" <?php checked( $s['wan_tr069_enable'], 1 ); ?>> اعمال شود (در نبودِ آن ساخته می‌شود)</label><br>
							VLAN <input type="text" class="small-text" name="<?php echo esc_attr( Configrator_Settings::OPTION_KEY ); ?>[wan_tr069_vlan]" value="<?php echo esc_attr( $s['wan_tr069_vlan'] ); ?>">
							PRI <input type="text" class="small-text" name="<?php echo esc_attr( Configrator_Settings::OPTION_KEY ); ?>[wan_tr069_pri]" value="<?php echo esc_attr( $s['wan_tr069_pri'] ); ?>">
							<p class="description">اگر ISP از WAN مجزای TR-069 استفاده می‌کند فعال کنید؛ مدل دقیق VLAN را بعداً مشخص می‌کنید.</p>
						</td></tr>
				</table>

				<h2 class="cfg-sec">وایفای (فقط مودم‌های WiFiدار)</h2>
				<table class="form-table" role="presentation">
					<tr><th>اعمال وایفای رندوم</th>
						<td>
							<label><input type="checkbox" name="<?php echo esc_attr( Configrator_Settings::OPTION_KEY ); ?>[wifi_apply]" value="1" <?php checked( $s['wifi_apply'], 1 ); ?>> در صورت وجود وایفای، SSID و رمز رندوم بسازد</label><br>
							پیشوند SSID <input type="text" class="small-text" name="<?php echo esc_attr( Configrator_Settings::OPTION_KEY ); ?>[wifi_ssid_prefix]" value="<?php echo esc_attr( $s['wifi_ssid_prefix'] ); ?>">
							طول رمز <input type="number" min="8" max="12" class="small-text" name="<?php echo esc_attr( Configrator_Settings::OPTION_KEY ); ?>[wifi_pass_len]" value="<?php echo esc_attr( $s['wifi_pass_len'] ); ?>">
							<p class="description">رمز به‌صورت عددی ساده (برای اتصال راحت مشتری) تولید و برای هر دو باند 2.4 و 5GHz اعمال می‌شود. در نهایت رمزها در گزارش عملیات نمایش داده می‌شوند.</p>
						</td></tr>
				</table>

				<h2 class="cfg-sec">دسترسی</h2>
				<table class="form-table" role="presentation">
					<tr><th>حداقل قابلیت کاربران برای صفحه ابزار</th>
						<td>
							<select name="<?php echo esc_attr( Configrator_Settings::OPTION_KEY ); ?>[allow_tool_users]">
								<option value="read" <?php selected( $s['allow_tool_users'], 'read' ); ?>>هر کاربر واردشده</option>
								<option value="manage_options" <?php selected( $s['allow_tool_users'], 'manage_options' ); ?>>فقط مدیران</option>
							</select>
						</td></tr>
				</table>

				<?php submit_button( 'ذخیره تنظیمات' ); ?>
			</form>
		</div>
		<?php
	}
}
