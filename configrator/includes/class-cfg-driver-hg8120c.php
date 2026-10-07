<?php
/**
 * درایور هوآوی HG8120C (و خانواده WAP Dopra هم‌ساختار).
 *
 * جریان نوشتن کانفیگ — روی مودم واقعی راستی‌آزمایی شده:
 *   telnet(root/admin) → su → shell →
 *   tftp -p (دریافت hw_ctree.xml) → ویرایش XML در PHP →
 *   tftp -g (بارگذاری نسخه جدید) → جایگزینی روی /mnt/jffs2 → reboot
 *
 * @package configrator
 */

if ( ! defined( 'ABSPATH' ) ) {
        exit;
}

class Configrator_Driver_HG8120C implements Configrator_Driver_Interface {

        /** @var string */
        private $host;

        /** @var array */
        private $ctx;

        /** @var string|null مسیر بکاپ ذخیره‌شده */
        private $backup_path = null;

        /** @var string URL مورد انتظار ACS برای کنترل محتوای فایل استقرار شده */
        private $staged_acs_url = '';

        public function __construct( $host, $ctx = array() ) {
                $this->host = $host;
                $defaults   = array(
                        'telnet_user' => 'root',
                        'telnet_pass' => 'admin',
                        'su_pass'     => '',
                        'wp_ip'       => '',
                        'tftp_port'   => 1069,
                        'tmp_dir'     => sys_get_temp_dir(),
                );
                $this->ctx = array_merge( $defaults, $ctx );
        }

        /**
         * ساخت درایور از تنظیمات ذخیره‌شده.
         *
         * @param string $host IP مودم.
         * @param array  $ctx  زمینه اضافی (مثلاً log_id).
         * @return self
         */
        public static function from_settings( $host, $ctx = array() ) {
                $s = Configrator_Settings::all();
                return new self( $host, array_merge( array(
                        'telnet_user' => $s['telnet_user'],
                        'telnet_pass' => $s['telnet_pass'],
                        'su_pass'     => $s['su_pass'],
                        'wp_ip'       => $s['wp_lan_ip'],
                        'tftp_port'   => (int) $s['tftp_port'],
                ), $ctx ) );
        }

        public function detect() {
                $telnet = $this->open_cli();
                $device_info = $telnet->run( 'display deviceInfo' );
                $version     = $telnet->run( 'display version' );
                $telnet->close();

                $model = '';
                if ( preg_match( '/ModelName\s*=\s*([A-Za-z0-9\-]+)/', $device_info, $m ) ) {
                        $model = $m[1];
                }
                $hw = $sw = '';
                if ( preg_match( '/hardware version\s*=\s*(\S+)/i', $version, $m ) ) {
                        $hw = $m[1];
                }
                if ( preg_match( '/main software version\s*=\s*(\S+)/i', $version, $m ) ) {
                        $sw = $m[1];
                }

                return array(
                        'model'  => $model,
                        'hw'     => $hw,
                        'sw'     => $sw,
                        'driver' => 'hg8120c',
                        'wifi'   => null,
                        'raw'    => $device_info . "\n" . $version,
                );
        }

        /**
         * خواندن کانفیگ فعلی مودم به‌صورت XML (برای شناسایی مدل/مقادیر).
         *
         * @return string XML رمزگشایی‌شده.
         * @throws RuntimeException
         */
        public function read_config_xml() {
                $tmp = rtrim( (string) ( $this->ctx['tmp_dir'] ?? sys_get_temp_dir() ), '/\\' ) . '/configrator-read-' . gmdate( 'Ymd-His' ) . '-' . wp_generate_password( 4, false, false ) . '.xml.gz';
                return $this->pull_config_tree( $tmp );
        }

