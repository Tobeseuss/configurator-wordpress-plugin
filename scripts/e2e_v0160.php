<?php
/**
 * e2e v0.16.0 — dual-POTS (TEL2): schema voice_ports, seeds, migration,
 * Yara defaults, XmlMod second-line apply, recipe mapping — against the
 * sandbox WordPress install.
 */
define('ABSPATH', '/home/z/my-project/wordpress/');
$_SERVER['HTTP_HOST'] = 'localhost:8080';
require '/home/z/my-project/wordpress/wp-load.php';

$P = 0; $F = 0;
function check($cond, $label) {
    global $P, $F;
    echo "  [" . ($cond ? "PASS" : "FAIL") . "] {$label}\n";
    if ($cond) { $P++; } else { $F++; }
}

function voice_group_of($schema_json) {
    $schema = json_decode((string)$schema_json, true);
    foreach (($schema['groups'] ?? array()) as $g) {
        if (($g['id'] ?? '') === 'voice') { return $g; }
    }
    return null;
}

echo "=== 1) static_groups: default 1 port vs dual-port (voice_ports=2) ===\n";
$g1 = null; $g2 = null;
foreach (Configrator_Discovery::static_groups() as $g) { if ($g['id'] === 'voice') $g1 = $g; }
foreach (Configrator_Discovery::static_groups(2) as $g) { if ($g['id'] === 'voice') $g2 = $g; }
check($g1 && $g2, 'static_groups() قابل فراخوانی با و بدون پارامتر');
$ids1 = array_map(function($f){ return $f['id']; }, $g1['fields']);
$ids2 = array_map(function($f){ return $f['id']; }, $g2['fields']);
check(!in_array('line2_enable', $ids1, true), 'گروه پیش‌فرض (تک‌پورت) فیلد line2 ندارد');
check(count(array_intersect(array('line2_enable','phone_number2','auth_user2','auth_pass2','uri2','caller_id2','call_waiting2','hotline_enable2','hotline_number2'), $ids2)) === 9,
    'گروه دوپورت هر ۹ فیلد TEL2 را دارد');
check(count($ids2) === count($ids1) + 9, 'دوپورت = تک‌پورت + ۹ فیلد (' . count($ids1) . ' → ' . count($ids2) . ')');
check(isset($g2['map']['line2_enable']) && $g2['map']['line2_enable'] === 'line2_enable', 'map: line2_enable → کلید رِسیپی');
check(($g2['field_types']['line2_enable'] ?? '') === 'bool' && ($g2['field_types']['caller_id2'] ?? '') === 'bool', 'field_types بولی‌های خط ۲');

echo "=== 2) seeds: dual-port models get TEL2 fields, single-port don't ===\n";
Configrator_Discovery::seed_default_models();  // fresh install path + migrations
$dual_expected = array('ZG1200-E1' => true, 'HG8245H' => true, 'HG8120C' => false, 'NZT-8120C' => false, 'HG8585L' => false);
foreach (Configrator_DB::get_models() as $m) {
    $base = $m['base_model'];
    if (!array_key_exists($base, $dual_expected)) { continue; }
    $vg = voice_group_of($m['schema_json']);
    $has2 = isset($vg['map']['line2_enable']);
    if ($dual_expected[$base]) {
        check($has2, "{$base}: اسکیمای ذخیره‌شده فیلدهای TEL2 دارد");
    } else {
        check(!$has2, "{$base}: اسکیما تک‌پورت می‌ماند (بدون line2)");
    }
}

echo "=== 3) migration v0.16.0 on an old single-port schema ===\n";
$m = Configrator_DB::get_model_by_base('ZG1200-E1');
$old_schema = json_decode($m['schema_json'], true);
foreach ($old_schema['groups'] as $i => $g) {
    if ($g['id'] === 'voice') {
        unset($old_schema['groups'][$i]['map']['line2_enable']);
        $old_schema['groups'][$i]['fields'] = array_values(array_filter(
            $old_schema['groups'][$i]['fields'], function ($f) { return strpos($f['id'], '2') === false || in_array($f['id'], array('g711', 'x2'), true); }
        ));
        // keep only fields whose id has no digit-2 suffix (line2_*, *_2)
        $old_schema['groups'][$i]['fields'] = array_values(array_filter(
            $old_schema['groups'][$i]['fields'], function ($f) { return !preg_match('/(line2_|phone_number2$|_user2$|_pass2$|^uri2$|_id2$|_waiting2$|_enable2$|_number2$)/', $f['id']); }
        ));
    }
}
Configrator_DB::save_model(array(
    'id' => (int)$m['id'], 'slug' => $m['slug'], 'brand' => $m['brand'],
    'base_model' => $m['base_model'], 'display_name' => $m['display_name'],
    'wifi' => $m['wifi'], 'engine' => $m['engine'], 'config_main' => $m['config_main'],
    'config_backup' => $m['config_backup'], 'sw_hint' => $m['sw_hint'],
    'schema_json' => $old_schema, 'docs' => $m['docs'],
));
$vg3 = voice_group_of(Configrator_DB::get_model_by_base('ZG1200-E1')['schema_json']);
check(!isset($vg3['map']['line2_enable']), 'شبیه‌سازی اسکیمای قدیمی: line2 حذف شد');
Configrator_Discovery::migrate_v016_voice2();
$vg3b = voice_group_of(Configrator_DB::get_model_by_base('ZG1200-E1')['schema_json']);
check(isset($vg3b['map']['line2_enable']), 'مهاجرت v0.16.0: فیلدهای TEL2 برگشتند');

