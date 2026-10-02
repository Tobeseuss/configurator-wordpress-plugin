<?php
/**
 * هارنس تست مستقل (بدون وردپرس) — اجرا: php tests/harness.php
 * شامل: تست موتور XML روی کانفیگ واقعی + تست تلنت با مودم واقعی.
 */

error_reporting( E_ALL );
ini_set( 'display_errors', '1' );
define( 'ABSPATH', __DIR__ . '/' );

/* ---------- استاب‌های وردپرس ---------- */
function wp_generate_password( $len = 12, $special = true, $extra = false ) {
	$chars = 'abcdefghjkmnpqrstuvwxyz23456789';
	$out   = '';
	for ( $i = 0; $i < $len; $i++ ) {
		$out .= $chars[ random_int( 0, strlen( $chars ) - 1 ) ];
	}
	return $out;
}
function wp_strip_all_tags( $s ) {
	return trim( preg_replace( '/\s+/', ' ', strip_tags( (string) $s ) ) );
}
$GLOBALS['harness_tmp'] = sys_get_temp_dir() . '/configrator-harness';
@mkdir( $GLOBALS['harness_tmp'], 0777, true );
@mkdir( $GLOBALS['harness_tmp'] . '/backups', 0777, true );

class Configrator_Plugin {
	public static function ensure_storage_dirs() { return $GLOBALS['harness_tmp']; }
	public static function storage_path( $sub ) { return $GLOBALS['harness_tmp'] . '/' . ltrim( $sub, '/' ); }
	public static function log( $m ) { echo "  [log] {$m}\n"; }
}

class Configrator_Settings {
	public static function all() {
		return array(
			'telnet_user' => 'root', 'telnet_pass' => 'admin', 'su_pass' => '',
			'wp_lan_ip'   => '192.168.100.56', 'tftp_port' => 1069,
			'acs_enable'  => 1, 'acs_url' => 'http://yaraacs.tci.ir:7547', 'acs_user' => 'yaraacs',
			'acs_pass'    => '', 'cr_user' => 'yaraacs', 'cr_pass' => '', 'inform_interval' => 30,
			'wan_internet_enable' => 1, 'wan_internet_vlan' => '800', 'wan_internet_pri' => '0',
			'wan_internet_bind'   => 'LAN1,LAN2', 'wan_internet_ppp_user' => '', 'wan_internet_ppp_pass' => '',
			'wan_voip_enable' => 0, 'wan_voip_vlan' => '700', 'wan_voip_pri' => '5',
			'wan_tr069_enable' => 0, 'wan_tr069_vlan' => '300', 'wan_tr069_pri' => '0',
			'wifi_apply' => 1, 'wifi_ssid_prefix' => 'WiFi', 'wifi_pass_len' => 8,
		);
	}
	public static function get( $k ) { return self::all()[ $k ] ?? null; }
}

require __DIR__ . '/../configrator/includes/class-cfg-telnet.php';
require __DIR__ . '/../configrator/includes/class-cfg-tftp.php';
require __DIR__ . '/../configrator/includes/class-cfg-xmlmod.php';
require __DIR__ . '/../configrator/includes/class-cfg-driver.php';
require __DIR__ . '/../configrator/includes/class-cfg-driver-hg8120c.php';

$PASSED = 0;
$FAILED = 0;
function check( $cond, $label ) {
	global $PASSED, $FAILED;
	if ( $cond ) {
		$PASSED++;
		echo "  [PASS] {$label}\n";
	} else {
		$FAILED++;
		echo "  [FAIL] {$label}\n";
	}
}

$REAL_XML = gzdecode( file_get_contents( __DIR__ . '/../research/pulled_hw_ctree_orig.xml.gz' ) );

/* ================================================================
 * تست ۱: بارگذاری و ذخیره بدون تغییر — باید ساختار دست‌نخورده بماند
 * ================================================================ */
echo "\n=== Test 1: load/save round-trip ===\n";
$mod = new Configrator_XmlMod();
$mod->load( $REAL_XML );
$saved = $mod->save();
$mod2  = new Configrator_XmlMod();
$mod2->load( $saved );
check( false === strpos( $saved, '<?xml' ), 'بدون اعلان XML (مطابق فایل اصلی)' );
check( strlen( $saved ) > 100000, 'خروجی کامل است (' . strlen( $saved ) . ' بایت)' );
$orig_tr = ( new Configrator_XmlMod() )->load( $REAL_XML )->get_management_server();
check( 'http://yaraacs.tci.ir:7547' === $orig_tr['URL'], 'خواندن URL فعلی از کانفیگ واقعی' );
check( '0' === $orig_tr['EnableCWMP'], 'EnableCWMP فعلی 0 است' );
check( 2 === count( $mod2->list_wans() ), '۲ WAN موجود شناسایی شد' );
check( false === $mod2->has_wifi(), 'HG8120C وایفای ندارد (تشخیص درست)' );

