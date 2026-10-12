<?php
/**
 * e2e v0.16.1 — «تنظیمات پیش‌فرض یارا بدون voice» + گارد ضد-اعمال-مجدد (سمت پلاگین).
 *
 * اجرا: tools/wp-cli.phar --path=/home/z/my-project/wordpress eval-file scripts/e2e_v0161.php
 * (نیاز به `-d memory_limit=1024M`)
 *
 * پوشش:
 *  1) Configrator_Yara::values_for_group('voice'|'lan'|'time'|'system') = خالی
 *  2) مهاجرت v0.16.1 روی نصب موجود: بقایای voice/lan/time/system از پروفایل یارا حذف می‌شود
 *  3) idempotency: اجرای دوباره مهاجرت تغییری ایجاد نمی‌کند
 *  4) ویرایش مدیر (مثلاً proxy در یارا) پس از ensure/purge بازنویسی نمی‌شود چون کلید حذف می‌شود
 *  5) مسیر بازنشانی (reset-default): داده تازه + wifi.apply برای مدل WiFiدار + پالایش
 *  6) recipe_from_profile با پروفایل یارای پالایش‌شده: بدون voice
 */

define( 'ABSPATH', '/home/z/my-project/wordpress/' );
$_SERVER['HTTP_HOST'] = 'localhost:8080';
require '/home/z/my-project/wordpress/wp-load.php';

$P = 0; $F = 0;
function check( $cond, $msg ) {
    global $P, $F;
    echo "  [" . ( $cond ? "PASS" : "FAIL" ) . "] {$msg}\n";
    if ( $cond ) { $P++; } else { $F++; }
}

echo "=== 1) values_for_group: voice/lan/time/system خالی (دستور مالک) ===\n";
$schema = array( 'groups' => array(
    array( 'id' => 'voice', 'fields' => array( array( 'id' => 'enable' ), array( 'id' => 'proxy' ) ) ),
    array( 'id' => 'lan', 'fields' => array( array( 'id' => 'lan_ip' ) ) ),
    array( 'id' => 'time', 'fields' => array( array( 'id' => 'enable' ) ) ),
    array( 'id' => 'system', 'fields' => array( array( 'id' => 'sip_enable' ) ) ),
) );
foreach ( $schema['groups'] as $g ) {
    check( Configrator_Yara::values_for_group( $g ) === array(),
        "values_for_group('{$g['id']}') = خالی" );
}

echo "=== 2) purge_non_core_groups ===\n";
$dirty = array(
    'tr069.url' => 'http://yaraacs.tci.ir:7547', 'tr069.enable' => '1',
    'wan_internet.enable' => '1', 'wan_internet.vlan' => '800',
    'wan_voip.enable' => '1', 'wan_voip.vlan' => '700',
    'voice.enable' => '1', 'voice.proxy' => '10.123.101.84', 'voice.line2_enable' => '0',
    'lan.lan_ip' => '192.168.100.1', 'time.enable' => '0', 'system.sip_enable' => '1',
    'wifi.apply' => '1',
);
$clean = Configrator_Yara::purge_non_core_groups( $dirty );
check( ! isset( $clean['voice.enable'] ) && ! isset( $clean['voice.proxy'] ) && ! isset( $clean['voice.line2_enable'] ),
    'purge: کلیدهای voice حذف شدند' );
check( ! isset( $clean['lan.lan_ip'] ) && ! isset( $clean['time.enable'] ) && ! isset( $clean['system.sip_enable'] ),
    'purge: lan/time/system حذف شدند' );
check( isset( $clean['tr069.url'] ) && isset( $clean['wan_internet.vlan'] ) && isset( $clean['wan_voip.vlan'] ) && isset( $clean['wifi.apply'] ),
    'purge: tr069/wan_*/wifi دست‌نخورده' );

