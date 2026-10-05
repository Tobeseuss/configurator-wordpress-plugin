<?php
/**
 * تست زنده خط لوله ایمنی: بکاپ فریمور + باندل zip + بازگردانی کانفیگ.
 * اجرا: php tests/safety_live.php  (مودم ریبوت می‌شود)
 */

error_reporting( E_ALL );
ini_set( 'display_errors', '1' );
define( 'ABSPATH', __DIR__ . '/' );
define( 'CONFIGRATOR_VERSION', '0.3.0' );
if ( ! defined( 'HOUR_IN_SECONDS' ) ) { define( 'HOUR_IN_SECONDS', 3600 ); }

function wp_generate_password( $len = 12, $special = true, $extra = false ) {
	$chars = 'abcdefghjkmnpqrstuvwxyz23456789';
	$out   = '';
	for ( $i = 0; $i < $len; $i++ ) { $out .= $chars[ random_int( 0, strlen( $chars ) - 1 ) ]; }
	return $out;
}
function wp_strip_all_tags( $s ) { return trim( preg_replace( '/\s+/', ' ', strip_tags( (string) $s ) ) ); }
function wp_mkdir_p( $d ) { return is_dir( $d ) || mkdir( $d, 0777, true ); }
function wp_json_encode( $d, $f = 0 ) { return json_encode( $d, $f ); }
function current_time( $t ) { return gmdate( 'Y-m-d H:i:s' ); }

$GLOBALS['harness_tmp'] = sys_get_temp_dir() . '/configrator-safety';
@mkdir( $GLOBALS['harness_tmp'], 0777, true );
@mkdir( $GLOBALS['harness_tmp'] . '/backups', 0777, true );
@mkdir( $GLOBALS['harness_tmp'] . '/firmware', 0777, true );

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
			'backup_retention_hours' => 72,
		);
	}
	public static function get( $k ) { return self::all()[ $k ] ?? null; }
}

require __DIR__ . '/../configrator/includes/class-cfg-telnet.php';
require __DIR__ . '/../configrator/includes/class-cfg-tftp.php';
require __DIR__ . '/../configrator/includes/class-cfg-xmlmod.php';
require __DIR__ . '/../configrator/includes/class-cfg-backup.php';
require __DIR__ . '/../configrator/includes/class-cfg-driver.php';
require __DIR__ . '/../configrator/includes/class-cfg-driver-hg8120c.php';

$host = '192.168.100.1';
$PASSED = 0; $FAILED = 0;
function check( $cond, $label ) {
	global $PASSED, $FAILED;
	if ( $cond ) { $PASSED++; echo "  [PASS] {$label}\n"; }
	else { $FAILED++; echo "  [FAIL] {$label}\n"; }
}

echo "=== 1) detect + prepare (noop recipe, fw backup ON) ===\n";
$driver = new Configrator_Driver_HG8120C( $host, array(
	'telnet_user' => 'root', 'telnet_pass' => 'admin', 'su_pass' => '',
	'wp_ip' => '192.168.100.56', 'tftp_port' => 1069, 'tmp_dir' => $GLOBALS['harness_tmp'],
) );
$t0 = microtime( true );
$pre = $driver->provision_prepare( array(
	'acs_enable' => false, 'acs_url' => '', 'acs_user' => '', 'acs_pass' => '', 'cr_user' => '', 'cr_pass' => '', 'inform_interval' => 0,
	'wan_internet_enable' => false, 'wan_voip_enable' => false, 'wan_tr069_enable' => false,
	'wifi_apply' => false, 'fw_backup_enable' => true,
) );
echo '  prepare duration: ' . round( microtime( true ) - $t0, 1 ) . "s\n";
foreach ( $pre['steps'] as $s ) { echo "  step: {$s}\n"; }
check( ! empty( $pre['config_gz'] ) && is_file( $pre['config_gz'] ), 'کانفیگ gz دریافت شد' );
check( ! empty( $pre['boardinfo'] ) && is_file( $pre['boardinfo'] ), 'boardinfo دریافت شد' );
check( ! empty( $pre['fw'] ) && ! empty( $pre['fw']['fwid'] ), 'آرشیو فریمور: fwid=' . ( $pre['fw']['fwid'] ?? '—' ) . ' skipped=' . var_export( $pre['fw']['skipped'] ?? null, true ) );
check( Configrator_Backup::fw_exists( $pre['fw']['fwid'] ?? '' ), 'آرشیو فریمور روی دیسک موجود است' );