/* ================================================================
 * تست ۲: TR-069 + رِسیپی WAN (update + create)
 * ================================================================ */
echo "\n=== Test 2: TR-069 + WAN recipe ===\n";
$mod = new Configrator_XmlMod();
$mod->load( $REAL_XML );
$mod->set_management_server( array(
	'enable' => true, 'url' => 'http://yaraacs.tci.ir:7547', 'user' => 'yaraacs',
	'pass' => '', 'cr_user' => 'yaraacs', 'cr_pass' => '', 'interval' => 30,
) );
$mod->apply_wan_recipe( array(
	array( 'service' => 'INTERNET', 'type' => 'ppp', 'vlan' => '800', 'pri' => '0', 'bind' => 'LAN1,LAN2', 'ppp_user' => '', 'ppp_pass' => '', 'nat' => 1, 'enabled' => 1 ),
	array( 'service' => 'TR069', 'type' => 'ip', 'addressing' => 'DHCP', 'vlan' => '300', 'pri' => '0', 'bind' => '', 'nat' => 0, 'enabled' => 1 ),
) );
$out2 = $mod->save();
// اعتبارسنجی: بازخوانی خروجی.
$chk = new Configrator_XmlMod();
$chk->load( $out2 );
$tr = $chk->get_management_server();
check( '1' === $tr['EnableCWMP'], 'EnableCWMP=1 شد' );
check( 'http://yaraacs.tci.ir:7547' === $tr['URL'], 'URL حفظ شد' );
check( 3 === count( $chk->list_wans() ), 'WAN جدید TR069 ساخته شد (۳ WAN)' );
$tr_wan = null;
foreach ( $chk->list_wans() as $w ) {
	if ( 'TR069' === $w['service'] ) { $tr_wan = $w; }
}
check( null !== $tr_wan && '300' === $tr_wan['vlan'] && 'IP' === $tr_wan['type'], 'WAN TR069 با VLAN 300 و نوع IP' );
$dom = new DOMDocument();
$dom->loadXML( $out2 );
$tr_inst = null;
foreach ( $dom->getElementsByTagName( 'WANIPConnectionInstance' ) as $i ) {
	if ( 'TR069' === $i->getAttribute( 'X_HW_SERVICELIST' ) ) { $tr_inst = $i; }
}
check( null !== $tr_inst && '1' === $tr_inst->getAttribute( 'X_HW_TR069FLAG' ), 'X_HW_TR069FLAG=1 روی WAN جدید' );
check( '3' === $tr_inst->getAttribute( 'X_HW_MacId' ), 'MacId یکتای جدید (3)' );
$cdev_inst = $tr_inst->parentNode->parentNode;      // WANConnectionDeviceInstance
$container = $cdev_inst->parentNode;                 // WANConnectionDevice
check( '1' === $cdev_inst->getAttribute( 'WANIPConnectionNumberOfEntries' ), 'شمارنده IP روی instance جدید = 1' );
check( '3' === $container->getAttribute( 'NumberOfInstances' ), 'NumberOfInstances کانتینر = 3' );
$wdi = $dom->getElementsByTagName( 'WANDeviceInstance' )->item( 0 );
check( '3' === $wdi->getAttribute( 'WANConnectionNumberOfEntries' ), 'WANConnectionNumberOfEntries = 3' );
$internet = null;
foreach ( $dom->getElementsByTagName( 'WANPPPConnectionInstance' ) as $i ) {
	if ( false !== strpos( strtoupper( $i->getAttribute( 'X_HW_SERVICELIST' ) ), 'INTERNET' ) ) { $internet = $i; }
}
check( null !== $internet && '1' === $internet->getAttribute( 'Enable' ) && '800' === $internet->getAttribute( 'X_HW_VLAN' ), 'WAN اینترنت به‌روز شد (VLAN 800، Enable=1)' );
check( false !== strpos( $internet->getAttribute( 'Username' ), '@tct7' ), 'رمز/یوزر PPP موجود دست نخورد (خالی بود)' );

/* ================================================================
 * تست ۳: gzip راند‌تریپ + gzip قابل خواندن توسط zcat مودم
 * ================================================================ */
echo "\n=== Test 3: gzip round-trip ===\n";
$gz = gzencode( $out2 );
$rt = gzdecode( $gz );
check( $rt === $out2, 'gzencode/gzdecode راند‌تریپ کامل' );
file_put_contents( sys_get_temp_dir() . '/cfg_roundtrip.xml.gz', $gz );
check( strlen( $gz ) > 10000, 'اندازه gzip منطقی: ' . strlen( $gz ) . ' بایت' );

