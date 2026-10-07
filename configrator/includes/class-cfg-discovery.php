<?php
/**
 * سرویس شناسایی خودکار مدل مودم (discovery).
 *
 * با اتصال به مودمی که به سیستم مدیرکل وصل است: مدل/فریمور را تشخیص می‌دهد،
 * درخت کانفیگ را می‌خواند، ساختار ذخیره‌سازی را بررسی می‌کند و اسکیمای
 * تنظیمات قابل تغییر (با مقادیر فعلی مودم به‌عنوان پیش‌فرض) و مستندات
 * فارسی اختصاصی همان مدل را تولید می‌کند.
 *
 * @package configrator
 */

if ( ! defined( 'ABSPATH' ) ) {
        exit;
}

class Configrator_Discovery {

        /**
         * شناسایی کامل مودم متصل.
         *
         * @param string $host IP مودم.
         * @return array نتیجه شناسایی (info, config, schema, docs, suggested).
         * @throws RuntimeException
         */
        public static function discover( $host ) {
                $s      = Configrator_Settings::all();
                $log_id = Configrator_Logger::start( 'discover', array( 'host' => $host ) );
                Configrator_Plugin::log( "discovery started for {$host}" );

                try {
                        $pair = Configrator_Driver_Factory::connect_and_detect( $host, $s['telnet_user'], $s['telnet_pass'], $s['su_pass'] );
                        $info = $pair['info'];
                        Configrator_Logger::add( $log_id, 'model detected: ' . $info['model'] . ' / ' . $info['sw'] );

                        $driver = new Configrator_Driver_HG8120C( $host, array(
                                'telnet_user' => $s['telnet_user'],
                                'telnet_pass' => $s['telnet_pass'],
                                'su_pass'     => $s['su_pass'],
                                'wp_ip'       => $s['wp_lan_ip'],
                                'tftp_port'   => (int) $s['tftp_port'],
                                'log_id'      => $log_id,
                        ) );

                        $xml = $driver->read_config_xml();
                        $mod = new Configrator_XmlMod();
                        $mod->load( $xml );

                        $has_wifi = $mod->has_wifi();
                        $wans     = $mod->list_wans();
                        $tr069    = $mod->get_management_server();

                        $schema = self::build_schema( $tr069, $wans, $has_wifi );
                        $docs   = self::build_docs( $info, $tr069, $wans, $has_wifi );

                        Configrator_Logger::finish( $log_id, 'OK', 'schema groups: ' . count( $schema['groups'] ) );
                        Configrator_Plugin::log( "discovery OK: {$info['model']} (" . count( $schema['groups'] ) . ' groups)' );

                        return array(
                                'info'     => $info,
                                'config'   => array(
                                        'main'   => '/mnt/jffs2/hw_ctree.xml',
                                        'backup' => '/mnt/jffs2/hw_ctree_bak.xml',
                                        'tr069'  => $tr069,
                                        'wans'   => $wans,
                                ),
                                'schema'   => $schema,
                                'docs'     => $docs,
                                'suggested' => array(
                                        'brand'       => 'Zoltrix',
                                        'base_model'  => $info['model'],
                                        'display_name' => 'Zoltrix ' . $info['model'],
                                        'wifi'        => $has_wifi ? 1 : 0,
                                        'engine'      => 'huawei_igd_xml',
                                        'log_id'      => $log_id,
                                ),
                                'log_id'   => $log_id,
                        );
                } catch ( RuntimeException $e ) {
                        Configrator_Logger::error( $log_id, $e->getMessage() );
                        Configrator_Logger::finish( $log_id, 'FAIL', $e->getMessage() );
                        throw $e;
                }
        }

