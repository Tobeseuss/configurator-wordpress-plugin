<?php
/**
 * تنظیمات پیش‌فرض یارا (مخابرات) — منبع واحد حقیقت.
 *
 * مشخصات رسمی «تنظیمات یارایی پیش‌فرض» که باید روی همه مدل‌های مودم قابل
 * پیاده‌سازی باشد: دو WAN (سرویس کامل PPPoE با VLAN 800 + صوت IPoE با VLAN 700)
 * و پارامترهای TR-069 (ACS یارا). این مقادیر عیناً از مستندات مالک پروژه و
 * کانفیگ واقعی HG8120C استخراج شده‌اند (نام attributeها از pulled_ct.xml).
 *
 * استفاده:
 *   - Configrator_Discovery::seed_default_models()  → پروفایل «یارا (پیش‌فرض)»
 *   - Configrator_Yara::ensure_default_profile()    → برای هر مدل از روی اسکیمای همان مدل
 *   - tests/harness.php                              → تست صحت رِسیپی و اعمال روی کانفیگ واقعی
 *
 * @package configrator
 */

if ( ! defined( 'ABSPATH' ) ) {
        exit;
}

class Configrator_Yara {

        /**
         * رِسیپی استاندارد یارا (فرم کانونیک درایور).
         * کلیدهای WAN: service, ex_service, type, enabled, protocol, vlan_enable, vlan,
         * dot1p_policy, dot1p, mru/mtu, addressing, ppp_user, ppp_pass, lcp, bind_all,
         * nat, nat_type, dns_override, mcast_vlan, vendor_id, user_id.
         *
         * @return array
         */
        public static function recipe() {
                return array(
                        'acs_enable'      => 1,
                        'acs_url'         => 'http://yaraacs.tci.ir:7547',
                        'acs_user'        => 'yaraacs',
                        'acs_pass'        => 'yaraacs@Acs',
                        'cr_user'         => 'yaraacs',
                        'cr_pass'         => 'yaraacs@Acs',
                        // در مستندات یارا مقداری برای فاصله/زمان Inform ذکر نشده؛
                        // مقدار پیش‌فرض واقعی دستگاه (۳۰ ثانیه) و زمان خالی نگه داشته می‌شود.
                        'inform_interval' => 30,
                        'inform_time'     => '',
                        'dscp'            => 0,
                        'wans'            => array(

                                // WAN ۱ — سرویس کامل (اینترنت + TR069 + VOIP + IPTV) — PPPoE / VLAN 800.
                                array(
                                        'service'      => 'INTERNET',
                                        'ex_service'   => 'TR069_VOIP_IPTV_INTERNET',
                                        'type'         => 'ppp',
                                        'enabled'      => 1,
                                        'protocol'     => 'ipv4',
                                        'vlan_enable'  => 1,
                                        'vlan'         => '800',
                                        'dot1p_policy' => 'Specified',
                                        'dot1p'        => '0',
                                        'mru'          => '1492',
                                        'ppp_user'     => 'yaraacs@acs',
                                        'ppp_pass'     => 'yaraacs',
                                        'lcp'          => 0,
                                        'bind_all'     => 1,
                                        'nat'          => 1,
                                        'nat_type'     => '0', // Port-restricted cone NAT.
                                        'dns_override' => 0,
                                        'mcast_vlan'   => '', // خالی = بدون multicast VLAN (4294967295 روی دستگاه).
                                ),

                                // WAN ۲ — صوت (VOIP) — IPoE/DHCP / VLAN 700.
                                array(
                                        'service'      => 'VOIP',
                                        'ex_service'   => '',
                                        'type'         => 'ip',
                                        'enabled'      => 1,
                                        'protocol'     => 'ipv4',
                                        'vlan_enable'  => 1,
                                        'vlan'         => '700',
                                        'dot1p_policy' => 'Specified',
                                        'dot1p'        => '5',
                                        'mtu'          => '1500',
                                        'addressing'   => 'DHCP',
                                        'vendor_id'    => '',
                                        'user_id'      => '',
                                        'nat'          => 1,
                                        'nat_type'     => '0', // Port-restricted cone NAT.
                                        'dns_override' => 0,
                                ),
                        ),
                );
        }