/* ================================================================
 * تست ۴: WiFi روی درخت تزریق‌شده (شبیه‌سازی مودم WiFiدار)
 * ================================================================ */
echo "\n=== Test 4: WiFi path (synthetic) ===\n";
$dom4 = new DOMDocument();
$dom4->loadXML( $REAL_XML );
$lan = $dom4->getElementsByTagName( 'LANDeviceInstance' )->item( 0 );
$wlan = $dom4->createElement( 'WLANConfiguration' );
$wlan->setAttribute( 'NumberOfInstances', '2' );
foreach ( array( '1' => '2.4GHz', '5' => '5GHz' ) as $iid => $band ) {
	$wi = $dom4->createElement( 'WLANConfigurationInstance' );
	$wi->setAttribute( 'InstanceID', $iid );
	$wi->setAttribute( 'Enable', '1' );
	$wi->setAttribute( 'SSID', 'HUAWEI-' . $band );
	$wi->setAttribute( 'BeaconType', 'Basic' );
	$wi->setAttribute( 'KeyPassphrase', '' );
	$psk = $dom4->createElement( 'PreSharedKey' );
	$psk->setAttribute( 'NumberOfInstances', '1' );
	$pi = $dom4->createElement( 'PreSharedKeyInstance' );
	$pi->setAttribute( 'InstanceID', '1' );
	$pi->setAttribute( 'PreSharedKey', 'oldpassword123' );
	$psk->appendChild( $pi );
	$wi->appendChild( $psk );
	$wlan->appendChild( $wi );
}
$lan->appendChild( $wlan );
$mod4 = new Configrator_XmlMod();
$mod4->load( $dom4->saveXML() );
check( $mod4->has_wifi(), 'تشخیص وایفای روی درخت تزریقی' );
$cred1 = Configrator_XmlMod::generate_wifi_credentials( 'WiFi', 8 );
$cred2 = Configrator_XmlMod::generate_wifi_credentials( 'WiFi', 8 );
$n = $mod4->apply_wifi( array( $cred1, $cred2 ) );
check( 2 === $n, '۲ باند وایفای اعمال شد' );
check( 8 === strlen( $cred1['pass'] ) && ctype_digit( $cred1['pass'] ), 'رمز عددی ۸ رقمی: ' . $cred1['pass'] );
check( preg_match( '/^WiFi-[A-Z0-9]{4}$/', $cred1['ssid'] ) === 1, 'SSID رندوم: ' . $cred1['ssid'] );
check( $cred1['ssid'] !== $cred2['ssid'], 'SSID دو باند متفاوت است' );
$out4 = $mod4->save();
$dom4b = new DOMDocument();
$dom4b->loadXML( $out4 );
$ssids = array();
$psks = array();
foreach ( $dom4b->getElementsByTagName( 'WLANConfigurationInstance' ) as $wi ) {
	$ssids[] = $wi->getAttribute( 'SSID' );
	foreach ( $wi->getElementsByTagName( 'PreSharedKeyInstance' ) as $p ) { $psks[] = $p->getAttribute( 'PreSharedKey' ); }
}
check( in_array( $cred1['ssid'], $ssids, true ) && in_array( $cred2['ssid'], $ssids, true ), 'SSIDها در خروجی ثبت شدند' );
check( in_array( $cred1['pass'], $psks, true ) && in_array( $cred2['pass'], $psks, true ), 'رمزهای WPA در PreSharedKey ثبت شدند' );

/* ================================================================
 * تست ۵: تشخیص زنده مودم از طریق تلنت (PHP client واقعی)
 * ================================================================ */
echo "\n=== Test 5: live telnet detect (real modem) ===\n";
try {
	$driver = new Configrator_Driver_HG8120C( '192.168.100.1', array(
		'telnet_user' => 'root', 'telnet_pass' => 'admin', 'su_pass' => '',
		'wp_ip' => '192.168.100.56', 'tftp_port' => 1069,
	) );
	$info = $driver->detect();
	check( 'HG8120C' === $info['model'], 'مدل تشخیص داده شد: ' . $info['model'] );
	check( '' !== $info['sw'], 'فریمور: ' . $info['sw'] );
	echo "      model={$info['model']} hw={$info['hw']} sw={$info['sw']}\n";
} catch ( RuntimeException $e ) {
	check( false, 'detect زنده: ' . $e->getMessage() );
}

echo "\n================ RESULT: {$PASSED} passed, {$FAILED} failed ================\n";
exit( $FAILED > 0 ? 1 : 0 );
