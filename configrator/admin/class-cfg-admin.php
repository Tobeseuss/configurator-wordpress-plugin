<?php
/**
 * پنل مدیریت Configrator: منوی مستقل + صفحات مدل‌ها/پروفایل‌ها/لاگ‌ها/تنظیمات.
 *
 * رابط کاربری صفحات داینامیک با REST و جاوااسکریپت (configrator-admin.js) کار می‌کند.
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
		add_menu_page( 'Configrator', 'Configrator', 'manage_options', 'configrator', array( __CLASS__, 'render_models' ), 'dashicons-networking', 58 );
		add_submenu_page( 'configrator', 'مدل‌های مودم', 'مدل‌های مودم', 'manage_options', 'configrator', array( __CLASS__, 'render_models' ) );
		add_submenu_page( 'configrator', 'پروفایل‌های تنظیمات', 'پروفایل‌های تنظیمات', 'manage_options', 'configrator-profiles', array( __CLASS__, 'render_profiles' ) );
		add_submenu_page( 'configrator', 'لاگ‌های عملیات', 'لاگ‌های عملیات', 'manage_options', 'configrator-logs', array( __CLASS__, 'render_logs' ) );
		add_submenu_page( 'configrator', 'تنظیمات Configrator', 'تنظیمات', 'manage_options', 'configrator-settings', array( __CLASS__, 'render_settings' ) );
	}

	public static function enqueue( $hook ) {
		if ( false === strpos( (string) $hook, 'configrator' ) ) {
			return;
		}
		wp_enqueue_style( 'configrator-admin', CONFIGRATOR_URL . 'assets/css/configrator.css', array(), CONFIGRATOR_VERSION );
		wp_enqueue_script( 'configrator-admin', CONFIGRATOR_URL . 'assets/js/configrator-admin.js', array(), CONFIGRATOR_VERSION, true );
		wp_localize_script( 'configrator-admin', 'ConfigratorAdminCfg', array(
			'rest'  => esc_url_raw( rest_url( 'configrator/v1' ) ),
			'nonce' => wp_create_nonce( 'wp_rest' ),
			'page'  => isset( $_GET['page'] ) ? sanitize_key( $_GET['page'] ) : 'configrator',
		) );
	}

	/**
	 * صفحه مدل‌های مودم: فهرست + تعریف با شناسایی خودکار + مستندات هر مدل.
	 */
	public static function render_models() {
		if ( ! current_user_can( 'manage_options' ) ) {
			return;
		}
		?>
		<div class="wrap cfg-admin" dir="rtl" id="cfg-models-page">
			<h1>مدل‌های مودم</h1>
			<p class="cfg-hint">برای هر مدل مودم، ساختار دسترسی، محل فایل تنظیمات و اسکیمای تنظیماتِ قابل اعمال اینجا ثبت می‌شود. مدل‌ها را می‌توانید با اتصال همان مودم به این سیستم و کلیک «شناسایی خودکار» بسازید.</p>

			<div class="cfg-card">
				<h2 style="margin-top:0">شناسایی خودکار مدل متصل</h2>
				<div class="cfg-row">
					<label>آدرس مودم متصل به این سیستم:</label>
					<input type="text" id="cfg-disc-host" class="cfg-input" value="<?php echo esc_attr( Configrator_Settings::get( 'default_modem_ip' ) ); ?>">
					<button type="button" class="cfg-btn cfg-primary" id="cfg-disc-run">شناسایی خودکار مودم</button>
				</div>
				<div id="cfg-disc-progress" class="cfg-progress cfg-hidden"><div class="cfg-progress-bar"></div></div>
				<div id="cfg-disc-log" class="cfg-log cfg-hidden"></div>
			</div>

			<div id="cfg-disc-result" class="cfg-hidden"></div>

			<h2 style="margin-top:28px">مدل‌های ثبت‌شده</h2>
			<div id="cfg-models-list"><p>در حال بارگذاری…</p></div>
		</div>
		<?php
	}

	/**
	 * صفحه پروفایل‌ها: برای هر مدل چند پروفایل (پیش‌فرض، مرکز ۱، ...) با فرم داینامیک.
	 */
	public static function render_profiles() {
		if ( ! current_user_can( 'manage_options' ) ) {
			return;
		}
		?>
		<div class="wrap cfg-admin" dir="rtl" id="cfg-profiles-page">
			<h1>پروفایل‌های تنظیمات</h1>
			<p class="cfg-hint">برای هر مدل مودم می‌توانید چند پروفایل تعریف کنید (مثلاً «تنظیمات پیش‌فرض»، «مرکز ۱»، «مرکز ۲»). مقادیر پیش‌فرض هر فیلد از خود مودم آمده و در صفحه ابزار، تکنسین پروفایل موردنظر را انتخاب می‌کند.</p>

			<div class="cfg-card">
				<div class="cfg-row">
					<label>مدل مودم:</label>
					<select id="cfg-prof-model" class="cfg-input"></select>
					<button type="button" class="cfg-btn" id="cfg-prof-new">پروفایل جدید</button>
				</div>
				<div class="cfg-row">
					<label>آدرس مودم متصل به این سیستم (برای شناسایی خودکار):</label>
					<input type="text" id="cfg-autodisc-host" class="cfg-input" value="<?php echo esc_attr( Configrator_Settings::get( 'default_modem_ip' ) ); ?>">
				</div>
			</div>

			<div id="cfg-prof-list"></div>
			<div id="cfg-prof-editor" class="cfg-hidden"></div>
		</div>
		<?php
	}

	/**
	 * صفحه لاگ‌ها.
	 */
	public static function render_logs() {
		if ( ! current_user_can( 'manage_options' ) ) {
			return;
		}
		?>
		<div class="wrap cfg-admin" dir="rtl" id="cfg-logs-page">
			<h1>لاگ‌های عملیات</h1>
			<p class="cfg-hint">کل مکالمه تلنت، گام‌ها و خطاهای هر عملیات اینجا ذخیره می‌شود. هنگام بروز مشکل، لاگ عملیات مربوطه را باز کرده و محتوای آن را ارسال کنید. (لاگ‌های قدیمی‌تر از ۳۰ روز خودکار حذف می‌شوند)</p>
			<div class="cfg-row">
				<select id="cfg-log-select" class="cfg-input" style="min-width:340px"></select>
				<button type="button" class="cfg-btn" id="cfg-log-refresh">به‌روزرسانی</button>
			</div>
			<pre id="cfg-log-content" class="cfg-log" style="max-height:520px">لاگی انتخاب نشده است.</pre>
		</div>
		<?php
	}

	/**
	 * صفحه تنظیمات (فرم قبلی).
	 */
	public static function render_settings() {
		if ( ! current_user_can( 'manage_options' ) ) {
			return;
		}
		$s = Configrator_Settings::all();
		?>
		<div class="wrap" dir="rtl">
			<h1>تنظیمات Configrator</h1>
			<p class="cfg-hint">این تنظیمات به‌عنوان مقادیر سراسری/پیش‌فرض استفاده می‌شوند. برای تنظیمات مخصوص هر مرکز، از «پروفایل‌های تنظیمات» استفاده کنید.</p>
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
					<tr><th>حداکثر انتظار برای ریبوت (ثانیه)</th>
						<td><input type="number" min="60" max="600" name="<?php echo esc_attr( Configrator_Settings::OPTION_KEY ); ?>[reboot_timeout]" value="<?php echo esc_attr( $s['reboot_timeout'] ); ?>" class="small-text"></td></tr>
				</table>

				<h2 class="cfg-sec">TR-069 پیش‌فرض (یارا) — وقتی پروفایل انتخاب نشود استفاده می‌شود</h2>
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

				<h2 class="cfg-sec">رِسیپی WAN پیش‌فرض</h2>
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
						</td></tr>
				</table>

				<h2 class="cfg-sec">وایفای پیش‌فرض (فقط مودم‌های WiFiدار)</h2>
				<table class="form-table" role="presentation">
					<tr><th>اعمال وایفای رندوم</th>
						<td>
							<label><input type="checkbox" name="<?php echo esc_attr( Configrator_Settings::OPTION_KEY ); ?>[wifi_apply]" value="1" <?php checked( $s['wifi_apply'], 1 ); ?>> در صورت وجود وایفای، SSID و رمز رندوم بسازد</label><br>
							پیشوند SSID <input type="text" class="small-text" name="<?php echo esc_attr( Configrator_Settings::OPTION_KEY ); ?>[wifi_ssid_prefix]" value="<?php echo esc_attr( $s['wifi_ssid_prefix'] ); ?>">
							طول رمز <input type="number" min="8" max="12" class="small-text" name="<?php echo esc_attr( Configrator_Settings::OPTION_KEY ); ?>[wifi_pass_len]" value="<?php echo esc_attr( $s['wifi_pass_len'] ); ?>">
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