        /**
         * ساخت اسکیمای تنظیمات از مقادیر فعلی مودم.
         *
         * @param array $tr069    مقادیر ManagementServer.
         * @param array $wans     فهرست WANها.
         * @param bool  $has_wifi وایفای‌دار بودن.
         * @return array
         */
        public static function build_schema( $tr069, $wans, $has_wifi ) {
                $groups = array();

                // TR-069.
                $groups[] = array(
                        'id'          => 'tr069',
                        'title'       => 'تنظیمات TR-069 (ACS)',
                        'description' => 'این بخش تعیین می‌کند مودم به کدام سرور ACS وصل شود، با چه مشخصاتی و هر چند ثانیه Inform بفرستد.',
                        'field_types' => array( 'enable' => 'bool', 'interval' => 'number', 'dscp' => 'number' ),
                        'map'         => array(
                                'enable'      => 'acs_enable',
                                'url'         => 'acs_url',
                                'user'        => 'acs_user',
                                'pass'        => 'acs_pass',
                                'cr_user'     => 'cr_user',
                                'cr_pass'     => 'cr_pass',
                                'interval'    => 'inform_interval',
                                'inform_time' => 'inform_time',
                                'dscp'        => 'dscp',
                        ),
                        'fields'      => array(
                                array( 'id' => 'enable', 'label' => 'فعال‌سازی CWMP (اتصال به ACS)', 'type' => 'bool', 'value' => isset( $tr069['EnableCWMP'] ) ? (string) (int) $tr069['EnableCWMP'] : '0' ),
                                array( 'id' => 'url', 'label' => 'آدرس سرور ACS', 'type' => 'text', 'value' => $tr069['URL'] ?? '' ),
                                array( 'id' => 'user', 'label' => 'نام کاربری ACS', 'type' => 'text', 'value' => $tr069['Username'] ?? '' ),
                                array( 'id' => 'pass', 'label' => 'رمز ACS', 'type' => 'secret', 'value' => '', 'hint' => 'خالی = حفظ رمز فعلی مودم (رمزها روی مودم رمزشده ذخیره می‌شوند)' ),
                                array( 'id' => 'cr_user', 'label' => 'کاربر Connection Request (اتصال ACS به مودم)', 'type' => 'text', 'value' => $tr069['ConnectionRequestUsername'] ?? '' ),
                                array( 'id' => 'cr_pass', 'label' => 'رمز Connection Request', 'type' => 'secret', 'value' => '', 'hint' => 'خالی = حفظ رمز فعلی مودم' ),
                                array( 'id' => 'interval', 'label' => 'فاصله Inform دوره‌ای (ثانیه)', 'type' => 'number', 'value' => $tr069['PeriodicInformInterval'] ?? '30' ),
                                array( 'id' => 'inform_time', 'label' => 'زمان Inform (خالی = فوری)', 'type' => 'text', 'value' => $tr069['PeriodicInformTime'] ?? '' ),
                                array( 'id' => 'dscp', 'label' => 'DSCP بسته‌های TR-069', 'type' => 'number', 'value' => $tr069['X_HW_DSCP'] ?? '0' ),
                        ),
                );

                // WANها — هر سرویس یک گروه.
                $seen = array();
                foreach ( (array) $wans as $w ) {
                        $svc = strtoupper( (string) $w['service'] );
                        if ( '' === $svc || isset( $seen[ $svc ] ) ) {
                                continue;
                        }
                        $seen[ $svc ] = true;
                        $gid = 'wan_' . strtolower( preg_replace( '/[^a-z0-9]/i', '', $svc ) );
                        $is_ppp = ( 'PPPoE' === ( $w['type'] ?? '' ) || 'ppp' === ( $w['type'] ?? '' ) );
                        $fields = array(
                                array( 'id' => 'enable', 'label' => 'این WAN فعال باشد', 'type' => 'bool', 'value' => ( '1' === (string) $w['enable'] ) ? '1' : '0' ),
                                array( 'id' => 'type', 'label' => 'نوع اتصال', 'type' => 'select', 'options' => array( 'ppp', 'ip' ), 'value' => $is_ppp ? 'ppp' : 'ip' ),
                                array( 'id' => 'ex_service', 'label' => 'سرویس‌های تکمیلی (X_HW_ExServiceList)', 'type' => 'text', 'value' => (string) ( $w['ex_service'] ?? '' ), 'hint' => 'مثلاً TR069_VOIP_IPTV_INTERNET برای WAN سرویس کامل یارا' ),
                                array( 'id' => 'protocol', 'label' => 'نوع پروتکل', 'type' => 'select', 'options' => array( 'ipv4', 'ipv6', 'dual' ), 'value' => 'ipv4' ),
                                array( 'id' => 'vlan_enable', 'label' => 'VLAN فعال باشد', 'type' => 'bool', 'value' => '1' ),
                                array( 'id' => 'vlan', 'label' => 'VLAN ID', 'type' => 'text', 'value' => (string) $w['vlan'] ),
                                array( 'id' => 'dot1p_policy', 'label' => 'سیاست 802.1p', 'type' => 'select', 'options' => array( 'Specified', 'Default' ), 'value' => (string) ( $w['dot1p_policy'] ?? 'Specified' ), 'hint' => 'Specified = استفاده از مقدار مشخص' ),
                                array( 'id' => 'pri', 'label' => 'PRI (802.1p)', 'type' => 'text', 'value' => (string) $w['pri'] ),
                                array( 'id' => 'mru', 'label' => 'MRU (فقط PPPoE)', 'type' => 'text', 'value' => (string) ( $w['mru'] ?? '1492' ) ),
                                array( 'id' => 'mtu', 'label' => 'MTU (فقط IPoE)', 'type' => 'text', 'value' => (string) ( $w['mtu'] ?? '1500' ) ),
                                array( 'id' => 'bind', 'label' => 'اتصال به پورت‌های LAN (با کاما)', 'type' => 'text', 'value' => '' ),
                                array( 'id' => 'bind_all', 'label' => 'اتصال به همه گزینه‌ها (Binding)', 'type' => 'bool', 'value' => '1' ),
                                array( 'id' => 'addressing', 'label' => 'روش دریافت IP', 'type' => 'select', 'options' => array( 'DHCP', 'Static' ), 'value' => (string) ( $w['addressing'] ?? 'DHCP' ) ),
                                array( 'id' => 'ppp_user', 'label' => 'نام کاربری PPPoE', 'type' => 'text', 'value' => (string) $w['user'] ),
                                array( 'id' => 'ppp_pass', 'label' => 'رمز PPPoE', 'type' => 'secret', 'value' => '', 'hint' => 'خالی = حفظ رمز فعلی مودم' ),
                                array( 'id' => 'vendor_id', 'label' => 'Vendor ID (فقط IPoE)', 'type' => 'text', 'value' => '' ),
                                array( 'id' => 'user_id', 'label' => 'User ID (فقط IPoE)', 'type' => 'text', 'value' => '' ),
                                array( 'id' => 'lcp', 'label' => 'تشخیص LCP فعال باشد', 'type' => 'bool', 'value' => (string) ( $w['lcp'] ?? '0' ) ),
                                array( 'id' => 'nat', 'label' => 'فعال‌سازی NAT', 'type' => 'bool', 'value' => $is_ppp ? '1' : '0' ),
                                array( 'id' => 'nat_type', 'label' => 'نوع NAT (۰ = محدودشده پورت، ۱ = متقارن)', 'type' => 'text', 'value' => (string) ( $w['nat_type'] ?? '0' ), 'hint' => 'Port-restricted cone NAT = 0' ),
                                array( 'id' => 'dns_override', 'label' => 'بازنویسی DNS (DNS Override)', 'type' => 'bool', 'value' => (string) ( $w['dns_override'] ?? '0' ) ),
                                array( 'id' => 'mcast_vlan', 'label' => 'Multicast VLAN (خالی = بدون)', 'type' => 'text', 'value' => '' ),
                        );
                        $groups[] = array(
                                'id'          => $gid,
                                'title'       => 'WAN سرویس ' . $svc,
                                'service'     => $svc,
                                'description' => 'اتصال WAN با سرویس ' . $svc . ' روی VLAN مشخص. اگر روی مودم وجود نداشته باشد ساخته می‌شود.',
                                'fields'      => $fields,
                        );
                }

                // وایفای.
                $groups[] = array(
                        'id'          => 'wifi',
                        'title'       => 'وایفای (فقط مودم‌های WiFiدار)',
                        'applies_if'  => 'wifi',
                        'field_types' => array( 'apply' => 'bool', 'pass_len' => 'number' ),
                        'map'         => array(
                                'apply'       => 'wifi_apply',
                                'ssid_prefix' => 'wifi_ssid_prefix',
                                'pass_len'    => 'wifi_pass_len',
                        ),
                        'fields'      => array(
                                array( 'id' => 'apply', 'label' => 'ساخت SSID و رمز رندوم', 'type' => 'bool', 'value' => '1' ),
                                array( 'id' => 'ssid_prefix', 'label' => 'پیشوند SSID', 'type' => 'text', 'value' => 'WiFi' ),
                                array( 'id' => 'pass_len', 'label' => 'طول رمز عددی (۸ تا ۱۲)', 'type' => 'number', 'value' => '8' ),
                        ),
                );

                return array(
                        'engine' => 'huawei_igd_xml',
                        'groups' => $groups,
                );
        }