        /**
         * باز کردن نشست تلنت با تلاش مجدد — اسلات تلنت مودم بعد از بستن نشست قبلی
         * (مخصوصاً نشست‌های طولانی) بلافاصله آزاد نمی‌شود.
         *
         * @param bool $shell بعد از لاگین، وارد شل (su/shell) هم بشو.
         * @return Configrator_Telnet_Client
         * @throws RuntimeException
         */
        private function open_session( $shell = false ) {
                $last = '';
                for ( $i = 1; $i <= 4; $i++ ) {
                        $t = null;
                        try {
                                $t = new Configrator_Telnet_Client( $this->host );
                                $t->set_logger( $this->ctx['log_id'] ?? '' );
                                $t->connect();
                                $t->login( $this->ctx['telnet_user'], $this->ctx['telnet_pass'] );
                                if ( $shell && ! $t->enter_shell( $this->ctx['su_pass'] ) ) {
                                        throw new RuntimeException( 'ورود به شل (su/shell) ناموفق بود' );
                                }
                                return $t;
                        } catch ( RuntimeException $e ) {
                                $last = $e->getMessage();
                                if ( $t ) { $t->close(); }
                                if ( $i < 4 ) { sleep( 8 ); }
                        }
                }
                throw new RuntimeException( 'اتصال تلنت ناموفق بود: ' . $last );
        }

        private function open_shell() {
                return $this->open_session( true );
        }

        private function open_cli() {
                return $this->open_session( false );
        }

        /**
         * دریافت درخت کانفیگ از مودم و برگرداندن XML رمزگشایی‌شده.
         *
         * مسیر خواندن: hw_ctree.xml اگر gzip خوانا باشد؛ در غیر این صورت
         * hw_ctree_bak.xml که همیشه gzip و کپیِ کانفیگ بارگذاری‌شده در بوت
         * فعلی است (رفتار تأییدشده روی V3R018 — فایل اصلی گاهی در قالب
         * دودویی خودِ دستگاه بازنویسی می‌شود).
         *
         * @param string $dest_path مسیر ذخیره gzip.
         * @return string XML رمزگشایی‌شده.
         * @throws RuntimeException
         */
        private function pull_config_tree( $dest_path ) {
                $last_error = '';
                foreach ( array( '/mnt/jffs2/hw_ctree.xml', '/mnt/jffs2/hw_ctree_bak.xml' ) as $flash_file ) {
                        try {
                                $xml = $this->pull_flash_file( $flash_file, $dest_path );
                                if ( false !== strpos( $xml, '<InternetGatewayDevice' ) ) {
                                        return $xml;
                                }
                                $last_error = 'ساختار فایل ' . $flash_file . ' قابل قبول نبود';
                        } catch ( RuntimeException $e ) {
                                $last_error = $e->getMessage();
                        }
                }
                throw new RuntimeException( 'دریافت کانفیگ از مودم ناموفق بود: ' . $last_error );
        }

        /**
         * دریافت یک فایل gzip از فلش مودم و رمزگشایی آن.
         */
        private function pull_flash_file( $flash_file, $dest_path ) {
                $this->pull_flash_file_raw( $flash_file, $dest_path );
                $raw = file_get_contents( $dest_path );
                if ( 2 > strlen( $raw ) || "\x1f\x8b" !== substr( $raw, 0, 2 ) ) {
                        throw new RuntimeException( 'فایل ' . $flash_file . ' در قالب دودویی دستگاه است (gzip نیست)' );
                }
                $xml = gzdecode( $raw );
                if ( false === $xml ) {
                        throw new RuntimeException( 'فایل ' . $flash_file . ' gzip معتبر نیست' );
                }
                return $xml;
        }

        /**
         * دریافت خام (بدون فرض gzip) یک فایل از فلش مودم به سمت PHP.
         *
         * @param string $flash_file مسیر فایل روی مودم.
         * @param string $dest_path  مسیر ذخیره سمت PHP.
         * @throws RuntimeException
         */
        private function pull_flash_file_raw( $flash_file, $dest_path ) {
                $wp_ip = $this->ctx['wp_ip'];
                if ( '' === $wp_ip ) {
                        throw new RuntimeException( 'IP ماشین وردپرس در تنظیمات خالی است (برای انتقال TFTP لازم است)' );
                }
                $tftp = new Configrator_Tftp();
                $tftp->bind( $this->ctx['tftp_port'] );

                $telnet = $this->open_shell();
                $remote_name = 'cfg_' . wp_generate_password( 8, false, false ) . '.bin';
                // دستور بدون انتظار برای پرامپت — انتقال موازی سرویس می‌شود.
                $telnet->send_line( "tftp -p -l {$flash_file} -r {$remote_name} {$wp_ip} " . $this->ctx['tftp_port'] );

                // یک انتقال با مهلت کامل (فراخوانی‌های مکرر وضعیت را reset می‌کنند).
                $ok = $tftp->transfer( 60.0, 'recv', $dest_path, $remote_name );
                // منتظر پایان خروجی تلنت (پرامپت) می‌مانیم.
                $telnet->read( 2.0, 0.5 );
                $telnet->close();
                $tftp->stop();

                if ( ! $ok || ! file_exists( $dest_path ) || filesize( $dest_path ) < 16 ) {
                        throw new RuntimeException( 'انتقال TFTP ناموفق: ' . ( $tftp->get_error() ? $tftp->get_error() : 'فایل ناقص' ) );
                }
        }