echo "=== 3) مهاجرت v0.16.1 روی نصب موجود (سندباکس = دادهٔ 0.16.0) ===\n";
$n = 0;
foreach ( Configrator_DB::get_models() as $mm ) {
    $yara = null;
    foreach ( Configrator_DB::get_profiles( (int) $mm['id'] ) as $p ) {
        if ( 1 === (int) $p['is_default'] && false !== strpos( $p['name'], 'یارا' ) ) { $yara = $p; break; }
    }
    if ( ! $yara ) { continue; }
    $before = json_decode( $yara['data_json'], true );
    $had_voice = count( array_filter( array_keys( $before ), function ( $k ) { return 0 === strpos( $k, 'voice.' ); } ) );
    Configrator_Yara::ensure_default_profile( (int) $mm['id'] );
    $after = null;
    foreach ( Configrator_DB::get_profiles( (int) $mm['id'] ) as $p ) {
        if ( 1 === (int) $p['is_default'] && false !== strpos( $p['name'], 'یارا' ) ) { $after = json_decode( $p['data_json'], true ); break; }
    }
    $voice_after = count( array_filter( array_keys( $after ), function ( $k ) { return 0 === strpos( $k, 'voice.' ); } ) );
    check( 0 === $voice_after, "{$mm['base_model']}: پروفایل یارا بدون voice است (قبلاً {$had_voice} کلید voice)" );
    check( ( $after['tr069.url'] ?? '' ) === 'http://yaraacs.tci.ir:7547', "{$mm['base_model']}: TR-069 یارا حفظ شده" );
    $n++;
}
check( $n >= 5, "مهاجرت برای {$n} مدل اجرا شد (5 مدل)" );

echo "=== 4) idempotency: اجرای دوباره ===\n";
Configrator_Discovery::migrate_v017_yara_purge();
Configrator_Discovery::migrate_v017_yara_purge();
$still = null;
foreach ( Configrator_DB::get_profiles( (int) Configrator_DB::get_model_by_base( 'HG8120C' )['id'] ) as $p ) {
    if ( 1 === (int) $p['is_default'] ) { $still = json_decode( $p['data_json'], true ); break; }
}
check( 0 === count( array_filter( array_keys( $still ), function ( $k ) { return 0 === strpos( $k, 'voice.' ); } ) ),
    'بعد از دو اجرای دیگر: همچنان بدون voice' );
check( ( $still['wan_internet.ppp_user'] ?? '' ) === 'yaraacs@acs', 'WAN اینترنت یارا دست‌نخورده' );

echo "=== 5) بازنشانی به یارا (reset-default): تازه + پالایش + wifi.apply ===\n";
$m5 = Configrator_DB::get_model_by_base( 'HG8245H' ); // مدل WiFiدار
$schema5 = json_decode( $m5['schema_json'], true );
$data5 = Configrator_Yara::profile_data_for_schema( $schema5 );
$data5 += array( 'wifi.apply' => '1', 'wifi.ssid_prefix' => 'WiFi', 'wifi.pass_len' => '8' );
$data5 = Configrator_Yara::purge_non_core_groups( $data5 );
check( ! count( array_filter( array_keys( $data5 ), function ( $k ) { $gid = substr( $k, 0, strpos( $k, '.' ) ?: strlen( $k ) ); return in_array( $gid, array( 'voice', 'lan', 'time', 'system' ), true ); } ) ),
    'بازنشانی: دادهٔ تازه بدون غیر-هسته‌ای‌ها' );
check( ( $data5['wifi.apply'] ?? '' ) === '1', 'بازنشانی: مدل WiFiدار wifi.apply=1 دارد' );

echo "=== 6) recipe_from_profile با یارای پالایش‌شده ===\n";
$m = Configrator_DB::get_model_by_base( 'HG8120C' );
$prof = null;
foreach ( Configrator_DB::get_profiles( (int) $m['id'] ) as $p ) { if ( 1 === (int) $p['is_default'] ) { $prof = $p; break; } }
$recipe = Configrator_DB::recipe_from_profile( $m, $prof );
check( ! isset( $recipe['voice'] ), 'رِسیپی یارا: بدون voice' );
check( ( $recipe['acs_url'] ?? '' ) === 'http://yaraacs.tci.ir:7547', 'رِسیپی یارا: ACS=yaraacs' );
check( 2 === count( $recipe['wans'] ?? array() ), 'رِسیپی یارا: دو WAN' );

echo "\n================ E2E v0.16.1: {$P} passed, {$F} failed ================\n";
exit( $F ? 1 : 0 );
