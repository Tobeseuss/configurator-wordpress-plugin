<?php
/**
 * سیستم لاگ پیشرفته: برای هر عملیات یک فایل لاگ با کل مکالمه تلنت،
 * گام‌ها، خطاها و زمینه (مدل/میزبان/کاربر) — برای ارسال به پشتیبانی.
 *
 * فایل‌ها در uploads/configrator/logs/ نگهداری می‌شوند (محافظت‌شده با .htaccess).
 *
 * @package configrator
 */

if ( ! defined( 'ABSPATH' ) ) {
        exit;
}

class Configrator_Logger {

        /** @var array شناسه‌های فعال در این درخواست */
        private static $active = array();

        /**
         * شروع یک عملیات لاگ‌شده.
         *
         * @param string $op  نام عملیات: detect|discover|prepare|flash|verify|ping|probe.
         * @param array  $ctx زمینه: host, model, profile_id, ...
         * @return string شناسه لاگ.
         */
        public static function start( $op, $ctx = array() ) {
                Configrator_Plugin::ensure_storage_dirs();
                $id   = $op . '-' . gmdate( 'Ymd-His' ) . '-' . wp_generate_password( 4, false, false );
                $path = self::path( $id );
                $head = sprintf(
                        "===== CONFIGRATOR LOG =====\noperation : %s\nstarted   : %s\nuser      : #%d %s\ncontext   : %s\n----------\n",
                        $op,
                        current_time( 'mysql' ),
                        get_current_user_id(),
                        wp_get_current_user() ? wp_get_current_user()->user_login : '',
                        wp_json_encode( $ctx, JSON_UNESCAPED_UNICODE )
                );
                @file_put_contents( $path, $head, LOCK_EX );
                self::$active[ $id ] = true;
                return $id;
        }

        /**
         * ثبت یک خط.
         *
         * @param string $id    شناسه.
         * @param string $line  متن.
         * @param string $level info|warn|error|debug|tx|rx.
         */
        public static function add( $id, $line, $level = 'info' ) {
                if ( ! $id || ! isset( self::$active[ $id ] ) ) {
                        return;
                }
                $line = trim( str_replace( array( "\r", "\n\n" ), array( '', "\n" ), (string) $line ) );
                if ( '' === $line ) {
                        return;
                }
                @file_put_contents( self::path( $id ), sprintf( "[%s] [%s] %s\n", gmdate( 'H:i:s' ), $level, $line ), FILE_APPEND | LOCK_EX );
        }

        public static function error( $id, $msg ) {
                self::add( $id, 'EXCEPTION: ' . $msg, 'error' );
        }

        /**
         * پایان عملیات.
         *
         * @param string $id     شناسه.
         * @param string $status ok|fail|partial.
         * @param string $note   توضیح نهایی.
         */
        public static function finish( $id, $status, $note = '' ) {
                if ( ! $id || ! isset( self::$active[ $id ] ) ) {
                        return;
                }
                @file_put_contents( self::path( $id ), sprintf( "----------\nfinished  : %s\nstatus    : %s %s\n", current_time( 'mysql' ), strtoupper( $status ), $note ), FILE_APPEND | LOCK_EX );
                unset( self::$active[ $id ] );
        }

        public static function path( $id ) {
                $id = preg_replace( '/[^a-z0-9\-]/i', '', (string) $id );
                return Configrator_Plugin::storage_path( 'logs/' . $id . '.log' );
        }

        /**
         * فهرست لاگ‌ها (تازه‌ترین اول).
         *
         * @return array فهرست ['id'=>, 'size'=>, 'mtime'=>]
         */
        public static function list_logs() {
                $dir = Configrator_Plugin::storage_path( 'logs' );
                $out = array();
                if ( is_dir( $dir ) ) {
                        foreach ( glob( $dir . '/*.log' ) as $f ) {
                                $out[] = array(
                                        'id'    => basename( $f, '.log' ),
                                        'size'  => filesize( $f ),
                                        'mtime' => filemtime( $f ),
                                );
                        }
                }
                usort( $out, function ( $a, $b ) {
                        return strcmp( $b['id'], $a['id'] );
                } );
                return array_slice( $out, 0, 200 );
        }

        /**
         * خواندن محتوای یک لاگ (یا دنباله آن).
         *
         * @param string $id   شناسه.
         * @param int    $tail تعداد خطوط انتهایی (0 = همه).
         * @return string|null
         */
        public static function read( $id, $tail = 0 ) {
                $path      = self::path( $id );
                if ( ! is_file( $path ) ) {
                        return null;
                }
                $content = file_get_contents( $path );
                if ( $tail > 0 ) {
                        $lines   = explode( "\n", $content );
                        $content = implode( "\n", array_slice( $lines, -$tail ) );
                }
                return $content;
        }

        /**
         * حذف لاگ‌های قدیمی‌تر از N روز (به‌صورت بهینه در admin_init).
         *
         * @param int $days روز.
         */
        public static function prune( $days = 30 ) {
                $dir  = Configrator_Plugin::storage_path( 'logs' );
                $cut  = time() - $days * DAY_IN_SECONDS;
                if ( is_dir( $dir ) ) {
                        foreach ( glob( $dir . '/*.log' ) as $f ) {
                                if ( filemtime( $f ) < $cut ) {
                                        @unlink( $f );
                                }
                        }
                }
        }

        /**
         * حذف یک لاگ (v0.16.4 — درخواست مالک: امکان حذف لاگ‌ها).
         *
         * @param string $id شناسهٔ لاگ.
         * @return bool
         */
        public static function delete( $id ) {
                $path = self::path( $id );
                if ( is_file( $path ) ) {
                        return @unlink( $path );
                }
                return false;
        }

        /**
         * حذف همهٔ لاگ‌ها (v0.16.4 — درخواست مالک).
         *
         * @return int تعداد فایل‌های حذف‌شده.
         */
        public static function delete_all() {
                $dir = Configrator_Plugin::storage_path( 'logs' );
                $n   = 0;
                if ( is_dir( $dir ) ) {
                        foreach ( glob( $dir . '/*.log' ) as $f ) {
                                if ( @unlink( $f ) ) {
                                        $n++;
                                }
                        }
                }
                return $n;
        }
}