        /**
         * تولید مستندات فارسی اختصاصی مدل (برای صفحه پروفایل مدل در پنل).
         *
         * @param array $info     اطلاعات شناسایی.
         * @param array $tr069    مقادیر TR-069.
         * @param array $wans     فهرست WANها.
         * @param bool  $has_wifi وایفای.
         * @return string متن مستندات (Markdown).
         */
        public static function build_docs( $info, $tr069, $wans, $has_wifi ) {
                $model = $info['model'] ?? '?';
                $lines = array();
                $lines[] = '## مستندات فنی مدل ' . $model;
                $lines[] = '';
                $lines[] = '### ۱) مشخصات شناسایی‌شده';
                $lines[] = '- مدل: **' . $model . '** — سخت‌افزار: ' . ( $info['hw'] ?? '—' ) . ' — فریمور: ' . ( $info['sw'] ?? '—' );
                $lines[] = '- وایفای: ' . ( $has_wifi ? 'دارد (زیردرخت WLANConfiguration در درخت کانفیگ موجود است)' : 'ندارد (زیردرخت WLANConfiguration وجود ندارد؛ مرحله وایفای خودکار رد می‌شود)' );
                $lines[] = '';
                $lines[] = '### ۲) نحوه دسترسی';
                $lines[] = '| مسیر | مشخصات |';
                $lines[] = '| --- | --- |';
                $lines[] = '| تلنت (پورت 23) | کاربر `root` و رمز `admin` → پرامپت `WAP>` |';
                $lines[] = '| ارتقا سطح دسترسی | دستور `su` → پرامپت `SU_WAP>` (در فریمورهای V3R018 بدون رمز) |';
                $lines[] = '| شل لینوکس | دستور `shell` → پرامپت `WAP(Dopra Linux) #` (BusyBox) |';
                $lines[] = '| رابط وب (پورت 80) | همان اعتبارنامه؛ صفحه ورود در `http://IP-modem/` |';
                $lines[] = '';
                $lines[] = '### ۳) محل ذخیره تنظیمات';
                $lines[] = '- کانفیگ اصلی: `/mnt/jffs2/hw_ctree.xml` (روی پارتیشن ubifs، به‌صورت gzip)';
                $lines[] = '- کپی کانفیگ بارگذاری‌شده در بوت: `/mnt/jffs2/hw_ctree_bak.xml` (همیشه gzip و خوانا — منبع پایدار خواندن)';
                $lines[] = '- درخت کانفیگ از نوع TR-069 است و ریشه آن `InternetGatewayDevice` دارد؛ بخش‌های اصلی: `ManagementServer` (TR-069)، `WANDevice` (اتصال‌های WAN)، `LANDevice` (وایفای/LAN) و `UserInterface` (کاربران)';
                $lines[] = '';
                $lines[] = '### ۴) فرایند اعمال تنظیمات (همان کاری که پلاگین انجام می‌دهد)';
                $lines[] = '1. ورود تلنت و رسیدن به شل: `root/admin` → `su` → `shell`';
                $lines[] = '2. خاموش کردن اکو برای خروجی تمیز: `stty -echo`';
                $lines[] = '3. خروجی گرفتن کانفیگ با TFTP به سرور (پلاگین): `tftp -p -l /mnt/jffs2/hw_ctree.xml -r نام-فایل IP-سرور پورت`';
                $lines[] = '4. باز کردن gzip و ویرایش XML در سمت سرور (PHP DOM)';
                $lines[] = '5. برگرداندن فایل جدید به مودم: `tftp -g -l /var/cfg_new.xml.gz -r نام-فایل IP-سرور پورت`';
                $lines[] = '6. بکاپ داخلی و جایگزینی و sync:';
                $lines[] = '   - `cp /mnt/jffs2/hw_ctree.xml /mnt/jffs2/hw_ctree_cfg_bak.gz`';
                $lines[] = '   - `cp /var/cfg_new.xml.gz /mnt/jffs2/hw_ctree.xml` سپس `sync`';
                $lines[] = '7. راه‌اندازی مجدد: `reboot` — دستگاه در بوت بعدی فایل جدید را می‌خواند و اعمال می‌کند';
                $lines[] = '';
                $lines[] = '### ۵) بخش‌های تنظیم‌شدنی همین مدل (وضعیت لحظه شناسایی)';
                $lines[] = '- TR-069: ACS = `' . ( $tr069['URL'] ?? '—' ) . '` | کاربر: `' . ( $tr069['Username'] ?? '—' ) . '` | CWMP: `' . ( $tr069['EnableCWMP'] ?? '—' ) . '` | فاصله Inform: `' . ( $tr069['PeriodicInformInterval'] ?? '—' ) . '` ثانیه';
                foreach ( (array) $wans as $w ) {
                        $lines[] = '- WAN: سرویس **' . $w['service'] . '** | نوع ' . $w['type'] . ' | VLAN ' . $w['vlan'] . '/PRI ' . $w['pri'] . ' | فعال: ' . $w['enable'] . ( $w['user'] ? ' | کاربر PPP: ' . $w['user'] : '' );
                }
                $lines[] = '';
                $lines[] = '### ۶) هشدارها و نکات';
                $lines[] = '- با فعال‌شدن CWMP، مودم به ACS وصل می‌شود و **اپراتور می‌تواند تنظیمات را از راه دور تغییر دهد یا دستگاه را مجدداً provision کند** (حتی باعث بازسازی پارتیشن کانفیگ می‌شود). برای مودم‌هایی که از اپراتور قبلی خارج می‌شوند، ابتدا CWMP را خاموش/بازتخصیص کنید.';
                $lines[] = '- فایل XML باید کاملاً معتبر بماند؛ پلاگین قبل از جایگزینی، صحت gzip و وجود مقادیر کلیدی را روی مودم کنترل می‌کند.';
                $lines[] = '- رمزهای ذخیره‌شده روی مودم (مثل رمز PPP و ACS) به‌صورت رمزشده نگهداری می‌شوند؛ اگر فیلد رمز در پروفایل خالی بماند، رمز فعلی مودم حفظ می‌شود.';
                $lines[] = '- در چند دقیقه اول بعد از بوت، فایل hw_ctree.xml ممکن است در قالب دودویی خود دستگاه باشد؛ پلاگین خودکار از hw_ctree_bak.xml استفاده می‌کند.';
                return implode( "\n", $lines );
        }