        /**
         * نگاشت مقادیر یارا به کلیدهای نقطه‌دار پروفایل برای «یک گروه» اسکیما.
         * فقط فیلدهای موجود در گروه پر می‌شوند تا اسکیمای هر مدل محترم باشد.
         *
         * @param array $group گروه اسکیما (id, service, fields, map).
         * @return array نقشه field_id => مقدار (بدون پیشوند گروه).
         */
        public static function values_for_group( $group ) {
                $gid  = $group['id'] ?? '';
                $vals = array();
                $has  = function ( $fid ) use ( $group ) {
                        foreach ( ( $group['fields'] ?? array() ) as $f ) {
                                if ( ( $f['id'] ?? '' ) === $fid ) {
                                        return true;
                                }
                        }
                        return false;
                };

                if ( 'tr069' === $gid ) {
                        $cands = array(
                                'enable'      => '1',
                                'url'         => 'http://yaraacs.tci.ir:7547',
                                'user'        => 'yaraacs',
                                'pass'        => 'yaraacs@Acs',
                                'cr_user'     => 'yaraacs',
                                'cr_pass'     => 'yaraacs@Acs',
                                'interval'    => '30',
                                'inform_time' => '',
                                'dscp'        => '0',
                        );
                        foreach ( $cands as $fid => $v ) {
                                if ( $has( $fid ) ) {
                                        $vals[ $fid ] = $v;
                                }
                        }
                        return $vals;
                }

                if ( 'wifi' === $gid ) {
                        return array(); // وایفای مستقل از یارا است (رندوم ساخته می‌شود).
                }

                // v0.12.0 — صوت: مقادیر شناخته‌شدهٔ خط تلفن یارا/مخابرات (از کانفیگ واقعی
                // HG8120C شبکهٔ مخابرات: سرورهای SIP استانی TCI). اعتبارنامهٔ خط و شماره
                // تلفن برای هر مشترک متفاوت است و خالی می‌ماند (حفظ مقدار فعلی مودم).
                if ( 'voice' === $gid ) {
                        $cands = array(
                                'enable'            => '1',
                                'proxy'             => '10.123.101.84',
                                'proxy_port'        => '5060',
                                'proxy_transport'   => 'UDP',
                                'proxy2'            => '10.123.101.79',
                                'proxy2_port'       => '5060',
                                'registrar'         => '10.123.101.84',
                                'registrar_port'    => '5060',
                                'reg_period'        => '600',
                                'reg_retry'         => '30',
                                'dtmf'              => 'RFC2833',
                                'region'            => 'IR',
                                'digitmap_enable'   => '1',
                                'dscp'              => '26',
                                'rtp_dscp'          => '46',
                                'codec'             => 'G.711ALaw',
                                'caller_id'         => '1',
                                'call_waiting'      => '1',
                                'hotline_enable'    => '0',
                                'phone_number'      => '',
                                'auth_user'         => '',
                                'auth_pass'         => '',
                                // v0.16.0 — خط دوم (TEL2) روی مدل‌های دوپورت: پیش‌فرض «خاموش»
                                // و بدون اعتبارنامه؛ برای مشترک دوم، مدیر فعالش می‌کند.
                                // کلیدها فقط وقتی در اسکیمای مدل هستند پر می‌شوند ($has).
                                'line2_enable'      => '0',
                                'phone_number2'     => '',
                                'auth_user2'        => '',
                                'auth_pass2'        => '',
                                'uri2'              => '',
                                'caller_id2'        => '1',
                                'call_waiting2'     => '1',
                                'hotline_enable2'   => '0',
                                'hotline_number2'   => '',
                        );
                        foreach ( $cands as $fid => $v ) {
                                if ( $has( $fid ) ) {
                                        $vals[ $fid ] = $v;
                                }
                        }
                        return $vals;
                }

                if ( 0 !== strpos( $gid, 'wan_' ) ) {
                        return array();
                }

                $svc = strtoupper( (string) ( $group['service'] ?? '' ) );
                if ( 'INTERNET' === $svc ) {
                        // WAN سرویس کامل یارا. ex_service در X_HW_ExServiceList می‌نشیند.
                        $cands = array(
                                'enable'       => '1',
                                'type'         => 'ppp',
                                'ex_service'   => 'TR069_VOIP_IPTV_INTERNET',
                                'protocol'     => 'ipv4',
                                'vlan_enable'  => '1',
                                'vlan'         => '800',
                                'dot1p_policy' => 'Specified',
                                'dot1p'        => '0',
                                'pri'          => '0',
                                'mru'          => '1492',
                                'ppp_user'     => 'yaraacs@acs',
                                'ppp_pass'     => 'yaraacs',
                                'lcp'          => '0',
                                'bind_all'     => '1',
                                'nat'          => '1',
                                'nat_type'     => '0',
                                'dns_override' => '0',
                                'mcast_vlan'   => '',
                        );
                } elseif ( 'VOIP' === $svc ) {
                        // WAN صوت یارا — IPoE/DHCP.
                        $cands = array(
                                'enable'       => '1',
                                'type'         => 'ip',
                                'protocol'     => 'ipv4',
                                'vlan_enable'  => '1',
                                'vlan'         => '700',
                                'dot1p_policy' => 'Specified',
                                'dot1p'        => '5',
                                'pri'          => '5',
                                'mtu'          => '1500',
                                'addressing'   => 'DHCP',
                                'vendor_id'    => '',
                                'user_id'      => '',
                                'nat'          => '1',
                                'nat_type'     => '0',
                                'dns_override' => '0',
                        );
                } else {
                        return array(); // سرویس‌های دیگر (TR069 خالی، IPTV و...) دست‌نخورده.
                }

                foreach ( $cands as $fid => $v ) {
                        if ( $has( $fid ) ) {
                                $vals[ $fid ] = $v;
                        }
                }
                return $vals;
        }

