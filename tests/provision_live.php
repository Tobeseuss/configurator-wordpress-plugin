<?php
/**
 * تست زنده کامل جریان پروویژن پلاگین روی مودم واقعی.
 * اجرا: php tests/provision_live.php
 *
 * توجه: مودم ریبوت می‌شود و تنظیمات رِسیپی روی آن اعمال می‌شود (مودم آزمایشی).
 */

error_reporting( E_ALL );
ini_set( 'display_errors', '1' );
define( 'ABSPATH', __DIR__ . '/' );

function wp_generate_password( $len = 12, $special = true, $extra = false ) {
	$chars = 'abcdefghjkmnpqrstuvwxyz23456789';
	$out   = '';
	for ( $i = 0; $i < $len; $i++ ) {
		$out .= $chars[ random_int( 0, strlen( $chars ) - 1 ) ];
	}
	return $out;
}
function wp_strip_all_tags( $s ) { return trim( preg_replace( '/\s+/', ' ', strip_tags( (string) $s ) ) ); }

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
			'acs_enable'  => 0, 'acs_url' => 'http://yaraacs.tci.ir:7547', 'acs_user' => 'yaraacs',
			'acs_pass'    => '', 'cr_user' => 'yaraacs', 'cr_pass' => '', 'inform_interval' => 30,
			'wan_internet_enable' => 1, 'wan_internet_vlan' => '800', 'wan_internet_pri' => '0',
			'wan_internet_bind'   => 'LAN1,LAN2', 'wan_internet_ppp_user' => '', 'wan_internet_ppp_pass' => '',
			'wan_voip_enable' => 1, 'wan_voip_vlan' => '700', 'wan_voip_pri' => '5',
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

$host   = '192.168.100.1';
$s      = Configrator_Settings::all();
$recipe = $s; // کلیدهای رِسیپی همنام‌اند.

echo "=== 1) detect ===\n";
$driver = new Configrator_Driver_HG8120C( $host, array(
	'telnet_user' => $s['telnet_user'], 'telnet_pass' => $s['telnet_pass'], 'su_pass' => $s['su_pass'],
	'wp_ip' => $s['wp_lan_ip'], 'tftp_port' => (int) $s['tftp_port'], 'tmp_dir' => $GLOBALS['harness_tmp'],
) );
$info = $driver->detect();
echo "  model={$info['model']} hw={$info['hw']} sw={$info['sw']}\n";

echo "\n=== 2) provision_prepare (pull/backup/edit/stage) ===\n";
$t0  = microtime( true );
$pre = $driver->provision_prepare( $recipe );
echo '  duration: ' . round( microtime( true ) - $t0, 1 ) . "s\n";
foreach ( $pre['steps'] as $st ) { echo "  step: {$st}\n"; }
echo '  backup: ' . $pre['backup'] . "\n";
echo "  TR-069 قبل از فلش: " . json_encode( $pre['pre_tr069'], JSON_UNESCAPED_SLASHES ) . "\n";
foreach ( $pre['pre_wans'] as $w ) {
	echo "  WAN inst={$w['instance']} type={$w['type']} svc={$w['service']} vlan={$w['vlan']} pri={$w['pri']}\n";
}

echo "\n=== 3) provision_flash (reboot) ===\n";
$fl = $driver->provision_flash();
echo '  ' . ( $fl['ok'] ? 'OK — ' . $fl['message'] : 'FAILED: ' . $fl['message'] ) . "\n";
if ( ! $fl['ok'] ) { exit( 1 ); }

echo "\n=== 4) waiting for modem to come back ===\n";
$back = false;
for ( $i = 10; $i <= 240; $i += 8 ) {
	sleep( 8 );
	if ( @fsockopen( $host, 23, $en, $es, 2 ) ) {
		$back = true;
		echo "  modem telnet is up after ~{$i}s\n";
		break;
	}
	echo "  ...waiting ({$i}s)\n";
}
if ( ! $back ) { echo "  FAILED: modem did not come back in 240s\n"; exit( 1 ); }
sleep( 15 ); // فرصت تکمیل بوت.

echo "\n=== 5) provision_verify ===\n";
$ver = $driver->provision_verify( $recipe );
if ( ! empty( $ver['partial'] ) ) {
	echo "  PARTIAL: {$ver['message']}\n";
	exit( 0 );
}
echo '  ok=' . var_export( $ver['ok'], true ) . ' url_ok=' . var_export( $ver['url_ok'], true ) . "\n";
echo '  TR-069: ' . json_encode( $ver['tr069'], JSON_UNESCAPED_SLASHES ) . "\n";
foreach ( $ver['wans'] as $w ) {
	echo "  WAN inst={$w['instance']} type={$w['type']} svc={$w['service']} vlan={$w['vlan']} enable={$w['enable']}\n";
}
echo '  wifi present: ' . var_export( $ver['wifi'], true ) . "\n";
echo "\n=== DONE ===\n";