        /**
         * ثبت مدل شناخته‌شده (Zoltrix HG8120C) در نصب تازه — بر پایه داده واقعی
         * استخراج‌شده از مودم آزمایشی. فقط اگر جدول مدل‌ها خالی باشد اجرا می‌شود.
         */
        public static function seed_default_models() {
                global $wpdb;
                $t = $wpdb->prefix . Configrator_DB::MODELS_TABLE;
                $count = (int) $wpdb->get_var( "SELECT COUNT(*) FROM {$t}" );
                if ( $count > 0 ) {
                        // مهاجرت: اگر مدل seed قبلی اسکیمای قدیمی (بدون فیلدهای یارا) دارد،
                        // اسکیما/مستندات آن با نسخه جدید بازسازی می‌شود (یک‌بار).
                        $existing = Configrator_DB::get_model_by_base( 'HG8120C' );
                        if ( $existing && false === strpos( (string) $existing['schema_json'], 'ex_service' ) ) {
                                self::refresh_seed_model( (int) $existing['id'] );
                                // پروفایل یارای همین مدل با فیلدهای تازه همگام می‌شود.
                                Configrator_Yara::ensure_default_profile( (int) $existing['id'] );
                        }
                        // مهاجرت v0.11.0 — مدل دوم (ZG1200-E1) به نصب‌های موجود هم اضافه می‌شود.
                        if ( ! Configrator_DB::get_model_by_base( 'ZG1200-E1' ) ) {
                                self::upsert_zg1200e1_model();
                                Configrator_Plugin::log( 'seed model ZG1200-E1 added (v0.11.0 migration)' );
                        }
                        return;
                }

                self::upsert_seed_model();
                self::upsert_zg1200e1_model();
        }