        /**
         * داده کامل پروفایل پیش‌فرض یارا برای اسکیمای یک مدل (کلیدهای نقطه‌دار).
         *
         * @param array $schema اسکیمای مدل.
         * @return array
         */
        public static function profile_data_for_schema( $schema ) {
                $data = array();
                foreach ( ( $schema['groups'] ?? array() ) as $group ) {
                        $gid  = $group['id'] ?? '';
                        $vals = self::values_for_group( $group );
                        foreach ( $vals as $fid => $v ) {
                                $data[ $gid . '.' . $fid ] = $v;
                        }
                }
                return $data;
        }

        /**
         * ساخت/به‌روزرسانی پروفایل «یارا (پیش‌فرض)» برای یک مدل از روی اسکیمای خودش.
         * اگر پروفایل هم‌نام موجود باشد، فقط کلیدهای «غایب» داده فعلی با مقدار یارا
         * پر می‌شوند (مثلاً فیلدهای تازه‌ی اسکیما پس از ارتقا)؛ مقادیر واردشده توسط
         * مدیر هرگز بازنویسی نمی‌شود.
         *
         * @param int $model_id شناسه مدل.
         * @return int شناسه پروفایل.
         */
        public static function ensure_default_profile( $model_id ) {
                $model = Configrator_DB::get_model( $model_id );
                if ( ! $model ) {
                        return 0;
                }
                $schema = json_decode( (string) ( $model['schema_json'] ?? '' ), true );
                if ( ! is_array( $schema ) ) {
                        return 0;
                }
                $data = self::profile_data_for_schema( $schema );
                if ( empty( $data ) ) {
                        return 0;
                }
                // v0.15.0 — مدل‌های WiFiدار (مثل HG8245H): پروفایل یارا «اعمال وایفای» را
                // روشن تحویل می‌دهد (SSID/رمز در زمان اعمال رندوم ساخته می‌شوند). مدل‌های
                // بدون وایفای unchanged می‌مانند (گروه wifi در آن‌ها applies_if=wifi دارد).
                if ( (int) ( $model['wifi'] ?? 0 ) === 1 ) {
                        $data += array(
                                'wifi.apply'       => '1',
                                'wifi.ssid_prefix' => 'WiFi',
                                'wifi.pass_len'    => '8',
                        );
                }

                $name     = 'یارا (پیش‌فرض)';
                $existing = null;
                foreach ( (array) Configrator_DB::get_profiles( (int) $model_id ) as $p ) {
                        if ( trim( (string) $p['name'] ) === $name ) {
                                $existing = $p;
                                break;
                        }
                }

                if ( $existing ) {
                        // مقادیر موجود می‌برند؛ فقط کلیدهای غایب از پیش‌فرض یارا پر می‌شوند.
                        $current = json_decode( (string) ( $existing['data_json'] ?? '' ), true );
                        $merged  = array_merge( $data, is_array( $current ) ? $current : array() );
                        return Configrator_DB::save_profile( array(
                                'id'         => (int) $existing['id'],
                                'model_id'   => (int) $model_id,
                                'name'       => $name,
                                'is_default' => 1,
                                'data'       => $merged,
                        ) );
                }

                return Configrator_DB::save_profile( array(
                        'model_id'   => (int) $model_id,
                        'name'       => $name,
                        'is_default' => 1,
                        'data'       => $data,
                ) );
        }

        /**
         * اطمینان از وجود پروفایل یارا برای همه مدل‌های ثبت‌شده (نگهداری روزانه).
         *
         * @return int تعداد پروفایل‌های همگام‌شده.
         */
        public static function ensure_for_all_models() {
                $n = 0;
                foreach ( (array) Configrator_DB::get_models() as $m ) {
                        if ( self::ensure_default_profile( (int) $m['id'] ) ) {
                                $n++;
                        }
                }
                return $n;
        }
}
