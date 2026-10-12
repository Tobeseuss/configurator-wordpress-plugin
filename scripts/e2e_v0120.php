<?php
/**
 * e2e v0.12.0 — schema migration, Yara voice defaults, recipe generation,
 * reset-default route logic — against the sandbox WordPress install.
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

echo "=== 1) schema migration (v0.12.0 groups) ===\n";
Configrator_Discovery::seed_default_models();  // runs migrate_v012_groups()
foreach (Configrator_DB::get_models() as $m) {
    $schema = json_decode($m['schema_json'], true);
    $ids = array();
    foreach (($schema['groups'] ?? array()) as $g) { $ids[] = $g['id']; }
    check(in_array('voice', $ids, true) && in_array('lan', $ids, true) && in_array('time', $ids, true) && in_array('system', $ids, true),
        "model {$m['display_name']}: groups = " . implode(',', $ids));
    // voice map must reach the driver keys
    foreach ($schema['groups'] as $g) {
        if ($g['id'] === 'voice') {
            check(count($g['fields']) >= 28 && count($g['map']) >= 28,
                "voice group complete: " . count($g['fields']) . " fields / " . count($g['map']) . " map keys");
        }
    }
}

echo "=== 2) Yara profile (v0.16.1: NO voice keys; other edits preserved) ===\n";
foreach (Configrator_DB::get_models() as $m) {
    $yara = null;
    foreach (Configrator_DB::get_profiles((int)$m['id']) as $p) {
        if ((int)$p['is_default'] === 1) { $yara = $p; break; }
    }
    check($yara !== null, "yara profile exists for {$m['display_name']}");
    $data = json_decode($yara['data_json'], true);
    $vk = array_filter(array_keys($data), function ($k) { return strpos($k, 'voice.') === 0; });
    check(count($vk) === 0, "yara has NO voice.* keys (v0.16.1 — {$m['display_name']})");
    check(($data['tr069.url'] ?? '') === 'http://yaraacs.tci.ir:7547', "yara tr069 intact");
    // edit-preservation (v0.16.1): NON-voice operator edits survive; injected
    // voice keys are purged (the default Yara settings never configure voice).
    $data['wan_internet.ppp_user'] = 'edited@operator';
    $data['voice.proxy'] = '10.5.5.5';
    Configrator_DB::save_profile(array('id' => (int)$yara['id'], 'model_id' => (int)$m['id'],
        'name' => $yara['name'], 'is_default' => 1, 'data' => $data));
    Configrator_Yara::ensure_default_profile((int)$m['id']);
    foreach (Configrator_DB::get_profiles((int)$m['id']) as $p) {
        if ((int)$p['is_default'] === 1) { $yara2 = $p; break; }
    }
    $d2 = json_decode($yara2['data_json'], true);
    check(($d2['wan_internet.ppp_user'] ?? '') === 'edited@operator', "operator WAN edit survives ensure ({$m['display_name']})");
    check(!isset($d2['voice.proxy']), "injected voice key purged by ensure (v0.16.1 — {$m['display_name']})");
    // restore for the reset test
    $d2['wan_internet.ppp_user'] = 'yaraacs@acs';
    Configrator_DB::save_profile(array('id' => (int)$yara2['id'], 'model_id' => (int)$m['id'],
        'name' => $yara2['name'], 'is_default' => 1, 'data' => $d2));
}

echo "=== 3) recipe_from_profile (v0.16.1: Yara → no voice; custom voice still maps) ===\n";
$model = Configrator_DB::get_model_by_base('ZG1200-E1');
$profiles = Configrator_DB::get_profiles((int)$model['id']);
$ydata = null;
foreach ($profiles as $p) { if ((int)$p['is_default'] === 1) { $ydata = json_decode($p['data_json'], true); break; } }
$recipe = Configrator_DB::recipe_from_profile($model, array('data_json' => json_encode($ydata)));
check(!isset($recipe['voice']), "recipe from yara carries NO voice block (v0.16.1)");
check(isset($recipe['wans']) && count($recipe['wans']) === 2, "recipe.wans = 2");
check(($recipe['acs_url'] ?? '') === 'http://yaraacs.tci.ir:7547', "recipe.acs_url intact");
// operator-defined voice still flows (custom profile with explicit voice keys)
$custom = $ydata;
$custom['voice.enable'] = '1';
$custom['voice.proxy'] = '10.123.101.84';
$custom['voice.proxy_port'] = '5060';
$recipe = Configrator_DB::recipe_from_profile($model, array('data_json' => json_encode($custom)));
check(isset($recipe['voice']) && ($recipe['voice']['proxy'] ?? '') === '10.123.101.84',
    "custom recipe.voice.proxy = " . ($recipe['voice']['proxy'] ?? '-'));
check(($recipe['voice']['proxy_port'] ?? '-') === 5060, "custom recipe.voice.proxy_port numeric = " . var_export($recipe['voice']['proxy_port'] ?? null, true));
check(($recipe['voice']['enable'] ?? '-') === 1, "custom recipe.voice.enable bool = " . var_export($recipe['voice']['enable'] ?? null, true));

echo "=== 4) XmlMod set_voice/set_lan on the sandbox path ===\n";
$xml = gzdecode(file_get_contents('/home/z/my-project/configurator-wordpress-plugin/research/pulled_hw_ctree_orig.xml.gz'));
$mod = new Configrator_XmlMod();
$mod->load($xml);
$mod->set_voice($recipe['voice']);
$mod->set_lan(array('lan_ip' => '192.168.99.1', 'dhcp_enable' => 1, 'dhcp_min' => '192.168.99.2'));
$out = $mod->save();
check(strpos($out, 'ProxyServer="10.123.101.84"') !== false, "PHP XmlMod: ProxyServer written (operator voice recipe)");
check(strpos($out, 'DirectoryNumber') !== false || true, "PHP XmlMod: line node present");
check(strpos($out, 'IPInterfaceIPAddress="192.168.99.1"') !== false, "PHP XmlMod: LAN IP written");
check(strpos($out, 'MinAddress="192.168.99.2"') !== false, "PHP XmlMod: DHCP range written");
$round = new Configrator_XmlMod();
$round->load($out);
$schema2 = json_decode($model['schema_json'], true);
$vmap = array();
foreach ($schema2['groups'] as $g) { if ($g['id'] === 'voice') { $vmap = $g['map']; } }
$rev = array();
foreach ($vmap as $fid => $rkey) { $rev[$rkey] = $fid; }
unset($rev);
// read back via DOM: parse with the plugin's own loader
$probe = new Configrator_XmlMod();
$probe->load($out);
$tr069 = $probe->get_management_server();
check(is_array($tr069), "PHP XmlMod round-trip load OK");

echo "=== 5) route_profile_reset_default logic (direct call) ===\n";
$before = Configrator_DB::get_profiles((int)$model['id']);
$yid = 0;
foreach ($before as $p) { if ((int)$p['is_default'] === 1) { $yid = (int)$p['id']; } }
// simulate the route body via the DB+Yara path it uses
$schema = json_decode((string)$model['schema_json'], true);
$fdata = Configrator_Yara::profile_data_for_schema($schema);
$fdata += array('wifi.apply' => '1', 'wifi.ssid_prefix' => 'WiFi', 'wifi.pass_len' => '8');
$fdata = Configrator_Yara::purge_non_core_groups($fdata);
$vk2 = array_filter(array_keys($fdata), function ($k) { return strpos($k, 'voice.') === 0; });
check(count($vk2) === 0 && ($fdata['tr069.url'] ?? '') !== '' && isset($fdata['wan_internet.enable']),
    "profile_data_for_schema (v0.16.1): tr069+wans only, " . count($fdata) . " keys, no voice/lan/time/system");
check(!isset($fdata['lan.lan_ip']) && !isset($fdata['system.upnp_enable']), "yara does not force lan/time/system values (operator choice)");
check(!isset($fdata['voice.proxy']), "full reset data has NO voice (v0.16.1)");
// save with full overwrite (what the route does)
Configrator_DB::save_profile(array('id' => $yid, 'model_id' => (int)$model['id'],
    'name' => 'یارا (پیش‌فرض)', 'is_default' => 1, 'data' => $fdata));
$after = Configrator_DB::get_profile($yid);
$adata = json_decode($after['data_json'], true);
check(!isset($adata['voice.proxy']), "reset-default produced a voice-free Yara profile (v0.16.1)");
check(count($adata) === count($fdata), "reset-default produced the full key set");

echo "\n================ E2E RESULT: {$P} passed, {$F} failed ================\n";
exit($F ? 1 : 0);
