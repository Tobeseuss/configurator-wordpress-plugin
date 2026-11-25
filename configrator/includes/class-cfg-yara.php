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

                                // WAN ۱ — سرویس کامل یارا — PPPoE / VLAN 800.
                                // مقدار canonical درخت TR-069 (مرجع زندهٔ HG8120C ارائه‌شده توسط ACS یارا:
                                // X_HW_SERVICELIST=INTERNET + X_HW_ExServiceList=TR069_VOIP_IPTV_INTERNET).
                                // v0.16.5 — اپ دسکتاپ در مسیر وبِ HG8245H این مقدار را به تنها گزینهٔ
                                // معتبر UI یعنی TR069_VOIP_INTERNET نرمال می‌کند (ورودی ترکیبی روی فرم وب
                                // این فریمور پذیرفته نمی‌شود و مودم به‌جایش INTERNET خالی ثبت می‌کرد).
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

                // v0.16.1 — دستور صریح مالک پروژه (۱۴۰۴-۰۷-۲۰): «در تنظیمات پیش‌فرض یارایی
                // نباید چیزی در قسمت voice تنظیم شود». تنظیمات یارا فقط دو WAN و TR-069 است؛
                // صوت (SIP/پروکسی/خط تلفن) به ACS و مشترک واگذار می‌شود و پروفایل پیش‌فرض
                // هرگز نباید خط تلفن را فعال/تنظیم کند. اپراتور در پروفایل‌های اختصاصی خودش
                // می‌تواند صوت را تعریف کند (گروه voice در اسکیما سر جای خودش است).
                if ( 'voice' === $gid ) {
                        return array();
                }

                // v0.16.1 — برای همان دلیل، گروه‌های LAN/زمان/سرویس‌ها هم جزو «تنظیمات
                // یارایی پیش‌فرض» نیستند (در نسخه‌های 0.12 تا 0.16 به‌اشتباه seed می‌شدند).
                if ( 'lan' === $gid || 'time' === $gid || 'system' === $gid ) {
                        return array();
                }

                // v0.22.0 — Custom Info پیش‌فرض TPPTC (درخواست مالک ۲۰۲۶-۱۱-۲۵):
                // همراه اعمال پروفایل روی مودم نوشته می‌شود؛ در هر پروفایل قابل
                // ویرایش است (گروه device در اسکیمای همهٔ مدل‌ها).
                if ( 'device' === $gid ) {
                        return $has( 'custom_info' ) ? array( 'custom_info' => 'TPPTC' ) : array();
                }

                if ( 0 !== strpos( $gid, 'wan_' ) ) {
                        return array();
                }

                $svc = strtoupper( (string) ( $group['service'] ?? '' ) );
                if ( 'INTERNET' === $svc ) {
                        // WAN سرویس کامل یارا. ex_service در X_HW_ExServiceList می‌نشیند؛
                        // v0.16.5 — مسیر وب (HG8245H/addcfg) همان را به TR069_VOIP_INTERNET
                        // نرمال می‌کند چون فرم وب فقط مقادیر سلکت خود مودم را می‌پذیرد.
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
         * v0.16.1 — پالایش پروفایل پیش‌فرض یارا: کلیدهای گروه‌های «غیر یارایی»
         * (voice/lan/time/system) از داده حذف می‌شوند. تنظیمات یارایی پیش‌فرض فقط
         * دو WAN + TR-069 است (برای مدل‌های WiFiدار + wifi.apply). نسخه‌های 0.12 تا
         * 0.16 مقادیر صوت/LAN را به‌اشتباه در این پروفایل seed می‌کردند و ویرایشِ
         * مدیر هم به‌دلیل پرشدن دوبارهٔ فیلدها اثر نمی‌داد — این پالایش هر بار اجرای
         * ensure_default_profile (نصب تازه، مهاجرت، cron روزانه، دکمهٔ بازنشانی)
         * دادهٔ پروفایل یارا را قطعی و پایدار تمیز نگه می‌دارد.
         *
         * @param array $data دادهٔ نقشه‌کلید نقطه‌دار.
         * @return array دادهٔ پالایش‌شده.
         */
        public static function purge_non_core_groups( $data ) {
                $stripped = 0;
                foreach ( (array) $data as $key => $v ) {
                        $gid = (string) $key;
                        $dot = strpos( $gid, '.' );
                        $gid = false === $dot ? $gid : substr( $gid, 0, $dot );
                        if ( in_array( $gid, array( 'voice', 'lan', 'time', 'system' ), true ) ) {
                                unset( $data[ $key ] );
                                $stripped++;
                        }
                }
                if ( $stripped ) {
                        Configrator_Plugin::log( "Yara default profile: {$stripped} non-core key(s) purged (v0.16.1 — voice/lan/time/system are not part of the default Yara settings)" );
                }
                return $data;
        }

        /**
         * ساخت/به‌روزرسانی پروفایل «یارا (پیش‌فرض)» برای یک مدل از روی اسکیمای خودش.
         * اگر پروفایل هم‌نام موجود باشد، فقط کلیدهای «غایب» داده فعلی با مقدار یارا
         * پر می‌شوند (مثلاً فیلدهای تازه‌ی اسکیما پس از ارتقا)؛ مقادیر واردشده توسط
         * مدیر هرگز بازنویسی نمی‌شود. در پایان، دادهٔ پروفایلِ «پیش‌فرض یارا» همیشه
         * پالایش می‌شود (voice/lan/time/system حذف — v0.16.1).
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
                // v0.16.1 — دادهٔ نهایی پروفایل یارا همیشه پالایش می‌شود: بقایای
                // voice/lan/time/system از نصب‌های قبلی (seedهای 0.12 تا 0.16) حذف.
                $data = self::purge_non_core_groups( $data );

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
                        // v0.16.1 — دادهٔ merged پالایش می‌شود تا بقایای voice/lan/time/system
                        // در دادهٔ ذخیره‌شدهٔ مدیر (و حتی ویرایش‌های قبلی) هم حذف شود.
                        $current = json_decode( (string) ( $existing['data_json'] ?? '' ), true );
                        $merged  = array_merge( $data, is_array( $current ) ? $current : array() );
                        return Configrator_DB::save_profile( array(
                                'id'         => (int) $existing['id'],
                                'model_id'   => (int) $model_id,
                                'name'       => $name,
                                'is_default' => 1,
                                'data'       => self::purge_non_core_groups( $merged ),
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
