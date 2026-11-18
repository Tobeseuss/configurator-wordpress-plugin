<?php
/**
 * رابط درایور مودم و کارخانه ساخت درایور بر اساس مدل شناسایی‌شده.
 *
 * @package configrator
 */

if ( ! defined( 'ABSPATH' ) ) {
        exit;
}

interface Configrator_Driver_Interface {

        /**
         * شناسایی مودم (مدل/فریمور/وایفای).
         *
         * @return array ['model'=>, 'hw'=>, 'sw'=>, 'driver'=>, 'wifi'=>bool|null, 'raw'=>string]
         */
        public function detect();

        /**
         * آماده‌سازی: دریافت کانفیگ، بکاپ، ویرایش، بارگذاری روی مودم.
         *
         * @param array $recipe رِسیپی تنظیمات.
         * @return array خلاصه گام‌ها و تغییرات.
         */
        public function provision_prepare( $recipe );

        /**
         * فلش نهایی و فرمان ریبوت.
         *
         * @return array
         */
        public function provision_flash();

        /**
         * راستی‌آزمایی پس از بوت مجدد.
         *
         * @param array $recipe رِسیپی.
         * @return array گزارش.
         */
        public function provision_verify( $recipe );
}

class Configrator_Driver_Factory {

        /**
         * اتصال تلنت و تشخیص مدل؛ ساخت درایور متناسب.
         *
         * @param string $host      IP مودم.
         * @param string $telnet_user نام کاربری تلنت.
         * @param string $telnet_pass رمز تلنت.
         * @param string $su_pass   رمز su (در صورت نیاز فریمور).
         * @return array ['driver'=>Configrator_Driver_Interface, 'info'=>array]
         * @throws RuntimeException
         */
        public static function connect_and_detect( $host, $telnet_user, $telnet_pass, $su_pass = '', $log_id = '' ) {
                $telnet = new Configrator_Telnet_Client( $host );
                $telnet->set_logger( $log_id );
                try {
                        $telnet->connect();
                } catch ( RuntimeException $e ) {
                        throw new RuntimeException( 'اتصال به مودم برقرار نشد: ' . $e->getMessage() );
                }
                try {
                        $telnet->login( $telnet_user, $telnet_pass );
                } catch ( RuntimeException $e ) {
                        $telnet->close();
                        throw new RuntimeException( 'لاگین تلنت ناموفق: ' . $e->getMessage() );
                }

                // CLI هوآوی خانواده WAP: display deviceInfo همیشه موجود است.
                $device_info = $telnet->run( 'display deviceInfo' );
                $version     = $telnet->run( 'display version' );
                $telnet->close();

                $model = '';
                if ( preg_match( '/ModelName\s*=\s*([A-Za-z0-9\-]+)/', $device_info, $m ) ) {
                        $model = $m[1];
                }
                if ( '' === $model && preg_match( '/ProductClass\s*=\s*([A-Za-z0-9\-]+)/', $device_info, $m ) ) {
                        $model = $m[1];
                }
                if ( '' === $model ) {
                        throw new RuntimeException( 'مدل مودم از پاسخ CLI استخراج نشد. خروجی: ' . wp_strip_all_tags( substr( $device_info, 0, 300 ) ) );
                }

                $hw = '';
                $sw = '';
                if ( preg_match( '/hardware version\s*=\s*(\S+)/i', $version, $m ) ) {
                        $hw = $m[1];
                }
                if ( preg_match( '/main software version\s*=\s*(\S+)/i', $version, $m ) ) {
                        $sw = $m[1];
                }

                $info = array(
                        'model'   => $model,
                        'hw'      => $hw,
                        'sw'      => $sw,
                        'wifi'    => null, // پس از دریافت درخت کانفیگ قطعی می‌شود.
                        'raw'     => $device_info . "\n" . $version,
                );

                $driver = self::make_for_model( $model, $host, array( 'log_id' => $log_id ) );
                return array(
                        'driver' => $driver,
                        'info'   => $info,
                );
        }

        /**
         * انتخاب درایور بر اساس مدل. مدل‌های ناشناخته اما هم‌خانواده WAP هوآوی
         * به درایور HG8120C (پایه خانواده) سپرده می‌شوند؛ درایورهای آینده اینجا ثبت می‌شوند.
         *
         * @param string $model مدل.
         * @param string $host  IP مودم.
         * @param array  $ctx   زمینه (log_id و...).
         * @return Configrator_Driver_Interface
         */
        public static function make_for_model( $model, $host = '', $ctx = array() ) {
                $model = strtoupper( (string) $model );
                // v0.11.0 — مدل‌های ثبت‌شده‌ی هم‌خانواده؛ هر مدل جدید اینجا ثبت می‌شود.
                if ( false !== strpos( $model, 'ZG1200' ) ) {
                        return new Configrator_Driver_ZG1200E1( $host, $ctx );
                }
                // v0.13.0 — NZT-8120C (بازبرند NZT از HG8120C، بدون وایفای).
                if ( false !== strpos( $model, 'NZT-8120' ) || false !== strpos( $model, 'NZT8120' ) ) {
                        return new Configrator_Driver_NZT8120C( $host, $ctx );
                }
                // v0.14.0 — HG8585L (ترمینال هوآوی GPON/EPON، بدون وایفای، با POTS).
                if ( false !== strpos( $model, 'HG8585' ) ) {
                        return new Configrator_Driver_HG8585L( $host, $ctx );
                }
                // v0.19.0 — RMD-11H (بازبرند EchoLife از سخت‌افزار HG8585L؛
                // بدون وایفای، با POTS — کالیبراسیون زنده ۲۰۲۶-۱۱-۱۸).
                if ( false !== strpos( $model, 'RMD-11H' ) || false !== strpos( $model, 'RMD11H' ) ) {
                        return new Configrator_Driver_RMD11H( $host, $ctx );
                }
                // v0.15.0 — HG8245H (اولین مدل WiFiدار خانواده؛ شل whitelist → مسیر نوشتن وب).
                if ( false !== strpos( $model, 'HG8245' ) ) {
                        return new Configrator_Driver_HG8245H( $host, $ctx );
                }
                // HG8120C و بقیه خانواده WAP هوآوی (پایه خانواده).
                return new Configrator_Driver_HG8120C( $host, $ctx );
        }
}
