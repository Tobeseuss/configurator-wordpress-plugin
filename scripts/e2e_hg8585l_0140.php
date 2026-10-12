<?php
/**
 * e2e v0.14.0 — HG8585L fourth-model support against the sandbox WordPress:
 * seed/migration, model row fields, schema groups (no wifi applies), yara
 * profile with voice keys, driver factory routing, telnet book, idempotency.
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

echo "=== 1) seed/migration adds HG8585L ===\n";
// simulate a genuine v0.14.0 upgrade: drop any pre-existing HG8585L row + profiles,
// then run the migration exactly as an updated plugin would.
$pre = Configrator_DB::get_model_by_base('HG8585L');
if ( $pre ) {
    Configrator_DB::delete_model( (int) $pre['id'] );
    echo "  (dropped pre-existing HG8585L row for clean migration test)\n";
}
Configrator_Discovery::seed_default_models();
$m = Configrator_DB::get_model_by_base('HG8585L');
check($m !== null, 'model HG8585L exists after seed_default_models');
check(is_array($m) && (string)$m['slug'] === 'hg8585l', 'slug = hg8585l (' . (is_array($m) ? $m['slug'] : '-') . ')');
check(is_array($m) && (string)$m['brand'] === 'Huawei', 'brand = Huawei');
check(is_array($m) && (int)$m['wifi'] === 0, 'wifi = 0 (no radio)');
check(is_array($m) && (string)$m['engine'] === 'huawei_igd_xml', 'engine = huawei_igd_xml');
check(is_array($m) && (string)$m['config_main'] === '/mnt/jffs2/hw_ctree.xml', 'config_main path');
check(is_array($m) && (string)$m['sw_hint'] === 'V3R017C10S120', 'sw_hint = V3R017C10S120');
check(is_array($m) && (string)$m['display_name'] === 'Huawei HG8585L (Internet Box)', 'display_name');

echo "=== 2) schema groups (full admin panel, wifi gated) ===\n";
$schema = json_decode((string)$m['schema_json'], true);
$ids = array();
foreach (($schema['groups'] ?? array()) as $g) { $ids[] = $g['id']; }
check(in_array('tr069', $ids, true), 'tr069 group present');
check(in_array('wan_internet', $ids, true) && in_array('wan_voip', $ids, true), 'wan groups present');
check(in_array('voice', $ids, true) && in_array('lan', $ids, true) && in_array('time', $ids, true) && in_array('system', $ids, true), 'voice/lan/time/system groups present');
$wifi_g = null;
foreach (($schema['groups'] ?? array()) as $g) { if ($g['id'] === 'wifi') { $wifi_g = $g; } }
check($wifi_g !== null && ($wifi_g['applies_if'] ?? '') === 'wifi', 'wifi group gated by applies_if=wifi');

echo "=== 3) yara default profile seeded (v0.16.1: NO voice keys) ===\n";
$yara = null;
foreach (Configrator_DB::get_profiles((int)$m['id']) as $p) {
    if ((int)$p['is_default'] === 1) { $yara = $p; break; }
}
check($yara !== null, 'yara profile exists for HG8585L');
$d = json_decode((string)($yara['data_json'] ?? '{}'), true);
check(($d['tr069.url'] ?? '') === 'http://yaraacs.tci.ir:7547', 'yara tr069.url');
check(!count(array_filter(array_keys($d), function ($k) { return strpos($k, 'voice.') === 0; })), 'yara has NO voice.* keys (v0.16.1 — default Yara does not configure voice)');
check(!isset($d['lan.lan_ip']) && !isset($d['system.sip_enable']), 'yara has NO lan/system keys (v0.16.1)');

echo "=== 4) driver factory routing ===\n";
$drv = Configrator_Driver_Factory::make_for_model('HG8585L');
check($drv instanceof Configrator_Driver_HG8585L, 'make_for_model(HG8585L) -> HG8585L driver');
check($drv instanceof Configrator_Driver_HG8120C, 'driver extends HG8120C (family pipeline)');
$drv2 = Configrator_Driver_Factory::make_for_model('HG8120C');
check(!($drv2 instanceof Configrator_Driver_HG8585L), 'HG8120C still routes to base driver');
$drv3 = Configrator_Driver_Factory::make_for_model('NZT-8120C');
check($drv3 instanceof Configrator_Driver_NZT8120C, 'NZT-8120C routing intact');
$drv4 = Configrator_Driver_Factory::make_for_model('ZG1200-E1');
check($drv4 instanceof Configrator_Driver_ZG1200E1, 'ZG1200-E1 routing intact');
// detection lowercase robustness (display deviceInfo returns exact case, but be safe)
$drv5 = Configrator_Driver_Factory::make_for_model('hg8585l');
check($drv5 instanceof Configrator_Driver_HG8585L, 'lowercase hg8585l routes correctly (strtoupper)');

echo "=== 5) telnet book shipped ===\n";
check(is_file(CONFIGRATOR_DIR . 'telnet-books/hg8585l.html'), 'telnet-books/hg8585l.html exists');
$book = (string)@file_get_contents(CONFIGRATOR_DIR . 'telnet-books/hg8585l.html');
check(strpos($book, 'HG8585L') !== false && strpos($book, 'POTS') !== false, 'book mentions model and voice/POTS');
check(strpos($book, '48575443FF361763') !== false, 'book includes live serial');
check(strpos($book, 'aes_string') !== false, 'book documents the aes_string research finding');

echo "=== 6) idempotency + sibling models ===\n";
Configrator_Discovery::seed_default_models();
Configrator_Discovery::seed_default_models();
$cnt = 0;
foreach (Configrator_DB::get_models() as $mm) {
    if ((string)$mm['base_model'] === 'HG8585L') { $cnt++; }
}
check($cnt === 1, 'exactly one HG8585L row after repeated seeds (' . $cnt . ')');
$others = array();
foreach (Configrator_DB::get_models() as $mm) { $others[] = $mm['base_model']; }
check(in_array('HG8120C', $others, true) && in_array('ZG1200-E1', $others, true) && in_array('NZT-8120C', $others, true), 'sibling models intact: ' . implode(' | ', $others));

echo "=== 7) recipe generation for the new model (yara -> recipe) ===\n";
if ($yara) {
    $recipe = Configrator_DB::recipe_from_profile($m, array('data_json' => (string)$yara['data_json']));
    check(is_array($recipe) && isset($recipe['acs_url']), 'recipe_from_profile produces tr069 (acs_url=' . ($recipe['acs_url'] ?? '-') . ')');
    check(!isset($recipe['voice']), 'recipe carries NO voice block (v0.16.1)');
    check(isset($recipe['wans']) && count($recipe['wans']) === 2, 'recipe carries 2 WANs');
    check(empty($recipe['wifi_apply']), 'wifi apply off for no-wifi model');
}

echo "\nRESULT: {$P} pass, {$F} fail\n";
exit($F > 0 ? 1 : 0);