        /**
         * ساخت/به‌روزرسانی مدل seed دوم (ZG1200-E1) — کالبدشکافی زنده از طریق پل
         * میدانی ۲۰۲۶-۱۰-۰۷: ترمینال GPON با پلتفرم هوآوی (Dopra/HULK2)، بدون وایفای.
         */
        private static function upsert_zg1200e1_model() {
                if ( Configrator_DB::get_model_by_base( 'ZG1200-E1' ) ) {
                        return; // همین حالا موجود است — دست‌نخورده.
                }
                $tr069 = array(
                        'EnableCWMP'                => '0',
                        'URL'                       => 'http://yaraacs.tci.ir:7547',
                        'Username'                  => 'yaraacs',
                        'ConnectionRequestUsername' => 'yaraacs',
                        'PeriodicInformInterval'    => '30',
                );
                $wans  = array(
                        array( 'instance' => '1', 'type' => 'PPPoE', 'service' => 'INTERNET', 'vlan' => '800', 'pri' => '0', 'enable' => '1', 'user' => '' ),
                        array( 'instance' => '2', 'type' => 'IP', 'service' => 'VOIP', 'vlan' => '700', 'pri' => '5', 'enable' => '1', 'user' => '' ),
                );
                $schema = self::build_schema( $tr069, $wans, false );
                $docs   = self::build_docs(
                        array( 'model' => 'ZG1200-E1', 'hw' => '8B7.A', 'sw' => 'V3R017C10S125' ),
                        $tr069,
                        $wans,
                        false
                );
                $docs .= "\n\n### ۷) نکته پلتفرم (کالبدشکافی زنده ۲۰۲۶-۱۰-۰۷)\n"
                        . "- این مدل با نام تجاری «Internet Box 1000» عرضه می‌شود اما پلتفرم آن **هوآوی** است (بنر تلنت Huawei Home Gateway، هسته EchoLife_WAP 3.10.53-HULK2، پردازنده Hisilicon A9).\n"
                        . "- دسترسی: telnet root/admin → پرامپت WAP> → su (بدون رمز) → shell — دقیقاً هم‌ساخت HG8120C.\n"
                        . "- کانفیگ: /mnt/jffs2/hw_ctree.xml و hw_ctree_bak.xml (فرمت بومی 01 00 00 00 + AES)؛ مسیر نوشتن gzip ساده همان خانواده است.\n"
                        . "- سریال نمونه آزمایشی: 48575443C15FFC65 (پیشوند HWTC) — display sn کار می‌کند.\n"
                        . "- **این مدل وایفای ندارد** (نبود WLANConfiguration در درخت؛ mtdهای wifi_param موجود ولی بلااستفاده).\n"
                        . "- ابزار cfgtool روی این فریمور فقط Usage چاپ می‌کند و عملاً غیرفعال است (همه شکل‌های دستور تست شد).\n";

                Configrator_DB::save_model( array(
                        'slug'          => 'zg1200-e1',
                        'brand'         => 'Internet Box',
                        'base_model'    => 'ZG1200-E1',
                        'display_name'  => 'Internet Box ZG1200-E1',
                        'wifi'          => 0,
                        'engine'        => 'huawei_igd_xml',
                        'config_main'   => '/mnt/jffs2/hw_ctree.xml',
                        'config_backup' => '/mnt/jffs2/hw_ctree_bak.xml',
                        'sw_hint'       => 'V3R017C10S125',
                        'schema_json'   => $schema,
                        'docs'          => $docs,
                ) );
        }

