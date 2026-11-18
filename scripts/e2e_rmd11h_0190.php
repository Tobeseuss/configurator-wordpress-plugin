<?php
/**
 * e2e v0.19.0 — RMD-11H sixth-model support against the sandbox WordPress:
 * seed/migration, model row fields, schema groups (no wifi applies), yara
 * profile (no voice keys), driver factory routing, telnet book, idempotency.
 * Live-calibration facts: 2026-11-18, unit 485754437E3A9A6C.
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

echo "=== 1) seed/migration adds RMD-11H ===\n";
$pre = Configrator_DB::get_model_by_base('RMD-11H');
if ( $pre ) {
    Configrator_DB::delete_model( (int) $pre['id'] );
    echo "  (dropped pre-existing RMD-11H row for clean migration test)\n";
}
Configrator_Discovery::seed_default_models();
$m = Configrator_DB::get_model_by_base('RMD-11H');
check($m !== null, 'model RMD-11H exists after seed_default_models');
check(is_array($m) && (string)$m['slug'] === 'rmd11h', 'slug = rmd11h (' . (is_array($m) ? $m['slug'] : '-') . ')');
check(is_array($m) && (string)$m['brand'] === 'Huawei', 'brand = Huawei');
check(is_array($m) && (int)$m['wifi'] === 0, 'wifi = 0 (no radio — live-proven)');
check(is_array($m) && (string)$m['engine'] === 'huawei_igd_xml', 'engine = huawei_igd_xml');
check(is_array($m) && (string)$m['config_main'] === '/mnt/jffs2/hw_ctree.xml', 'config_main path');
check(is_array($m) && (string)$m['config_backup'] === '/mnt/jffs2/hw_ctree_bak.xml', 'config_backup path');
check(is_array($m) && (string)$m['sw_hint'] === 'V3R017C10S120', 'sw_hint = V3R017C10S120');
check(is_array($m) && (string)$m['display_name'] === 'Huawei RMD-11H (EchoLife GPON/EPON Terminal)', 'display_name');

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
$docs = (string)$m['docs'];
check(strpos($docs, 'بدون وایفای') !== false, 'docs record the live no-WiFi proof');
check(strpos($docs, '485754437E3A9A6C') !== false, 'docs include the live unit serial');

echo "=== 3) yara default profile seeded (v0.16.1: NO voice keys) ===\n";
$yara = null;
foreach (Configrator_DB::get_profiles((int)$m['id']) as $p) {
    if ((int)$p['is_default'] === 1) { $yara = $p; break; }
}
check($yara !== null, 'yara profile exists for RMD-11H');
$d = json_decode((string)($yara['data_json'] ?? '{}'), true);
check(($d['tr069.url'] ?? '') === 'http://yaraacs.tci.ir:7547', 'yara tr069.url');
check(($d['wan_internet.ppp_user'] ?? '') === 'yaraacs@acs', 'yara internet PPP user = yaraacs@acs');
check(!count(array_filter(array_keys($d), function ($k) { return strpos($k, 'voice.') === 0; })), 'yara has NO voice.* keys (v0.16.1 — default Yara does not configure voice)');

echo "=== 4) driver factory routing ===\n";
$drv = Configrator_Driver_Factory::make_for_model('RMD-11H');
check($drv instanceof Configrator_Driver_RMD11H, 'make_for_model(RMD-11H) -> RMD11H driver');
check($drv instanceof Configrator_Driver_HG8585L && $drv instanceof Configrator_Driver_HG8120C, 'driver extends HG8585L -> HG8120C (family pipeline)');
// detect() needs a live modem (telnet) — assert the identity override statically.
$drv_src = (string)@file_get_contents(CONFIGRATOR_DIR . 'includes/class-cfg-driver-rmd11h.php');
check(strpos($drv_src, "'rmd11h'") !== false && strpos($drv_src, "'wifi']   = false") !== false,
      'driver detect() overrides driver=rmd11h + wifi=false (no live telnet in e2e)');
$drv2 = Configrator_Driver_Factory::make_for_model('HG8585L');
check(!($drv2 instanceof Configrator_Driver_RMD11H), 'HG8585L still routes to its own driver');
$drv3 = Configrator_Driver_Factory::make_for_model('rmd-11h');
check($drv3 instanceof Configrator_Driver_RMD11H, 'lowercase rmd-11h routes correctly (strtoupper)');

echo "=== 5) telnet book shipped ===\n";
check(is_file(CONFIGRATOR_DIR . 'telnet-books/rmd11h.html'), 'telnet-books/rmd11h.html exists (auto-mapped by slug)');
$book = (string)@file_get_contents(CONFIGRATOR_DIR . 'telnet-books/rmd11h.html');
check(strpos($book, 'RMD-11H') !== false && strpos($book, 'POTS') !== false, 'book mentions model and voice/POTS');
check(strpos($book, '485754437E3A9A6C') !== false, 'book includes the live serial');
check(strpos($book, 'md5sum') !== false && strpos($book, 'hw_boardinfo') !== false, 'book documents identity path + the no-md5sum finding');

echo "=== 6) idempotency + sibling models ===\n";
Configrator_Discovery::seed_default_models();
Configrator_Discovery::seed_default_models();
$cnt = 0;
foreach (Configrator_DB::get_models() as $mm) {
    if ((string)$mm['base_model'] === 'RMD-11H') { $cnt++; }
}
check($cnt === 1, 'exactly one RMD-11H row after repeated seeds (' . $cnt . ')');
$others = array();
foreach (Configrator_DB::get_models() as $mm) { $others[] = $mm['base_model']; }
check(in_array('HG8120C', $others, true) && in_array('ZG1200-E1', $others, true) && in_array('NZT-8120C', $others, true) && in_array('HG8585L', $others, true) && in_array('HG8245H', $others, true), 'sibling models intact: ' . implode(' | ', $others));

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