        /**
         * بارگذاری فایل جدید روی مودم (tftp pull از PHP توسط مودم) و جایگزینی روی فلش.
         *
         * @param string $gz_path مسیر فایل gz سمت PHP.
         * @param array  $steps   لاگ گام‌ها (ارجاع).
         * @throws RuntimeException
         */
        private function stage_and_flash( $gz_path, &$steps ) {
                $wp_ip = $this->ctx['wp_ip'];
                $tftp = new Configrator_Tftp();
                $tftp->bind( $this->ctx['tftp_port'] );
                $telnet = $this->open_shell();

                $remote_name = 'ctree_new_' . wp_generate_password( 8, false, false ) . '.xml.gz';
                $telnet->send_line( "tftp -g -l /var/cfg_new.xml.gz -r {$remote_name} {$wp_ip} " . $this->ctx['tftp_port'] );
                $ok = $tftp->transfer( 60.0, 'send', $gz_path, $remote_name );
                $out = $telnet->read( 3.0, 0.6 );
                if ( ! $tftp->is_done() ) {
                        $telnet->close();
                        $tftp->stop();
                        throw new RuntimeException( 'ارسال کانفیگ جدید به مودم ناموفق بود: ' . $tftp->get_error() );
                }

                // بکاپ روی خود مودم، اعتبارسنجی محتوا، جایگزینی روی فلش و sync.
                $steps[] = 'بکاپ داخلی مودم: /mnt/jffs2/hw_ctree.xml → hw_ctree_cfg_bak.gz';
                $out .= $telnet->run( 'cp /mnt/jffs2/hw_ctree.xml /mnt/jffs2/hw_ctree_cfg_bak.gz' );
                if ( '' !== $this->staged_acs_url ) {
                        $check_url = $telnet->run( "zcat /var/cfg_new.xml.gz | grep -cF 'URL=\"" . $this->staged_acs_url . "\"'" );
                        $url_count = is_numeric( trim( $check_url ) ) ? (int) trim( $check_url ) : 0;
                        $steps[]   = 'کنترل محتوای فایل جدید: ACS URL در فایل ' . ( $url_count > 0 ? 'تأیید شد' : 'یافت نشد!' );
                }
                $check_cnt = $telnet->run( 'zcat /var/cfg_new.xml.gz | grep -c WANConnectionDevice' );
                $cnt       = is_numeric( trim( $check_cnt ) ) ? (int) trim( $check_cnt ) : 0;
                $steps[]   = 'کنترل محتوای فایل جدید: ' . $cnt . ' خط WANConnectionDevice یافت شد';
                $out .= $telnet->run( 'cp /var/cfg_new.xml.gz /mnt/jffs2/hw_ctree.xml' );
                $out .= $telnet->run( 'sync' );
                $validate = $telnet->run( 'zcat /mnt/jffs2/hw_ctree.xml > /var/validate_check.xml && wc -c /var/validate_check.xml' );
                $steps[]  = 'اعتبارسنجی gzip روی فلش: ' . ( preg_match( '/\d{5,7}\s+\/var/', $validate ) ? 'OK' : 'مبهم — ' . trim( $validate ) );

                $telnet->close();
                $tftp->stop();
        }