        /**
         * ساخت/به‌روزرسانی مدل seed مرجع (Zoltrix HG8120C) با اسکیمای نسخه فعلی.
         */
        private static function upsert_seed_model() {
                $tr069 = array(
                        'EnableCWMP'             => '0',
                        'URL'                    => 'http://yaraacs.tci.ir:7547',
                        'Username'               => 'yaraacs',
                        'ConnectionRequestUsername' => 'yaraacs',
                        'PeriodicInformInterval' => '30',
                );
                $wans  = array(
                        array( 'instance' => '1', 'type' => 'PPPoE', 'service' => 'INTERNET', 'vlan' => '800', 'pri' => '0', 'enable' => '1', 'user' => '' ),
                        array( 'instance' => '2', 'type' => 'IP', 'service' => 'VOIP', 'vlan' => '700', 'pri' => '5', 'enable' => '1', 'user' => '' ),
                );
                $schema = self::build_schema( $tr069, $wans, false );
                $docs   = self::build_docs(
                        array( 'model' => 'HG8120C', 'hw' => '1326.A', 'sw' => 'V3R018C10S100' ),
                        $tr069,
                        $wans,
                        false
                );
                $docs .= "\n\n### ۷) نکته برند\n- این مدل با برند **Zoltrix** عرضه می‌شود اما پلتفرم آن هوآوی (HG8120C GPON، Dopra Linux) است؛ همه دستورات خانواده WAP هوآوی روی آن کار می‌کند.\n- کانفیگ نمونه واقعی این واحد شامل WAN اینترنت PPPoE با VLAN 800 (متصل به LAN1 و LAN2) و WAN صوت DHCP با VLAN 700 بوده است.\n";

                Configrator_DB::save_model( array(
                        'slug'          => 'hg8120c',
                        'brand'         => 'Zoltrix',
                        'base_model'    => 'HG8120C',
                        'display_name'  => 'Zoltrix HG8120C',
                        'wifi'          => 0,
                        'engine'        => 'huawei_igd_xml',
                        'config_main'   => '/mnt/jffs2/hw_ctree.xml',
                        'config_backup' => '/mnt/jffs2/hw_ctree_bak.xml',
                        'sw_hint'       => 'V3R018C10S100',
                        'schema_json'   => $schema,
                        'docs'          => $docs,
                ) );
        }