echo "\n=== 2) bundle ===\n";
$b = Configrator_Backup::create_bundle( array(
	'host' => $host, 'model' => 'HG8120C', 'sw' => 'V3R018C10S100', 'op' => 'test',
	'config_xml' => $pre['config_xml'], 'config_gz_path' => $pre['config_gz'],
	'boardinfo_path' => $pre['boardinfo'], 'deviceinfo_txt' => $pre['deviceinfo'],
) );
check( is_file( $b['path'] ) && filesize( $b['path'] ) > 1000, 'باندل zip ساخته شد: ' . basename( $b['path'] ) . ' (' . number_format( filesize( $b['path'] ) ) . ' بایت)' );
$list = Configrator_Backup::list_bundles();
check( count( $list ) >= 1, 'فهرست باندل‌ها کار می‌کند (' . count( $list ) . ' عدد)' );
check( ! empty( Configrator_Backup::read_meta( $b['id'] ) ), 'خواندن meta از داخل zip' );
$tmp_extract = $GLOBALS['harness_tmp'] . '/extracted.xml.gz';
check( Configrator_Backup::extract_entry( $b['id'], 'hw_ctree.xml.gz', $tmp_extract ), 'استخراج hw_ctree.xml.gz از باندل' );
$xml_check = gzdecode( file_get_contents( $tmp_extract ) );
check( false !== strpos( $xml_check, '<InternetGatewayDevice' ), 'کانفیگ استخراج‌شده معتبر است' );

echo "\n=== 3) restore same config + reboot ===\n";
$steps = array();
$driver->restore_config( $tmp_extract, $steps );
foreach ( $steps as $s ) { echo "  step: {$s}\n"; }
$fl = $driver->provision_flash();
check( ! empty( $fl['ok'] ), 'ریبوت ارسال شد' );
echo "  waiting for modem...\n";
$back = false;
for ( $i = 10; $i <= 240; $i += 8 ) {
	sleep( 8 );
	if ( @fsockopen( $host, 23, $en, $es, 2 ) ) { $back = true; echo "  modem up after ~{$i}s\n"; break; }
}
check( $back, 'مودم برگشت' );
sleep( 20 );
$xml_after = null;
try { $xml_after = $driver->read_config_xml(); } catch ( RuntimeException $e ) { echo '  read retry: ' . $e->getMessage() . "\n"; sleep( 15 ); try { $xml_after = $driver->read_config_xml(); } catch ( RuntimeException $e2 ) { echo '  ' . $e2->getMessage() . "\n"; } }
check( null !== $xml_after && false !== strpos( $xml_after, '<InternetGatewayDevice' ), 'خواندن کانفیگ پس از بازگردانی' );

echo "\n=== 4) prune ===\n";
$old = Configrator_Backup::dir() . '/bundle-20200101-000000-test.zip';
file_put_contents( $old, 'x' );
touch( $old, time() - 86400 * 7 );
$n = Configrator_Backup::prune( 72 );
check( ! is_file( $old ) && $n >= 1, "پاک‌سازی باندل قدیمی ({$n} حذف شد)" );
$kept = Configrator_Backup::dir() . '/bundle-29990101-000000-keep.zip';
file_put_contents( $kept, 'x' );
Configrator_Backup::prune( 72 );
check( is_file( $kept ), 'باندل تازه حذف نشد' );
@unlink( $kept );

echo "\n================ SAFETY RESULT: {$PASSED} passed, {$FAILED} failed ================\n";
exit( $FAILED > 0 ? 1 : 0 );