        public function provision_prepare( $recipe ) {
                $steps = array();
                $tmp   = $this->ctx['tmp_dir'];

                // اطلاعات دستگاه (برای باندل بکاپ و گزارش).
                $deviceinfo = '';
                try {
                        $di        = $this->detect();
                        $deviceinfo = $di['raw'];
                } catch ( RuntimeException $e ) {
                        $deviceinfo = 'device info unavailable: ' . $e->getMessage();
                }

                $steps[] = 'دریافت درخت کانفیگ از مودم (TFTP)...';
                $stamp   = gmdate( 'Ymd-His' );
                $gz_path = rtrim( $tmp, '/\\' ) . "/configrator-ctree-{$stamp}.xml.gz";
                $xml     = $this->pull_config_tree( $gz_path );
                $steps[] = 'درخت کانفیگ دریافت شد (' . number_format( strlen( $xml ) ) . ' بایت)';

                // بکاپ هویت سخت‌افزاری (hw_boardinfo).
                $boardinfo_path = rtrim( $tmp, '/\\' ) . "/configrator-boardinfo-{$stamp}.bin";
                try {
                        $this->pull_flash_file_raw( '/mnt/jffs2/hw_boardinfo', $boardinfo_path );
                        $steps[] = 'بکاپ hw_boardinfo دریافت شد';
                } catch ( RuntimeException $e ) {
                        $boardinfo_path = '';
                        $steps[]        = 'بکاپ hw_boardinfo ناموفق بود (غیربحرانی): ' . $e->getMessage();
                }

                // بکاپ ماندگار در uploads.
                Configrator_Plugin::ensure_storage_dirs();
                $this->backup_path = Configrator_Plugin::storage_path( "backups/{$this->host}-{$stamp}-hw_ctree.xml.gz" );
                copy( $gz_path, $this->backup_path );
                $steps[] = 'بکاپ: ' . basename( $this->backup_path );

                $mod = new Configrator_XmlMod();
                $mod->load( $xml );
                $this->staged_acs_url = isset( $recipe['acs_url'] ) ? $recipe['acs_url'] : '';

                // TR-069.
                $mod->set_management_server( array(
                        'enable'      => ! empty( $recipe['acs_enable'] ),
                        'url'         => isset( $recipe['acs_url'] ) ? $recipe['acs_url'] : '',
                        'user'        => isset( $recipe['acs_user'] ) ? $recipe['acs_user'] : '',
                        'pass'        => isset( $recipe['acs_pass'] ) ? $recipe['acs_pass'] : '',
                        'cr_user'     => isset( $recipe['cr_user'] ) ? $recipe['cr_user'] : '',
                        'cr_pass'     => isset( $recipe['cr_pass'] ) ? $recipe['cr_pass'] : '',
                        'interval'    => isset( $recipe['inform_interval'] ) ? (int) $recipe['inform_interval'] : 0,
                        'inform_time' => isset( $recipe['inform_time'] ) ? (string) $recipe['inform_time'] : null,
                        'dscp'        => isset( $recipe['dscp'] ) ? (string) (int) $recipe['dscp'] : null,
                ) );

                // WANها — یا فهرست استاندارد از پروفایل یا ساخت از کلیدهای تخت تنظیمات.
                $wans = array();
                if ( isset( $recipe['wans'] ) && is_array( $recipe['wans'] ) ) {
                        $wans = $recipe['wans'];
                }
                if ( ! empty( $recipe['wan_internet_enable'] ) ) {
                        $wans[] = array(
                                'service' => 'INTERNET', 'type' => 'ppp',
                                'vlan' => $recipe['wan_internet_vlan'], 'pri' => $recipe['wan_internet_pri'],
                                'bind' => $recipe['wan_internet_bind'],
                                'ppp_user' => isset( $recipe['wan_internet_ppp_user'] ) ? $recipe['wan_internet_ppp_user'] : '',
                                'ppp_pass' => isset( $recipe['wan_internet_ppp_pass'] ) ? $recipe['wan_internet_ppp_pass'] : '',
                                'nat' => 1, 'enabled' => 1,
                        );
                }
                if ( ! empty( $recipe['wan_voip_enable'] ) ) {
                        $wans[] = array(
                                'service' => 'VOIP', 'type' => 'ip', 'addressing' => 'DHCP',
                                'vlan' => $recipe['wan_voip_vlan'], 'pri' => $recipe['wan_voip_pri'],
                                'bind' => '', 'nat' => 0, 'enabled' => 1,
                        );
                }
                if ( ! empty( $recipe['wan_tr069_enable'] ) ) {
                        $wans[] = array(
                                'service' => 'TR069', 'type' => 'ip', 'addressing' => 'DHCP',
                                'vlan' => $recipe['wan_tr069_vlan'], 'pri' => $recipe['wan_tr069_pri'],
                                'bind' => '', 'nat' => 0, 'enabled' => 1,
                        );
                }
                if ( $wans ) {
                        $mod->apply_wan_recipe( $wans );
                }

                // v0.12.0 — گروه‌های عمودی جدید (صوت/LAN/زمان/سرویس‌ها): هر گروه فقط
                // وقتی در پروفایل تعریف شده باشد اعمال می‌شود؛ فیلدهای خالی حفظ می‌شوند.
                foreach ( array( 'voice', 'lan', 'time', 'system' ) as $grp_key ) {
                        if ( ! empty( $recipe[ $grp_key ] ) && is_array( $recipe[ $grp_key ] ) ) {
                                $mod->{'set_' . $grp_key}( $recipe[ $grp_key ] );
                        }
                }

                // وایفای (فقط مدل‌های WiFiدار).
                $wifi_info = null;
                if ( ! empty( $recipe['wifi_apply'] ) ) {
                        if ( $mod->has_wifi() ) {
                                $bands = array(
                                        Configrator_XmlMod::generate_wifi_credentials( $recipe['wifi_ssid_prefix'], $recipe['wifi_pass_len'] ),
                                        Configrator_XmlMod::generate_wifi_credentials( $recipe['wifi_ssid_prefix'], $recipe['wifi_pass_len'] ),
                                );
                                $applied  = $mod->apply_wifi( $bands );
                                $wifi_info = $applied ? $bands : null;
                        } else {
                                $steps[] = 'این مودم وایفای ندارد — مرحله وایفای رد شد';
                        }
                }

                $new_xml = $mod->save();
                $new_gz  = rtrim( $tmp, '/\\' ) . "/configrator-new-{$stamp}.xml.gz";
                file_put_contents( $new_gz, gzencode( $new_xml ) );
                $steps = array_merge( $steps, $mod->get_changes() );

                $this->stage_and_flash( $new_gz, $steps );

                // بکاپ فریمور (dedup بر اساس نسخه) — پس از اعمال تغییرات و قبل از ریبوت.
                $fw_info = null;
                if ( ! empty( $recipe['fw_backup_enable'] ) && preg_match( '/main software version\s*=\s*(\S+)/i', $deviceinfo, $m_sw ) ) {
                        $model_sw = array( 'HG8120C', '' );
                        if ( preg_match( '/ModelName\s*=\s*([A-Za-z0-9\-]+)/', $deviceinfo, $m_model ) ) {
                                $model_sw[0] = $m_model[1];
                        }
                        try {
                                $fw_info = $this->backup_firmware( $steps, $model_sw[0], $m_sw[1] );
                        } catch ( RuntimeException $e ) {
                                $steps[] = 'بکاپ فریمور ناموفق بود (غیربحرانی، عملیات ادامه دارد): ' . $e->getMessage();
                        }
                }

                return array(
                        'steps'        => $steps,
                        'backup'       => $this->backup_path,
                        'wifi'         => $wifi_info,
                        'pre_wans'     => $mod->list_wans(),
                        'pre_tr069'    => $mod->get_management_server(),
                        'deviceinfo'   => $deviceinfo,
                        'boardinfo'    => $boardinfo_path,
                        'config_xml'   => $xml,
                        'config_gz'    => $gz_path,
                        'fw'           => $fw_info,
                );
        }