echo "=== 4) Yara profile carries NO voice/lan/time/system (v0.16.1 purge) ===\n";
foreach (Configrator_DB::get_models() as $mm) {
    $base = $mm['base_model'];
    if (!array_key_exists($base, $dual_expected)) { continue; }
    $yara = null;
    foreach (Configrator_DB::get_profiles((int)$mm['id']) as $p) {
        if ((int)$p['is_default'] === 1) { $yara = $p; break; }
    }
    $data = json_decode($yara['data_json'], true);
    // v0.16.1 — پروفایل یارا هیچ کلید voice.*/lan.*/time.*/system.*/ندارد
    // (تنظیمات یارایی پیش‌فرض فقط دو WAN + TR-069 است؛ دستور مالک پروژه).
    $voice_keys = array_filter(array_keys($data), function ($k) { return strpos($k, 'voice.') === 0; });
    $noncore = array_filter(array_keys($data), function ($k) {
        $gid = substr($k, 0, strpos($k, '.') ?: strlen($k));
        return in_array($gid, array('voice', 'lan', 'time', 'system'), true);
    });
    check($voice_keys === array(), "{$base}: yara بدون هیچ کلید voice (v0.16.1 پالایش)");
    check($noncore === array(), "{$base}: yara بدون lan/time/system (v0.16.1 پالایش)");
    check(($data['tr069.url'] ?? '') !== '', "{$base}: yara همچنان TR-069 دارد");
    $wans = array_filter(array_keys($data), function ($k) { return strpos($k, 'wan_') === 0; });
    check(count($wans) > 0, "{$base}: yara همچنان WANها را دارد");
}

echo "=== 5) recipe_from_profile: Yara → بدون voice؛ پروفایل سفارشی → line2 جاری است ===\n";
$m = Configrator_DB::get_model_by_base('ZG1200-E1');
$prof = null;
foreach (Configrator_DB::get_profiles((int)$m['id']) as $p) { if ((int)$p['is_default'] === 1) { $prof = $p; break; } }
$recipe = Configrator_DB::recipe_from_profile($m, $prof);
check(!isset($recipe['voice']), 'رِسیپی یارا: بدون voice (v0.16.1)');
// v0.16.1 — مسیر line2 همچنان برای پروفایل‌های سفارشی اپراتور کار می‌کند
$custom = array('data_json' => json_encode(array(
    'voice.line2_enable' => '1', 'voice.phone_number2' => '2178878',
    'voice.auth_user2' => 'u2', 'voice.caller_id2' => '1',
    'tr069.url' => 'http://yaraacs.tci.ir:7547',
)));
$recipe2 = Configrator_DB::recipe_from_profile($m, $custom);
check(isset($recipe2['voice']['line2_enable']), 'رِسیپی سفارشی: voice.line2_enable موجود');
check(($recipe2['voice']['line2_enable'] ?? '') === 1, 'رِسیپی سفارشی: bool خط ۲ به ۱ عددی تبدیل شد');
check(isset($recipe2['voice']['caller_id2']) && $recipe2['voice']['caller_id2'] === 1, 'رِسیپی سفارشی: caller_id2 = 1');

echo "=== 6) XmlMod: TEL2 applied on dual-line tree, skipped on single-line ===\n";
$bl = null; // baseline loaded directly below
$xml = gzdecode(file_get_contents('/home/z/my-project/configurator-wordpress-plugin/configurator-app/cfglib/baselines/zg1200e1_v3r017.xml.gz'));
$xm = new Configrator_XmlMod();
$xm->load($xml);
$xm->set_voice(array(
    'enable' => 1, 'phone_number' => '2178877', 'auth_user' => 'u1',
    'proxy' => '10.123.101.84', 'proxy_port' => 5060,
    'line2_enable' => 1, 'phone_number2' => '2178878', 'auth_user2' => 'u2',
    'caller_id2' => 1, 'call_waiting2' => 0,
));
$out = $xm->save();
check(preg_match('/InstanceID="2"[^>]*Enable="Enabled"[^>]*DirectoryNumber="2178878"/', $out) === 1
      || preg_match('/InstanceID="2"[^>]*DirectoryNumber="2178878"[^>]*Enable="Enabled"/', $out) === 1,
    'xmlmod PHP: خط ۲ Enabled با شمارهٔ 2178878');
check(strpos($out, 'AuthUserName="u2"') !== false, 'xmlmod PHP: اعتبارنامهٔ SIP خط ۲');
// single-line tree (HG8120C real pulled tree)
$xml1 = gzdecode(file_get_contents('/home/z/my-project/configurator-wordpress-plugin/research/pulled_hw_ctree_orig.xml.gz'));
$xm1 = new Configrator_XmlMod();
$xm1->load($xml1);
$xm1->set_voice(array('line2_enable' => 1, 'phone_number2' => '999999'));
$out1 = $xm1->save();
check(strpos($out1, '999999') === false, 'xmlmod PHP: درخت تک‌خط — line2 نادیده (هیچ خط ساختگی‌ای ساخته نشد)');

echo "\n================ E2E v0.16.0: {$P} passed, {$F} failed ================\n";
exit($F ? 1 : 0);
