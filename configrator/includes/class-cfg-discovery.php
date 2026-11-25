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
        public static function build_schema( $tr069, $wans, $has_wifi, $voice_ports = 1 ) {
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
                                array( 'id' => 'ex_service', 'label' => 'سرویس‌های تکمیلی (X_HW_ExServiceList)', 'type' => 'text', 'value' => (string) ( $w['ex_service'] ?? '' ), 'hint' => 'مثلاً TR069_VOIP_IPTV_INTERNET برای WAN سرویس کامل یارا — مسیر وب آن را به TR069_VOIP_INTERNET (تنها گزینهٔ معتبر UI) نرمال می‌کند' ),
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

                // v0.12.0 — همهٔ بخش‌های پنل مدیریتی مودم (صوت، LAN، زمان، سرویس‌ها).
                // v0.16.0 — مدل‌های دوپورت تلفن (voice_ports>=2) فیلدهای TEL2 را هم می‌گیرند.
                $groups = array_merge( $groups, self::static_groups( $voice_ports ) );

                return array(
                        'engine' => 'huawei_igd_xml',
                        'groups' => $groups,
                );
        }

        /**
         * گروه‌های ثابت اسکیما (v0.12.0) — صوت/SIP، LAN/DHCP، زمان/NTP و سرویس‌های سیستمی.
         * نام attributeها مستقیماً از درخت کانفیگ واقعی استخراج شده است؛ کلیدهای «map»
         * مستقیم به کلیدهای رِسیپی (set_voice/set_lan/set_time/set_system) می‌روند.
         *
         * v0.16.0 — پارامتر $voice_ports: مدل‌های «دو پورت تلفن» (POTS) مثل ZG1200-E1
         * و HG8245H فیلدهای خط دوم (TEL2) را هم در همین گروه می‌گیرند؛ سرورهای SIP
         * بین دو خط مشترک‌اند (سطح VoiceProfile) و هر خط فقط اعتبارنامه/شمارهٔ خودش
         * را دارد (سطح LineInstance — اولین درخت واقعی = TEL1، دومین = TEL2).
         *
         * @param int $voice_ports تعداد پورت‌های تلفن فیزیکی مدل (پیش‌فرض ۱).
         * @return array
         */
        public static function static_groups( $voice_ports = 1 ) {
                $groups = array();

                // ---- صوت (SIP / تلفن) ----
                $voice_desc = 'سرورهای SIP، اعتبارنامهٔ خط تلفن، کُدک و امکانات تماس. فیلدهای خالی حفظ می‌شوند.';
                if ( $voice_ports >= 2 ) {
                        $voice_desc .= ' این مدل «دو خروجی تلفن» دارد — تنظیمات خط دوم (TEL2) هم در ادامهٔ همین گروه آمده است؛ سرورهای SIP بین دو خط مشترک است.';
                }
                $groups[] = array(
                        'id'          => 'voice',
                        'title'       => 'تنظیمات صوت (SIP / تلفن)',
                        'description' => $voice_desc,
                        'field_types' => array(
                                'enable' => 'bool', 'proxy_port' => 'number', 'proxy2_port' => 'number',
                                'registrar_port' => 'number', 'outbound_proxy_port' => 'number',
                                'reg_period' => 'number', 'reg_retry' => 'number',
                                'dscp' => 'number', 'rtp_dscp' => 'number', 'digitmap_enable' => 'bool',
                                'caller_id' => 'bool', 'call_waiting' => 'bool', 'hotline_enable' => 'bool',
                                'line2_enable' => 'bool', 'caller_id2' => 'bool',
                                'call_waiting2' => 'bool', 'hotline_enable2' => 'bool',
                        ),
                        'map'         => array(
                                'enable' => 'enable', 'phone_number' => 'phone_number',
                                'auth_user' => 'auth_user', 'auth_pass' => 'auth_pass', 'uri' => 'uri',
                                'proxy' => 'proxy', 'proxy_port' => 'proxy_port',
                                'proxy_transport' => 'proxy_transport', 'proxy2' => 'proxy2',
                                'proxy2_port' => 'proxy2_port', 'registrar' => 'registrar',
                                'registrar_port' => 'registrar_port', 'outbound_proxy' => 'outbound_proxy',
                                'outbound_proxy_port' => 'outbound_proxy_port', 'ua_domain' => 'ua_domain',
                                'reg_period' => 'reg_period', 'reg_retry' => 'reg_retry',
                                'dtmf' => 'dtmf', 'region' => 'region',
                                'digitmap_enable' => 'digitmap_enable', 'digitmap' => 'digitmap',
                                'dscp' => 'dscp', 'rtp_dscp' => 'rtp_dscp', 'codec' => 'codec',
                                'caller_id' => 'caller_id', 'call_waiting' => 'call_waiting',
                                'hotline_enable' => 'hotline_enable', 'hotline_number' => 'hotline_number',
                        ),
                        'fields'      => array(
                                array( 'id' => 'enable', 'label' => 'خط تلفن فعال باشد', 'type' => 'bool', 'value' => '1' ),
                                array( 'id' => 'phone_number', 'label' => 'شماره تلفن (Directory Number)', 'type' => 'text', 'value' => '' ),
                                array( 'id' => 'auth_user', 'label' => 'نام کاربری احراز هویت SIP خط', 'type' => 'text', 'value' => '' ),
                                array( 'id' => 'auth_pass', 'label' => 'رمز احراز هویت SIP خط', 'type' => 'secret', 'value' => '', 'hint' => 'خالی = حفظ مقدار فعلی مودم' ),
                                array( 'id' => 'uri', 'label' => 'URI خط SIP', 'type' => 'text', 'value' => '' ),
                                array( 'id' => 'proxy', 'label' => 'سرور SIP Proxy', 'type' => 'text', 'value' => '' ),
                                array( 'id' => 'proxy_port', 'label' => 'پورت Proxy', 'type' => 'number', 'value' => '5060' ),
                                array( 'id' => 'proxy_transport', 'label' => 'ترنسپورت Proxy', 'type' => 'select', 'options' => array( 'UDP', 'TCP', 'TLS' ), 'value' => 'UDP' ),
                                array( 'id' => 'proxy2', 'label' => 'سرور Proxy دوم', 'type' => 'text', 'value' => '' ),
                                array( 'id' => 'proxy2_port', 'label' => 'پورت Proxy دوم', 'type' => 'number', 'value' => '5060' ),
                                array( 'id' => 'registrar', 'label' => 'سرور Registrar', 'type' => 'text', 'value' => '' ),
                                array( 'id' => 'registrar_port', 'label' => 'پورت Registrar', 'type' => 'number', 'value' => '5060' ),
                                array( 'id' => 'outbound_proxy', 'label' => 'Outbound Proxy', 'type' => 'text', 'value' => '' ),
                                array( 'id' => 'outbound_proxy_port', 'label' => 'پورت Outbound Proxy', 'type' => 'number', 'value' => '5060' ),
                                array( 'id' => 'ua_domain', 'label' => 'دامنه User Agent', 'type' => 'text', 'value' => '' ),
                                array( 'id' => 'reg_period', 'label' => 'مدت ثبت‌نام (ثانیه)', 'type' => 'number', 'value' => '600' ),
                                array( 'id' => 'reg_retry', 'label' => 'فاصله تلاش مجدد ثبت‌نام (ثانیه)', 'type' => 'number', 'value' => '30' ),
                                array( 'id' => 'dtmf', 'label' => 'روش DTMF', 'type' => 'select', 'options' => array( 'RFC2833', 'InBand' ), 'value' => 'RFC2833' ),
                                array( 'id' => 'region', 'label' => 'منطقه (Region)', 'type' => 'text', 'value' => 'IR' ),
                                array( 'id' => 'digitmap_enable', 'label' => 'DigitMap فعال باشد', 'type' => 'bool', 'value' => '1' ),
                                array( 'id' => 'digitmap', 'label' => 'الگوی DigitMap (خالی = پیش‌فرض مودم)', 'type' => 'text', 'value' => '' ),
                                array( 'id' => 'dscp', 'label' => 'DSCP سیگنال SIP', 'type' => 'number', 'value' => '26' ),
                                array( 'id' => 'rtp_dscp', 'label' => 'DSCP رسانه RTP', 'type' => 'number', 'value' => '46' ),
                                array( 'id' => 'codec', 'label' => 'کُدک پیش‌فرض', 'type' => 'select', 'options' => array( 'G.711ALaw', 'G.711MuLaw', 'G.729' ), 'value' => 'G.711ALaw' ),
                                array( 'id' => 'caller_id', 'label' => 'نمایش شماره تماس‌گیرنده (Caller ID)', 'type' => 'bool', 'value' => '1' ),
                                array( 'id' => 'call_waiting', 'label' => 'انتظار مکالمه', 'type' => 'bool', 'value' => '1' ),
                                array( 'id' => 'hotline_enable', 'label' => 'هات‌لاین فعال باشد', 'type' => 'bool', 'value' => '0' ),
                                array( 'id' => 'hotline_number', 'label' => 'شماره هات‌لاین', 'type' => 'text', 'value' => '' ),
                        ),
                );

                // v0.16.0 — خط تلفن دوم (TEL2) فقط برای مدل‌های دوپورت (ZG1200-E1، HG8245H).
                // v0.16.1 — کلیدهای map خط دوم هم فقط در نسخهٔ دوپورت قرار می‌گیرند
                // (قبلاً map همیشه دوپورت بود و اسکیمای تک‌پورت drift می‌کرد).
                if ( $voice_ports >= 2 ) {
                        $voice = &$groups[0];
                        $voice['map'] += array(
                                'line2_enable' => 'line2_enable', 'phone_number2' => 'phone_number2',
                                'auth_user2' => 'auth_user2', 'auth_pass2' => 'auth_pass2', 'uri2' => 'uri2',
                                'caller_id2' => 'caller_id2', 'call_waiting2' => 'call_waiting2',
                                'hotline_enable2' => 'hotline_enable2', 'hotline_number2' => 'hotline_number2',
                        );
                        $voice['fields'] = array_merge( $voice['fields'], array(
                                array( 'id' => 'line2_enable', 'label' => 'خط تلفن ۲ (TEL2) فعال باشد', 'type' => 'bool', 'value' => '0', 'hint' => 'خط دوم مودم‌های دوپورت؛ برای مشترک دوم فعال کنید' ),
                                array( 'id' => 'phone_number2', 'label' => 'شماره تلفن خط ۲ (Directory Number)', 'type' => 'text', 'value' => '' ),
                                array( 'id' => 'auth_user2', 'label' => 'نام کاربری احراز هویت SIP خط ۲', 'type' => 'text', 'value' => '' ),
                                array( 'id' => 'auth_pass2', 'label' => 'رمز احراز هویت SIP خط ۲', 'type' => 'secret', 'value' => '', 'hint' => 'خالی = حفظ مقدار فعلی مودم' ),
                                array( 'id' => 'uri2', 'label' => 'URI خط SIP ۲', 'type' => 'text', 'value' => '' ),
                                array( 'id' => 'caller_id2', 'label' => 'نمایش شماره تماس‌گیرنده (خط ۲)', 'type' => 'bool', 'value' => '1' ),
                                array( 'id' => 'call_waiting2', 'label' => 'انتظار مکالمه (خط ۲)', 'type' => 'bool', 'value' => '1' ),
                                array( 'id' => 'hotline_enable2', 'label' => 'هات‌لاین فعال باشد (خط ۲)', 'type' => 'bool', 'value' => '0' ),
                                array( 'id' => 'hotline_number2', 'label' => 'شماره هات‌لاین (خط ۲)', 'type' => 'text', 'value' => '' ),
                        ) );
                        unset( $voice );
                }

                // ---- LAN (IP محلی + DHCP) ----
                $groups[] = array(
                        'id'          => 'lan',
                        'title'       => 'تنظیمات LAN (IP محلی و DHCP)',
                        'description' => 'آدرس IP خود مودم در شبکه محلی، محدوده DHCP و DNS اختصاصی.',
                        'field_types' => array( 'dhcp_enable' => 'bool', 'dhcp_lease' => 'number' ),
                        'map'         => array(
                                'lan_ip' => 'lan_ip', 'lan_mask' => 'lan_mask',
                                'dhcp_enable' => 'dhcp_enable', 'dhcp_min' => 'dhcp_min',
                                'dhcp_max' => 'dhcp_max', 'dhcp_lease' => 'dhcp_lease',
                                'lan_dns' => 'lan_dns', 'lan_domain' => 'lan_domain',
                        ),
                        'fields'      => array(
                                array( 'id' => 'lan_ip', 'label' => 'آدرس IP مودم در شبکه محلی', 'type' => 'text', 'value' => '192.168.100.1' ),
                                array( 'id' => 'lan_mask', 'label' => 'Subnet Mask شبکه محلی', 'type' => 'text', 'value' => '255.255.255.0' ),
                                array( 'id' => 'dhcp_enable', 'label' => 'سرور DHCP فعال باشد', 'type' => 'bool', 'value' => '1' ),
                                array( 'id' => 'dhcp_min', 'label' => 'شروع محدوده DHCP', 'type' => 'text', 'value' => '192.168.100.2' ),
                                array( 'id' => 'dhcp_max', 'label' => 'پایان محدوده DHCP', 'type' => 'text', 'value' => '192.168.100.254' ),
                                array( 'id' => 'dhcp_lease', 'label' => 'مدت اجاره DHCP (ثانیه)', 'type' => 'number', 'value' => '86400' ),
                                array( 'id' => 'lan_dns', 'label' => 'DNS اختصاصی LAN (با کاما)', 'type' => 'text', 'value' => '', 'hint' => 'خالی = DNS از WAN' ),
                                array( 'id' => 'lan_domain', 'label' => 'نام دامنه محلی', 'type' => 'text', 'value' => '' ),
                        ),
                );

                // ---- زمان / NTP ----
                $groups[] = array(
                        'id'          => 'time',
                        'title'       => 'تنظیمات زمان (NTP)',
                        'description' => 'سرورهای زمان، منطقهٔ زمانی و فاصله همگام‌سازی.',
                        'field_types' => array( 'ntp_enable' => 'bool', 'ntp_interval' => 'number' ),
                        'map'         => array(
                                'ntp_enable' => 'ntp_enable', 'ntp_server1' => 'ntp_server1',
                                'ntp_server2' => 'ntp_server2', 'ntp_server3' => 'ntp_server3',
                                'tz' => 'tz', 'tz_name' => 'tz_name', 'ntp_interval' => 'ntp_interval',
                        ),
                        'fields'      => array(
                                array( 'id' => 'ntp_enable', 'label' => 'همگام‌سازی زمان فعال باشد', 'type' => 'bool', 'value' => '0' ),
                                array( 'id' => 'ntp_server1', 'label' => 'سرور زمان ۱', 'type' => 'text', 'value' => '' ),
                                array( 'id' => 'ntp_server2', 'label' => 'سرور زمان ۲', 'type' => 'text', 'value' => '' ),
                                array( 'id' => 'ntp_server3', 'label' => 'سرور زمان ۳', 'type' => 'text', 'value' => '' ),
                                array( 'id' => 'tz', 'label' => 'منطقهٔ زمانی (مثلاً +03:30)', 'type' => 'text', 'value' => '' ),
                                array( 'id' => 'tz_name', 'label' => 'نام منطقهٔ زمانی', 'type' => 'text', 'value' => '' ),
                                array( 'id' => 'ntp_interval', 'label' => 'فاصله همگام‌سازی (ثانیه)', 'type' => 'number', 'value' => '86400' ),
                        ),
                );

                // ---- سرویس‌های سیستمی ----
                $groups[] = array(
                        'id'          => 'system',
                        'title'       => 'سرویس‌های سیستمی (UPnP، تلنت، ALG)',
                        'description' => 'سرویس‌های سطح سیستم مودم. تغییر تلنت می‌تواند دسترسی مدیریت را قطع کند — با احتیاط.',
                        'field_types' => array(
                                'upnp_enable' => 'bool', 'telnet_enable' => 'bool', 'telnet_port' => 'number',
                                'alg_sip' => 'bool', 'alg_h323' => 'bool', 'alg_rtsp' => 'bool',
                                'alg_ftp' => 'bool', 'alg_l2tp' => 'bool', 'alg_ipsec' => 'bool',
                                'alg_pptp' => 'bool', 'alg_tftp' => 'bool',
                        ),
                        'map'         => array(
                                'upnp_enable' => 'upnp_enable', 'telnet_enable' => 'telnet_enable',
                                'telnet_port' => 'telnet_port', 'alg_sip' => 'alg_sip',
                                'alg_h323' => 'alg_h323', 'alg_rtsp' => 'alg_rtsp', 'alg_ftp' => 'alg_ftp',
                                'alg_l2tp' => 'alg_l2tp', 'alg_ipsec' => 'alg_ipsec',
                                'alg_pptp' => 'alg_pptp', 'alg_tftp' => 'alg_tftp',
                        ),
                        'fields'      => array(
                                array( 'id' => 'upnp_enable', 'label' => 'UPnP فعال باشد', 'type' => 'bool', 'value' => '0' ),
                                array( 'id' => 'telnet_enable', 'label' => 'دسترسی تلنت فعال باشد', 'type' => 'bool', 'value' => '1' ),
                                array( 'id' => 'telnet_port', 'label' => 'پورت تلنت', 'type' => 'number', 'value' => '23' ),
                                array( 'id' => 'alg_sip', 'label' => 'ALG سیپ (SIP ALG)', 'type' => 'bool', 'value' => '1' ),
                                array( 'id' => 'alg_h323', 'label' => 'ALG H.323', 'type' => 'bool', 'value' => '1' ),
                                array( 'id' => 'alg_rtsp', 'label' => 'ALG RTSP', 'type' => 'bool', 'value' => '1' ),
                                array( 'id' => 'alg_ftp', 'label' => 'ALG FTP', 'type' => 'bool', 'value' => '1' ),
                                array( 'id' => 'alg_l2tp', 'label' => 'ALG L2TP', 'type' => 'bool', 'value' => '1' ),
                                array( 'id' => 'alg_ipsec', 'label' => 'ALG IPsec', 'type' => 'bool', 'value' => '1' ),
                                array( 'id' => 'alg_pptp', 'label' => 'ALG PPTP', 'type' => 'bool', 'value' => '1' ),
                                array( 'id' => 'alg_tftp', 'label' => 'ALG TFTP', 'type' => 'bool', 'value' => '1' ),
                        ),
                );

                // ---- اطلاعات دستگاه (v0.22.0) ----
                // Custom Info مودم از پروفایل: پیشفرض TPPTC؛ در اعمال پروفایل روی
                // درخت مودم نوشته می‌شود و بعد از ریبوت در Device Information دیده می‌شود.
                $groups[] = array(
                        'id'          => 'device',
                        'title'       => 'اطلاعات دستگاه (Custom Info)',
                        'description' => 'متن Custom Info مودم — هنگام اعمال پروفایل روی مودم نوشته می‌شود (پیشفرض: TPPTC). خالی = بدون تغییر.',
                        'field_types' => array(),
                        'map'         => array( 'custom_info' => 'custom_info' ),
                        'fields'      => array(
                                array( 'id' => 'custom_info', 'label' => 'متن Custom Info', 'type' => 'text', 'value' => 'TPPTC',
                                       'hint' => 'حداکثر ۶۳ نویسه؛ فارسی پذیرفته می‌شود؛ خالی = بدون تغییر' ),
                        ),
                );

                return $groups;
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
        /**
         * v0.21.0 — گیت نسخه‌ای برای seed مدل‌ها: با هر تغییر نسخهٔ پلاگین یک
         * بار اجرا می‌شود، از هر مسیری (admin یا REST sync).
         * ریشه‌یابی میدانی 2026-11-25: seed فقط به admin_init گره خورده بود؛
         * سایتِ به‌روز شده اما بدون بازدید wp-admin، مدل RMD-11H را هرگز
         * نساخته بود → اپ با مدل پیش‌فرض HG8245H کار می‌کرد و Custom Info
         * همیشه «unsupported» می‌شد و مودم COMMON می‌ماند.
         *
         * @return void
         */
        public static function ensure_seed_current() {
                $last = (string) get_option( 'configrator_seed_version', '' );
                if ( '' !== $last && $last === CONFIGRATOR_VERSION ) {
                        return;
                }
                self::seed_default_models();
                update_option( 'configrator_seed_version', CONFIGRATOR_VERSION, false );
        }

        public static function seed_default_models() {
                global $wpdb;
                $t = $wpdb->prefix . Configrator_DB::MODELS_TABLE;
                $count = (int) $wpdb->get_var( "SELECT COUNT(*) FROM {$t}" );                if ( $count > 0 ) {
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
                        // مهاجرت v0.13.0 — مدل سوم (NZT-8120C) به نصب‌های موجود هم اضافه می‌شود.
                        if ( ! Configrator_DB::get_model_by_base( 'NZT-8120C' ) ) {
                                self::upsert_nzt8120c_model();
                                Configrator_Plugin::log( 'seed model NZT-8120C added (v0.13.0 migration)' );
                        }
                        // مهاجرت v0.14.0 — مدل چهارم (HG8585L) به نصب‌های موجود هم اضافه می‌شود.
                        if ( ! Configrator_DB::get_model_by_base( 'HG8585L' ) ) {
                                self::upsert_hg8585l_model();
                                Configrator_Plugin::log( 'seed model HG8585L added (v0.14.0 migration)' );
                        }
                        // مهاجرت v0.15.0 — مدل پنجم (HG8245H؛ اولین مدل WiFiدار) به نصب‌های موجود.
                        if ( ! Configrator_DB::get_model_by_base( 'HG8245H' ) ) {
                                self::upsert_hg8245h_model();
                                Configrator_Plugin::log( 'seed model HG8245H added (v0.15.0 migration)' );
                        }
                        // مهاجرت v0.19.0 — مدل ششم (RMD-11H؛ بازبرند سخت‌افزار HG8585L).
                        if ( ! Configrator_DB::get_model_by_base( 'RMD-11H' ) ) {
                                self::upsert_rmd11h_model();
                                Configrator_Plugin::log( 'seed model RMD-11H added (v0.19.0 migration)' );
                        }
                        // مهاجرت v0.12.0 — گروه‌های صوت/LAN/زمان/سرویس‌ها به اسکیمای همهٔ مدل‌های
                        // موجود (seed و شناسایی‌شده) اضافه می‌شود؛ گروه‌های موجود دست‌نخورده می‌مانند.
                        self::migrate_v012_groups();
                        // مهاجرت v0.16.0 — فیلدهای خط تلفن دوم (TEL2) برای مدل‌های دوپورت.
                        self::migrate_v016_voice2();
                        // مهاجرت v0.16.1 — پالایش پروفایل‌های «یارا (پیش‌فرض)»: حذف بقایای
                        // voice/lan/time/system (تنظیمات یارایی پیش‌فرض فقط دو WAN + TR-069 است).
                        self::migrate_v017_yara_purge();
                        // مهاجرت v0.22.0 — گروه device (Custom Info، پیشفرض TPPTC) به
                        // اسکیمای همهٔ مدل‌های موجود + پرشدن کلید غایب در پروفایل یارا.
                        self::migrate_v022_device();
                        return;
                }

                self::upsert_seed_model();
                self::upsert_zg1200e1_model();
                self::upsert_nzt8120c_model();
                self::upsert_hg8585l_model();
                self::upsert_hg8245h_model();
                self::upsert_rmd11h_model();
        }

        /**
         * مهاجرت v0.16.0: فیلدهای خط تلفن دوم (TEL2) برای مدل‌های «دو پورت تلفن».
         *
         * مدل‌های دوپورت (ZG1200-E1 طبق تأیید میدانی کاربر، HG8245H طبق vspa زنده)
         * اگر اسکیمای ذخیره‌شده‌شان گروه voice بدون فیلدهای line2_* دارد، همان گروه
         * با نسخهٔ تازهٔ static_groups(2) جایگزین می‌شود (گروه صوت عمودی و ثابت است؛
         * هیچ دادهٔ اختصاصی مدل داخل آن نیست) و پروفایل یارا کلیدهای غایب را پر
         * می‌کند (ویرایش مدیر حفظ می‌ماند — فقط کلیدهای غایب اضافه می‌شوند).
         */
        public static function migrate_v016_voice2() {
                $dual = array( 'ZG1200-E1', 'HG8245H' );
                $changed = 0;
                foreach ( $dual as $base ) {
                        $m = Configrator_DB::get_model_by_base( $base );
                        if ( ! $m ) {
                                continue;
                        }
                        $schema = json_decode( (string) ( $m['schema_json'] ?? '' ), true );
                        if ( ! is_array( $schema ) ) {
                                continue;
                        }
                        $found = false;
                        foreach ( ( $schema['groups'] ?? array() ) as $i => $g ) {
                                if ( ( $g['id'] ?? '' ) !== 'voice' ) {
                                        continue;
                                }
                                $found = true;
                                if ( isset( $g['map']['line2_enable'] ) ) {
                                        break; // اسکیما از قبل دوپورت است.
                                }
                                foreach ( self::static_groups( 2 ) as $ng ) {
                                        if ( ( $ng['id'] ?? '' ) === 'voice' ) {
                                                $schema['groups'][ $i ] = $ng;
                                                break;
                                        }
                                }
                                break;
                        }
                        if ( ! $found ) {
                                continue;
                        }
                        Configrator_DB::save_model( array(
                                'id'            => (int) $m['id'],
                                'slug'          => $m['slug'],
                                'brand'         => $m['brand'],
                                'base_model'    => $m['base_model'],
                                'display_name'  => $m['display_name'],
                                'wifi'          => $m['wifi'],
                                'engine'        => $m['engine'],
                                'config_main'   => $m['config_main'],
                                'config_backup' => $m['config_backup'],
                                'sw_hint'       => $m['sw_hint'],
                                'schema_json'   => $schema,
                                'docs'          => $m['docs'],
                        ) );
                        Configrator_Yara::ensure_default_profile( (int) $m['id'] );
                        $changed++;
                }
                if ( $changed ) {
                        Configrator_Plugin::log( "v0.16.0 schema migration: TEL2 (second POTS line) fields added to {$changed} dual-port model(s)" );
                }
        }

        /**
         * مهاجرت v0.16.1: پالایش پروفایل‌های «یارا (پیش‌فرض)» روی نصب‌های موجود.
         *
         * نسخه‌های 0.12 تا 0.16 مقادیر صوت (پروکسی SIP، فعال‌سازی خط تلفن، ...) و
         * LAN/زمان/سرویس‌ها را در پروفایل یارا seed می‌کردند؛ طبق دستور مالک پروژه،
         * تنظیمات یارایی پیش‌فرض فقط دو WAN + TR-069 است و نباید چیزی در voice تنظیم
         * شود. ensure_default_profile از این نسخه داده را هنگام هر ensure پالایش
         * می‌کند؛ این مهاجرت همان کار را برای نصب‌های موجود انجام می‌دهد (idempotent).
         */
        public static function migrate_v017_yara_purge() {
                // v0.16.1-b — ترمیم drift اسکیما: اگر اسکیمای یک مدل «تک‌پورت» (هر مدل
                // خارج از ZG1200-E1/HG8245H) گروه voice با فیلدهای line2_* داشته باشد
                // (بقایای آزمایش‌های 0.16.0 روی بعضی نصب‌ها)، با نسخهٔ تک‌پورت
                // static_groups(1) جایگزین می‌شود — فیلدهای خط دوم فقط برای مدل‌های
                // واقعاً دوپورت معنا دارند و در قالب batch هم ستون اضافه می‌ساختند.
                $dual = array( 'ZG1200-E1', 'HG8245H' );
                $repaired = 0;
                foreach ( (array) Configrator_DB::get_models() as $m ) {
                        if ( in_array( $m['base_model'], $dual, true ) ) {
                                continue;
                        }
                        $schema = json_decode( (string) ( $m['schema_json'] ?? '' ), true );
                        if ( ! is_array( $schema ) ) {
                                continue;
                        }
                        $found = false;
                        foreach ( ( $schema['groups'] ?? array() ) as $i => $g ) {
                                if ( ( $g['id'] ?? '' ) !== 'voice' ) {
                                        continue;
                                }
                                $found = true;
                                if ( ! isset( $g['map']['line2_enable'] ) ) {
                                        break; // سالم — تک‌پورت است.
                                }
                                foreach ( self::static_groups( 1 ) as $ng ) {
                                        if ( ( $ng['id'] ?? '' ) === 'voice' ) {
                                                $schema['groups'][ $i ] = $ng;
                                                break;
                                        }
                                }
                                Configrator_DB::save_model( array(
                                        'id'            => (int) $m['id'],
                                        'slug'          => $m['slug'],
                                        'brand'         => $m['brand'],
                                        'base_model'    => $m['base_model'],
                                        'display_name'  => $m['display_name'],
                                        'wifi'          => $m['wifi'],
                                        'engine'        => $m['engine'],
                                        'config_main'   => $m['config_main'],
                                        'config_backup' => $m['config_backup'],
                                        'sw_hint'       => $m['sw_hint'],
                                        'schema_json'   => $schema,
                                        'docs'          => $m['docs'],
                                ) );
                                Configrator_Yara::ensure_default_profile( (int) $m['id'] );
                                $repaired++;
                                break;
                        }
                }
                if ( $repaired ) {
                        Configrator_Plugin::log( "v0.16.1 migration: single-port voice schema repaired for {$repaired} model(s) (stray TEL2 fields removed)" );
                }
                // v0.16.1-a — پالایش پروفایل‌های یارا (حذف voice/lan/time/system).
                $n = Configrator_Yara::ensure_for_all_models();
                if ( $n ) {
                        Configrator_Plugin::log( "v0.16.1 migration: Yara default profile(s) purged of non-core groups (voice/lan/time/system) across {$n} model(s)" );
                }
        }

        /**
         * مهاجرت v0.12.0: افزودن گروه‌های ثابت جدید (voice/lan/time/system) به اسکیمای
         * هر مدل موجود که هنوز آن‌ها را ندارد. گروه‌های قبلی و دادهٔ پروفایل‌ها
         * دست‌نخورده می‌مانند؛ پروفایل یارا سپس کلیدهای تازه را پر می‌کند.
         */
        /**
         * مهاجرت v0.22.0: گروه «device» (Custom Info — پیشفرض TPPTC) به اسکیمای
         * همهٔ مدل‌های موجود اضافه می‌شود و پروفایل یارا کلید غایبش را می‌گیرد.
         * دقت: بازذخیرهٔ مدل بدون bundle_file — فایل کانفیگ مدل‌های آزمایشی
         * باقی می‌ماند (save_model فقط کلید صریح را می‌نویسد).
         */
        public static function migrate_v022_device() {
                $changed = 0;
                $group  = array(
                        'id'          => 'device',
                        'title'       => 'اطلاعات دستگاه (Custom Info)',
                        'description' => 'متن Custom Info مودم — هنگام اعمال پروفایل روی مودم نوشته می‌شود (پیشفرض: TPPTC). خالی = بدون تغییر.',
                        'field_types' => array(),
                        'map'         => array( 'custom_info' => 'custom_info' ),
                        'fields'      => array(
                                array( 'id' => 'custom_info', 'label' => 'متن Custom Info', 'type' => 'text', 'value' => 'TPPTC',
                                       'hint' => 'حداکثر ۶۳ نویسه؛ فارسی پذیرفته می‌شود؛ خالی = بدون تغییر' ),
                        ),
                );
                foreach ( (array) Configrator_DB::get_models() as $m ) {
                        $schema = json_decode( (string) ( $m['schema_json'] ?? '' ), true );
                        if ( ! is_array( $schema ) ) {
                                continue;
                        }
                        $have = array();
                        foreach ( ( $schema['groups'] ?? array() ) as $g ) {
                                $have[ $g['id'] ?? '' ] = true;
                        }
                        if ( isset( $have['device'] ) ) {
                                continue; // اسکیما تازه است.
                        }
                        $schema['groups'][] = $group;
                        Configrator_DB::save_model( array(
                                'id'            => (int) $m['id'],
                                'slug'          => $m['slug'],
                                'brand'         => $m['brand'],
                                'base_model'    => $m['base_model'],
                                'display_name'  => $m['display_name'],
                                'wifi'          => $m['wifi'],
                                'engine'        => $m['engine'],
                                'config_main'   => $m['config_main'],
                                'config_backup' => $m['config_backup'],
                                'sw_hint'       => $m['sw_hint'],
                                'schema_json'   => $schema,
                                'docs'          => $m['docs'],
                        ) );
                        // پروفایل یارا فقط کلیدهای «غایب» را پر می‌کند — device.custom_info=TPPTC.
                        Configrator_Yara::ensure_default_profile( (int) $m['id'] );
                        $changed++;
                }
                if ( $changed ) {
                        Configrator_Plugin::log( "v0.22.0 schema migration: device (Custom Info) group added to {$changed} model(s)" );
                }
        }

        public static function migrate_v012_groups() {                $changed = 0;
                foreach ( (array) Configrator_DB::get_models() as $m ) {
                        $schema = json_decode( (string) ( $m['schema_json'] ?? '' ), true );
                        if ( ! is_array( $schema ) ) {
                                continue;
                        }
                        $have = array();
                        foreach ( ( $schema['groups'] ?? array() ) as $g ) {
                                $have[ $g['id'] ?? '' ] = true;
                        }
                        if ( isset( $have['voice'] ) ) {
                                continue; // اسکیما تازه است.
                        }
                        foreach ( self::static_groups() as $g ) {
                                if ( ! isset( $have[ $g['id'] ] ) ) {
                                        $schema['groups'][] = $g;
                                }
                        }
                        Configrator_DB::save_model( array(
                                'id'            => (int) $m['id'],
                                'slug'          => $m['slug'],
                                'brand'         => $m['brand'],
                                'base_model'    => $m['base_model'],
                                'display_name'  => $m['display_name'],
                                'wifi'          => $m['wifi'],
                                'engine'        => $m['engine'],
                                'config_main'   => $m['config_main'],
                                'config_backup' => $m['config_backup'],
                                'sw_hint'       => $m['sw_hint'],
                                'schema_json'   => $schema,
                                'docs'          => $m['docs'],
                        ) );
                        // پروفایل یارا فقط کلیدهای «غایب» را پر می‌کند — ویرایش مدیر حفظ می‌شود.
                        Configrator_Yara::ensure_default_profile( (int) $m['id'] );
                        $changed++;
                }
                if ( $changed ) {
                        Configrator_Plugin::log( "v0.12.0 schema migration: voice/lan/time/system groups added to {$changed} model(s)" );
                }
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
                $schema = self::build_schema( $tr069, $wans, false, 2 );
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
                        . "- **این مدل دو خروجی تلفن (POTS) دارد** — TEL1 و TEL2؛ در baseline باندلی هر دو خط real LineInstance (PhyReferenceList 1 و 2) پیش‌تدارک شده و پروفایل‌ها فیلدهای خط ۲ (line2_*) را دارند (v0.16.0).\n"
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
         * ساخت/به‌روزرسانی مدل seed سوم (NZT-8120C) — کالبدشکافی زنده از طریق پل
         * میدانی ۲۰۲۶-۱۰-۰۸: بازبرند NZT از سخت‌افزار HG8120C (Dopra/HULK2)،
         * GPON CLASS B+، بدون وایفای، با پورت صوت (POTS).
         */
        private static function upsert_nzt8120c_model() {
                if ( Configrator_DB::get_model_by_base( 'NZT-8120C' ) ) {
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
                        array( 'model' => 'NZT-8120C', 'hw' => '1746.A', 'sw' => 'V3R017C10S120' ),
                        $tr069,
                        $wans,
                        false
                );
                $docs .= "\n\n### ۷) نکته پلتفرم (کالبدشکافی زنده ۲۰۲۶-۱۰-۰۸)\n"
                        . "- این مدل با برند **NZT** (وب: «Internet Box 1000») عرضه می‌شود اما پلتفرم آن **هوآوی HG8120C** است (بنر تلنت Huawei Home Gateway، هسته EchoLife_WAP 3.10.53-HULK2، Hisilicon A9، OUI یکسان 00259E؛ boardtype.cfg همین برد product=\"HG8120C\").\n"
                        . "- دسترسی: telnet root/admin → پرامپت WAP> → su (بدون رمز) → shell — دقیقاً هم‌ساخت HG8120C.\n"
                        . "- کانفیگ: /mnt/jffs2/hw_ctree.xml و hw_ctree_bak.xml و hw_default_ctree.xml هر سه در فرمت بومی 01 00 00 00 + AES (مثل ZG1200-E1)؛ مسیر نوشتن gzip ساده همان خانواده است.\n"
                        . "- سریال نمونه آزمایشی: 48575443308EF8AD (پیشوند HWTC) — display sn کار می‌کند؛ سخت‌افزار 1746.A، فریمور V3R017C10S120.\n"
                        . "- **این مدل وایفای ندارد** (نبود WLANConfiguration/رادیو؛ فایل‌های wifi_param موجود ولی بلااستفاده) و در عوض پورت **صوت (POTS)** دارد — فرآیند voice_h248sip فعال است.\n";

                $id = Configrator_DB::save_model( array(
                        'slug'          => 'nzt-8120c',
                        'brand'         => 'NZT',
                        'base_model'    => 'NZT-8120C',
                        'display_name'  => 'NZT 8120C (Internet Box)',
                        'wifi'          => 0,
                        'engine'        => 'huawei_igd_xml',
                        'config_main'   => '/mnt/jffs2/hw_ctree.xml',
                        'config_backup' => '/mnt/jffs2/hw_ctree_bak.xml',
                        'sw_hint'       => 'V3R017C10S120',
                        'schema_json'   => $schema,
                        'docs'          => $docs,
                ) );
                // پروفایل پیش‌فرض یارا بلافاصله (مثل جریان ذخیرهٔ مدل در AJAX) —
                // بدون انتظار برای نگهداری روزانه.
                try {
                        Configrator_Yara::ensure_default_profile( (int) $id );
                } catch ( Exception $e ) {
                        Configrator_Plugin::log( 'yara default profile failed for NZT-8120C: ' . $e->getMessage() );
                }
        }

        /**
         * ساخت/به‌روزرسانی مدل seed چهارم (HG8585L) — کالبدشکافی زنده از طریق پل
         * میدانی ۲۰۲۶-۱۰-۰۸: ترمینال GPON/EPON هوآوی (Dopra/HULK2)،
         * بدون وایفای، با پورت صوت (POTS).
         */
        private static function upsert_hg8585l_model() {
                if ( Configrator_DB::get_model_by_base( 'HG8585L' ) ) {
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
                        array( 'model' => 'HG8585L', 'hw' => '1746.A', 'sw' => 'V3R017C10S120' ),
                        $tr069,
                        $wans,
                        false
                );
                $docs .= "\n\n### ۷) نکته پلتفرم (کالبدشکافی زنده ۲۰۲۶-۱۰-۰۸)\n"
                        . "- این مدل هوآوی خالص است (بنر تلنت Huawei Home Gateway، OUI 00259E، هسته EchoLife_WAP 3.10.53-HULK2، BusyBox 1.18.4) و وب آن با برند اپراتور **«Internet Box 1000»** عرضه می‌شود؛ سخت‌افزار 1746.A، فریمور V3R017C10S120.\n"
                        . "- دسترسی: telnet root/admin → پرامپت WAP> → su (بدون رمز) → shell — دقیقاً هم‌ساخت HG8120C.\n"
                        . "- کانفیگ: /mnt/jffs2/hw_ctree.xml و hw_ctree_bak.xml و hw_default_ctree.xml هر سه در فرمت بومی 01 00 00 00 + AES (مثل ZG1200-E1/NZT)؛ مسیر نوشتن gzip ساده همان خانواده است. کلید AES در /etc/wap/aes_string یافت شده ولی الگوریتم کامل بومی باز است (برای نوشتن لازم نیست).\n"
                        . "- سریال نمونه آزمایشی: 48575443FF361763 (پیشوند HWTC) — display sn کار می‌کند.\n"
                        . "- **این مدل وایفای ندارد** (وب بدون wlan؛ mtdهای wifi_param موجود ولی بلااستفاده) و در عوض پورت **صوت (POTS)** دارد — فرآیند voice_h248sip فعال است.\n"
                        . "- /sbin/reboot اسکریپت شل است؛ نردبان ریبوت (shell reboot → CLI reset → busybox -f) پشتیبانی می‌شود.\n";

                $id = Configrator_DB::save_model( array(
                        'slug'          => 'hg8585l',
                        'brand'         => 'Huawei',
                        'base_model'    => 'HG8585L',
                        'display_name'  => 'Huawei HG8585L (Internet Box)',
                        'wifi'          => 0,
                        'engine'        => 'huawei_igd_xml',
                        'config_main'   => '/mnt/jffs2/hw_ctree.xml',
                        'config_backup' => '/mnt/jffs2/hw_ctree_bak.xml',
                        'sw_hint'       => 'V3R017C10S120',
                        'schema_json'   => $schema,
                        'docs'          => $docs,
                ) );
                // پروفایل پیش‌فرض یارا بلافاصله (مثل جریان ذخیرهٔ مدل در AJAX) —
                // بدون انتظار برای نگهداری روزانه.
                try {
                        Configrator_Yara::ensure_default_profile( (int) $id );
                } catch ( Exception $e ) {
                        Configrator_Plugin::log( 'yara default profile failed for HG8585L: ' . $e->getMessage() );
                }
        }

        /**
         * ساخت/به‌روزرسانی مدل seed پنجم (HG8245H) — کالبدشکافی زنده از طریق پل
         * میدانی ۲۰۲۶-۱۰-۰۹: اولین مدل WiFiدار خانواده (ath0، فقط 2.4GHz)،
         * شل whitelist → مسیر نوشتن وب (set.cgi)، بکاپ با `backup cfg` TFTP/69.
         */
        private static function upsert_hg8245h_model() {
                if ( Configrator_DB::get_model_by_base( 'HG8245H' ) ) {
                        return; // همین حالا موجود است — دست‌نخورده.
                }
                $tr069 = array(
                        'EnableCWMP'                => '1',
                        'URL'                       => 'http://yaraacs.tci.ir:7547',
                        'Username'                  => 'yaraacs',
                        'ConnectionRequestUsername' => 'yaraacs',
                        'PeriodicInformInterval'    => '30',
                );
                $wans  = array(
                        array( 'instance' => '1', 'type' => 'PPPoE', 'service' => 'INTERNET', 'vlan' => '800', 'pri' => '0', 'enable' => '1', 'user' => '' ),
                        array( 'instance' => '2', 'type' => 'IP', 'service' => 'VOIP', 'vlan' => '700', 'pri' => '5', 'enable' => '1', 'user' => '' ),
                );
                $schema = self::build_schema( $tr069, $wans, true, 2 );
                $docs   = self::build_docs(
                        array( 'model' => 'HG8245H', 'hw' => '130DC472', 'sw' => 'V3R016C10S138' ),
                        $tr069,
                        $wans,
                        true
                );
                $docs .= "\n\n### ۷) نکته پلتفرم (کالبدشکافی زنده ۲۰۲۶-۱۰-۰۹)\n"
                        . "- **اولین مدل WiFiدار خانواده**: رادیو ath0 (Atheros) فقط باند 2.4GHz با 802.11b/g/n؛ تا ۴ نمونه WLAN در CLI ولی پنل پیش‌فرض ۱ SSID. فریمور V3R016C10S138، سخت‌افزار 130DC472، سریال نمونه 485754435E05255F (پیشوند HWTC).\n"
                        . "- دسترسی: telnet root/admin → WAP> → su (**چالش-پاسخ**؛ کتابخانهٔ تلنت اپ/ایجنت v0.15.0 پاسخ را خودکار محاسبه می‌کند) → shell.\n"
                        . "- شل این فریمور whitelist است (بدون cat/tftp/cp)؛ بکاپ با `backup cfg by tftp svrip <ip> remotefile <name>` (فقط پورت ۶۹) و نوشتن از طریق وب set.cgi انجام می‌شود — آپلود فایل کامل ممنوع (لایهٔ وب را از کار می‌اندازد؛ بخش ۸ سند پژوهش).\n"
                        . "- وب: لاگین tid-cookie؛ کاربر پیش‌فرض unitهای یارا telecomadmin/admintelecom؛ ریبوت از منوی System Tools یا فرمان reboot در شل.\n"
                        . "- **دو خروجی تلفن (POTS)**: «vspa display mg info» دو پورت فیزیکی (Port 0 و Port 1) را نشان می‌دهد (اثبات زنده ۲۰۲۶-۱۰-۰۹)؛ فیلدهای خط ۲ (line2_*) در پروفایل‌ها موجوده و نوشتن Line.2 روی مسیر وب «اختیاری» است (اگر فریمور شیء را نپذیرد، با هشدار رد می‌شود نه خطا).\n";

                $id = Configrator_DB::save_model( array(
                        'slug'          => 'hg8245h',
                        'brand'         => 'Huawei',
                        'base_model'    => 'HG8245H',
                        'display_name'  => 'Huawei HG8245H (Internet Box)',
                        'wifi'          => 1,
                        'engine'        => 'huawei_igd_xml',
                        'config_main'   => '/mnt/jffs2/hw_ctree.xml',
                        'config_backup' => '/mnt/jffs2/hw_ctree_bak.xml',
                        'sw_hint'       => 'V3R016C10S138',
                        'schema_json'   => $schema,
                        'docs'          => $docs,
                ) );
                // پروفایل پیش‌فرض یارا بلافاصله (مثل جریان ذخیرهٔ مدل در AJAX).
                try {
                        Configrator_Yara::ensure_default_profile( (int) $id );
                } catch ( Exception $e ) {
                        Configrator_Plugin::log( 'yara default profile failed for HG8245H: ' . $e->getMessage() );
                }
        }

        /**
         * ساخت/به‌روزرسانی مدل seed ششم (RMD-11H) — بازبرند EchoLife از
         * سخت‌افزار HG8585L؛ کالیبراسیون زندهٔ پل میدانی ۲۰۲۶-۱۱-۱۸ روی واحد
         * واقعی 485754437E3A9A6C (research/HG8585L-RESEARCH.md هم‌خانواده).
         */
        private static function upsert_rmd11h_model() {
                if ( Configrator_DB::get_model_by_base( 'RMD-11H' ) ) {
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
                        array( 'model' => 'RMD-11H', 'hw' => '1746.A', 'sw' => 'V3R017C10S120' ),
                        $tr069,
                        $wans,
                        false
                );
                $docs .= "\n\n### ۷) نکته پلتفرم (کالیبراسیون زنده ۲۰۲۶-۱۱-۱۸)\n"
                        . "- بازبرند EchoLife هوآوی: `display deviceInfo` → ModelName = RMD-11H، توضیح «EchoLife RMD-11H GPON/EPON Terminal (CLASS B+/PX20+/…)»، OUI 00259E، سخت‌افزار 1746.A، فریمور V3R017C10S120 — دقیقاً هم‌ساخت HG8585L؛ سریال نمونه آزمایشی 485754437E3A9A6C (پیشوند HWTC).\n"
                        . "- **بدون وایفای** (اثبات زنده سه‌گانه: ifconfig -a بدون ath0، بدون دیمن وایفای، `display wlan basic` → ERROR::Command is not right) و در عوض **پورت صوت (POTS)** دارد (دیمن voice فعال) — مثل HG8585L تک‌پورت.\n"
                        . "- دسترسی: telnet root/admin → WAP> → su (بی‌رمز) → shell — زنجیرهٔ معمول خانواده؛ مسیر نوشتن کانفیگ gzip همان خانواده.\n"
                        . "- **تغییر هویت (MAC/سریال ONT) روی این مدل اثبات کامل شد** (v0.18.1): boardinfo متنی قابل نوشتن با وریفای رفت‌وبرگشت TFTP؛ busybox این فریمور md5sum ندارد.\n";

                $id = Configrator_DB::save_model( array(
                        'slug'          => 'rmd11h',
                        'brand'         => 'Huawei',
                        'base_model'    => 'RMD-11H',
                        'display_name'  => 'Huawei RMD-11H (EchoLife GPON/EPON Terminal)',
                        'wifi'          => 0,
                        'engine'        => 'huawei_igd_xml',
                        'config_main'   => '/mnt/jffs2/hw_ctree.xml',
                        'config_backup' => '/mnt/jffs2/hw_ctree_bak.xml',
                        'sw_hint'       => 'V3R017C10S120',
                        'schema_json'   => $schema,
                        'docs'          => $docs,
                ) );
                // پروفایل پیش‌فرض یارا بلافاصله (مثل جریان ذخیرهٔ مدل در AJAX).
                try {
                        Configrator_Yara::ensure_default_profile( (int) $id );
                } catch ( Exception $e ) {
                        Configrator_Plugin::log( 'yara default profile failed for RMD-11H: ' . $e->getMessage() );
                }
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