        /**
         * بکاپ فریمور: دامپ پارتیشن‌های فلش با dd+gzip و انتقال به سرور.
         *
         * ایمنی حیاتی (تست عملی): خواندن rootfs «فعال» (بانکی که سیستم از آن اجرا
         * می‌شود) باعث هنگ مودم و ریبوت watchdog می‌شود. بنابراین بانک فعال از
         * `display swm bootstate` تشخیص داده شده و rootfs فعال بکاپ نمی‌گیرد؛
         * بقیه پارتیشن‌ها (کِرنل‌ها، ubootها، پارامترها و rootfs غیرفعال) بکاپ می‌گیرند.
         * یک‌بار به‌ازای هر نسخه فریمور dedup می‌شود.
         *
         * @param string $model مدل (از detect قبلی — نشست همزمان باز نمی‌کنیم).
         * @param string $sw    نسخه فریمور.
         * @param array  $steps لاگ گام‌ها (ارجاع).
         * @return array ['fwid'=>, 'skipped'=>bool]
         * @throws RuntimeException
         */
        public function backup_firmware( &$steps, $model = '', $sw = '' ) {
        // یک نشست واحد: WAP> (bootstate) → su → shell (mtd).
        // اسلات تلنت مودم بعد از بستن نشست قبلی بلافاصله آزاد نمی‌شود → تلاش مجدد.
        $telnet = null;
        $last_err = '';
        for ( $i = 1; $i <= 3; $i++ ) {
                try {
                        $t = new Configrator_Telnet_Client( $this->host );
                        $t->set_logger( $this->ctx['log_id'] ?? '' );
                        $t->connect();
                        $t->login( $this->ctx['telnet_user'], $this->ctx['telnet_pass'] );
                        $telnet = $t;
                        break;
                } catch ( RuntimeException $e ) {
                        $last_err = $e->getMessage();
                        if ( $telnet ) { $telnet->close(); $telnet = null; }
                        if ( $i < 3 ) { sleep( 5 ); }
                }
        }
        if ( ! $telnet ) {
                throw new RuntimeException( 'اتصال تلنت برای بکاپ فریمور ناموفق بود: ' . $last_err );
        }
        $boot_txt   = $telnet->run( 'display swm bootstate', 20.0 );
        $active_is_a = ( ! preg_match( '/RunArea:\s*2/', $boot_txt ) ); // پیش‌فرض و حالت مبهم: بانک A فعال فرض می‌شود.
                if ( ! $telnet->enter_shell( $this->ctx['su_pass'] ) ) {
                        throw new RuntimeException( 'ورود به شل برای بکاپ فریمور ناموفق بود' );
                }

                $mtd_txt = $telnet->run( 'cat /proc/mtd', 20.0 );
                if ( ! preg_match( '/"(\w+)"/', $mtd_txt ) ) {
                        throw new RuntimeException( 'خواندن جدول پارتیشن‌ها (/proc/mtd) ناموفق بود' );
                }
                $skip_names = array( 'ubifs', 'file_system', 'reserved', 'rootfsa', 'rootfsb' );
                $active_name = $active_is_a ? 'rootfsa' : 'rootfsb';
                $parts = array();
                foreach ( explode( "\n", $mtd_txt ) as $line ) {
                        if ( preg_match( '/^(mtd\d+):\s*([0-9a-f]+)\s+\S+\s+"([^"]+)"/i', trim( $line ), $m ) ) {
                                $name = strtolower( $m[3] );
                                if ( in_array( $name, $skip_names, true ) ) {
                                        continue;
                                }
                                $parts[] = array( 'dev' => $m[1], 'name' => $m[3], 'size' => hexdec( $m[2] ) );
                        }
                }
                // rootfs غیرفعال را اضافه کن (خواندنش امن است).
                foreach ( explode( "\n", $mtd_txt ) as $line ) {
                        if ( preg_match( '/^(mtd\d+):\s*([0-9a-f]+)\s+\S+\s+"(rootfs[AB])"/i', trim( $line ), $m ) ) {
                                if ( strtolower( $m[3] ) !== $active_name ) {
                                        $parts[] = array( 'dev' => $m[1], 'name' => $m[3], 'size' => hexdec( $m[2] ), 'rootfs_inactive' => true );
                                }
                        }
                }
                $steps[] = 'پارتیشن‌های بکاپ فریمور: ' . implode( '، ', array_column( $parts, 'name' ) ) . ' (rootfs فعال «' . ( $active_is_a ? 'rootfsA' : 'rootfsB' ) . '» به‌دلیل خطر هنگ بکاپ نمی‌گیرد)';

                // مدل/نسخه باید از قبل (نشست detect بسته‌شده) پاس داده شود — باز کردن نشست
                // همزمان تلنت در این مودم باعث قطع نشست جاری می‌شود.
                if ( '' === $model || '' === $sw ) {
                        throw new RuntimeException( 'backup_firmware: model/sw خالی است' );
                }
                $fwid = Configrator_Backup::fw_id( $model, $sw );
                if ( Configrator_Backup::fw_exists( $fwid ) ) {
                        $steps[] = 'آرشیو فریمور برای این نسخه (' . $sw . ') از قبل کامل است — رد شد';
                        return array( 'fwid' => $fwid, 'skipped' => true );
                }
                // اگر آرشیو ناقص از اجرای قبلی مانده، از نو شروع می‌کنیم.
                @unlink( Configrator_Backup::fw_archive_path( $fwid ) );

                $tmp = rtrim( (string) ( $this->ctx['tmp_dir'] ?? sys_get_temp_dir() ), '/\\' );
                $wp_ip = $this->ctx['wp_ip'];
                if ( '' === $wp_ip ) {
                        throw new RuntimeException( 'IP ماشین وردپرس برای انتقال بکاپ فریمور خالی است' );
                }

                foreach ( $parts as $p ) {
                        $dest_gz = $tmp . '/cfg-fw-' . $p['name'] . '.gz';
                        @unlink( $dest_gz );
                        // دامپ + فشرده‌سازی روی خود مودم.
                        $telnet->run( 'dd if=/dev/' . $p['dev'] . ' bs=65536 2>/dev/null | gzip > /var/fw_part.gz', 600.0 );
                        // انتقال از مودم به سرور با نام تصادفی.
                        $tftp = new Configrator_Tftp();
                        $tftp->bind( $this->ctx['tftp_port'] );
                        $remote_name = 'fw_' . wp_generate_password( 8, false, false ) . '.gz';
                        $telnet->send_line( "tftp -p -l /var/fw_part.gz -r {$remote_name} {$wp_ip} " . $this->ctx['tftp_port'] );
                        $ok = $tftp->transfer( 300.0, 'recv', $dest_gz, $remote_name );
                        $telnet->read( 2.0, 0.5 );
                        $tftp->stop();
                        if ( ! $ok ) {
                                throw new RuntimeException( 'انتقال پارتیشن ' . $p['name'] . ' ناموفق بود: ' . $tftp->get_error() );
                        }
                        Configrator_Backup::fw_add_file( $fwid, $p['dev'] . '-' . $p['name'] . '.gz', $dest_gz );
                        @unlink( $dest_gz );
                        $steps[] = 'پارتیشن ' . $p['name'] . ' بکاپ گرفته شد (' . number_format( filesize( Configrator_Backup::fw_archive_path( $fwid ) ) ) . ' بایت تجمعی)';
                }
                Configrator_Backup::fw_finalize( $fwid, $model, $sw, $mtd_txt );
                $steps[] = 'آرشیو فریمور کامل شد: firmware/' . $fwid . '.zip';
                return array( 'fwid' => $fwid, 'skipped' => false );
        }