        /**
         * بازسازی اسکیمای مدل seed موجود با حفظ شناسه (مسیر مهاجرت ارتقا).
         */
        private static function refresh_seed_model( $model_id ) {
                $current = Configrator_DB::get_model( $model_id );
                if ( ! $current ) {
                        return;
                }
                $tr069 = array(
                        'EnableCWMP'             => '0',
                        'URL'                    => 'http://yaraacs.tci.ir:7547',
                        'Username'               => 'yaraacs',
                        'ConnectionRequestUsername' => 'yaraacs',
                        'PeriodicInformInterval' => '30',
                );
                $wans  = array(
                        array( 'instance' => '1', 'type' => 'PPPoE', 'service' => 'INTERNET', 'vlan' => '800', 'pri' => '0', 'enable' => '1', 'user' => '' ),
                        array( 'instance' => '2', 'type' => 'IP', 'service' => 'VOIP', 'vlan' => '700', 'pri' => '5', 'enable' => '1', 'user' => '' ),
                );
                $schema = self::build_schema( $tr069, $wans, ( '1' === (string) $current['wifi'] ) );
                Configrator_DB::save_model( array(
                        'id'            => (int) $model_id,
                        'slug'          => $current['slug'],
                        'brand'         => $current['brand'],
                        'base_model'    => $current['base_model'],
                        'display_name'  => $current['display_name'],
                        'wifi'          => $current['wifi'],
                        'engine'        => $current['engine'],
                        'config_main'   => $current['config_main'],
                        'config_backup' => $current['config_backup'],
                        'sw_hint'       => $current['sw_hint'],
                        'schema_json'   => $schema,
                        'docs'          => $current['docs'],
                ) );
                Configrator_Plugin::log( 'seed model schema refreshed (yara fields migration): id=' . $model_id );
        }
}