        /**
         * بازگردانی کانفیگ از یک فایل gzip آماده (باندل/آپلودی) — بدون ریبوت.
         * قبل از فراخوانی، متدrestore باید بکاپ وضعیت فعلی را گرفته باشد.
         *
         * @param string $gz_path مسیر فایل gzip کانفیگ سمت PHP.
         * @param array  $steps   لاگ گام‌ها (ارجاع).
         * @throws RuntimeException
         */
        public function restore_config( $gz_path, &$steps ) {
                $pre = array();
                $this->stage_and_flash( $gz_path, $pre );
                $steps = array_merge( $steps, $pre );
        }

        public function provision_flash() {
                try {
                        // v0.12.0 — نردبان ریبوت با تأیید واقعی خاموش‌شدن مودم. یافتهٔ میدانی
                        // ZG1200-E1: اسکریپت /sbin/reboot وقتی /mnt/jffs2 unmount باشد بی‌اثر
                        // می‌ماند (حتی busybox reboot -f). مسیر مطمئن OEM فرمان CLI «reset»
                        // در پرامپت SU_WAP> است (reset -- reset board؛ ریست کارخانه «restore
                        // manufactory» است و در این جریان استفاده نمی‌شود).
                        // نردبان: reboot (شل) → reset (CLI) → busybox reboot -f.
                        $ladder = array(
                                'reboot (shell script)'            => 'reboot',
                                'reset (SU_WAP CLI board restart)' => 'reset',
                                'busybox reboot -f'                => '/bin/busybox reboot -f',
                        );
                        $i      = 0;
                        $total  = count( $ladder );
                        foreach ( $ladder as $label => $cmd ) {
                                if ( 'reset' === $cmd ) {
                                        // مسیر CLI: نشست معمولی WAP> → su → فرمان reset در SU_WAP>.
                                        $telnet = $this->open_cli();
                                        $telnet->send_line( 'su' );
                                        sleep( 2 );
                                        $telnet->read( 2.0, 1.0 );
                                } else {
                                        // مسیرهای شل: su + shell → پرامپت Dopra.
                                        $telnet = $this->open_shell();
                                }
                                $telnet->send_line( $cmd );
                                try {
                                        $telnet->read( 3.0, 1.0 );
                                } catch ( RuntimeException $e ) {
                                        // اتصال با خاموشی مودم قطع می‌شود — طبیعی است.
                                }
                                $telnet->close();
                                $deadline = time() + 35;
                                $down     = false;
                                while ( time() < $deadline ) {
                                        sleep( 3 );
                                        if ( ! $this->port_open( 2.0 ) ) {
                                                $down = true;
                                                break;
                                        }
                                }
                                if ( $down ) {
                                        return array( 'ok' => true, 'message' => 'فرمان ریبوت ارسال شد و مودم در حال راه‌اندازی مجدد است' );
                                }
                                $i++;
                                if ( $i < $total ) {
                                        Configrator_Plugin::log( "flash: modem stayed up after {$label} — escalating" );
                                }
                        }
                        return array( 'ok' => false, 'message' => 'مودم پس از سه تلاش ریبوت خاموش نشد — یک‌بار برق مودم را قطع و وصل کنید' );
                } catch ( RuntimeException $e ) {
                        return array( 'ok' => false, 'message' => $e->getMessage() );
                }
        }

        /**
         * بررسی باز بودن پورت تلنت مودم (برای تأیید خاموش‌شدن در نردبان ریبوت).
         *
         * @param float $timeout مهلت اتصال (ثانیه).
         * @return bool
         */
        private function port_open( $timeout = 2.0 ) {
                $err_no = 0;
                $err_str = '';
                $sock = @fsockopen( $this->host, 23, $err_no, $err_str, (float) $timeout );
                if ( $sock ) {
                        fclose( $sock );
                        return true;
                }
                return false;
        }

        public function provision_verify( $recipe ) {
                $report = array();
                $tmp    = $this->ctx['tmp_dir'];
                $stamp  = gmdate( 'Ymd-His' );
                $gz     = rtrim( $tmp, '/\\' ) . "/configrator-verify-{$stamp}.xml.gz";
                $xml    = null;
                // در چند ثانیه اول بوت، فایل کانفیگ ممکن است در حال بازنویسی باشد؛ یک بار تلاش مجدد.
                foreach ( array( 0, 8 ) as $wait ) {
                        if ( $wait ) {
                                sleep( $wait );
                        }
                        try {
                                $xml = $this->pull_config_tree( $gz );
                                break;
                        } catch ( RuntimeException $e ) {
                                $xml = null;
                        }
                }
                if ( null === $xml ) {
                        // مسیر پشتیبان: فقط اطمینان از بالا بودن مودم و CLI.
                        try {
                                $info = $this->detect();
                                return array(
                                        'ok'      => true,
                                        'partial' => true,
                                        'message' => 'مودم بالا آمده (مدل: ' . $info['model'] . ') اما خواندن درخت کانفیگ انجام نشد — راستی‌آزمایی کامل در اجرای بعدی ممکن است',
                                );
                        } catch ( RuntimeException $e ) {
                                return array( 'ok' => false, 'message' => 'مودم هنوز در دسترس نیست: ' . $e->getMessage() );
                        }
                }
                $mod = new Configrator_XmlMod();
                $mod->load( $xml );

                $tr069 = $mod->get_management_server();
                $report['tr069'] = $tr069;
                $report['url_ok'] = isset( $recipe['acs_url'] ) && $tr069['URL'] === $recipe['acs_url'];
                $report['wans'] = $mod->list_wans();
                $report['wifi'] = $mod->has_wifi();
                $report['ok']   = true;
                return $report;
        }
}
