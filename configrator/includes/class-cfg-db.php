<?php
/**
 * لایه دیتابیس: جدول مدل‌های مودم و پروفایل‌های تنظیمات.
 *
 * مدل = تعریف کامل یک مودم (برند، مدل پایه، مسیر کانفیگ، اسکیمای تنظیمات، مستندات)
 * پروفایل = مجموعه مقادیر برای اعمال روی یک مدل (پیش‌فرض، مرکز ۱، مرکز ۲ و ...)
 *
 * @package configrator
 */

if ( ! defined( 'ABSPATH' ) ) {
        exit;
}

class Configrator_DB {

        const MODELS_TABLE        = 'configrator_models';
        const PROFILES_TABLE      = 'configrator_profiles';
        const API_KEYS_TABLE      = 'configrator_api_keys';
        const USER_PROFILES_TABLE = 'configrator_user_profiles';
        const AGENT_JOBS_TABLE    = 'configrator_agent_jobs';

        /**
         * ساخت جداول در صورت نبود (dbDelta).
         */
        public static function install() {
                global $wpdb;
                require_once ABSPATH . 'wp-admin/includes/upgrade.php';
                $charset = $wpdb->get_charset_collate();
                $models  = $wpdb->prefix . self::MODELS_TABLE;
                $prof    = $wpdb->prefix . self::PROFILES_TABLE;
                $keys    = $wpdb->prefix . self::API_KEYS_TABLE;
                $uprof   = $wpdb->prefix . self::USER_PROFILES_TABLE;
                $ajobs   = $wpdb->prefix . self::AGENT_JOBS_TABLE;

                $sql1 = "CREATE TABLE {$models} (
                        id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
                        slug VARCHAR(191) NOT NULL,
                        brand VARCHAR(100) NOT NULL DEFAULT '',
                        base_model VARCHAR(100) NOT NULL DEFAULT '',
                        display_name VARCHAR(191) NOT NULL DEFAULT '',
                        wifi TINYINT NULL DEFAULT NULL,
                        engine VARCHAR(50) NOT NULL DEFAULT 'huawei_igd_xml',
                        config_main VARCHAR(255) NOT NULL DEFAULT '',
                        config_backup VARCHAR(255) NOT NULL DEFAULT '',
                        sw_hint VARCHAR(100) NOT NULL DEFAULT '',
                        schema_json LONGTEXT NULL,
                        docs LONGTEXT NULL,
                        created_at DATETIME NULL,
                        updated_at DATETIME NULL,
                        UNIQUE KEY slug (slug),
                        PRIMARY KEY  (id)
                ) {$charset};";

                $sql2 = "CREATE TABLE {$prof} (
                        id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
                        model_id BIGINT UNSIGNED NOT NULL,
                        name VARCHAR(191) NOT NULL DEFAULT '',
                        is_default TINYINT NOT NULL DEFAULT 0,
                        data_json LONGTEXT NULL,
                        created_at DATETIME NULL,
                        updated_at DATETIME NULL,
                        KEY model_id (model_id),
                        PRIMARY KEY  (id)
                ) {$charset};";

                $sql3 = "CREATE TABLE {$keys} (
                        id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
                        user_id BIGINT UNSIGNED NOT NULL,
                        key_hash VARCHAR(64) NOT NULL,
                        key_raw VARCHAR(191) NOT NULL DEFAULT '',
                        key_prefix VARCHAR(20) NOT NULL DEFAULT '',
                        note VARCHAR(191) NOT NULL DEFAULT '',
                        status VARCHAR(20) NOT NULL DEFAULT 'active',
                        created_at DATETIME NULL,
                        last_used_at DATETIME NULL,
                        last_ip VARCHAR(45) NOT NULL DEFAULT '',
                        UNIQUE KEY key_hash (key_hash),
                        KEY user_id (user_id),
                        PRIMARY KEY  (id)
                ) {$charset};";

                $sql4 = "CREATE TABLE {$uprof} (
                        id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
                        user_id BIGINT UNSIGNED NOT NULL,
                        model_id BIGINT UNSIGNED NOT NULL,
                        name VARCHAR(191) NOT NULL DEFAULT '',
                        is_default TINYINT NOT NULL DEFAULT 0,
                        data_json LONGTEXT NULL,
                        created_at DATETIME NULL,
                        updated_at DATETIME NULL,
                        KEY user_model (user_id, model_id),
                        PRIMARY KEY  (id)
                ) {$charset};";

                $sql5 = "CREATE TABLE {$ajobs} (
                        id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
                        type VARCHAR(50) NOT NULL DEFAULT '',
                        payload LONGTEXT NULL,
                        timeout INT NOT NULL DEFAULT 120,
                        result LONGTEXT NULL,
                        status VARCHAR(20) NOT NULL DEFAULT 'pending',
                        ok TINYINT NULL DEFAULT NULL,
                        agent_id VARCHAR(100) NOT NULL DEFAULT '',
                        agent_version VARCHAR(20) NOT NULL DEFAULT '',
                        target VARCHAR(100) NOT NULL DEFAULT '',
                        created_at DATETIME NULL,
                        claimed_at DATETIME NULL,
                        finished_at DATETIME NULL,
                        KEY status (status),
                        PRIMARY KEY  (id)
                ) {$charset};";

                dbDelta( $sql1 );
                dbDelta( $sql2 );
                dbDelta( $sql3 );
                dbDelta( $sql4 );
                dbDelta( $sql5 );
        }

        /**
         * اطمینان از وجود جداول (برای نصب‌های قبلی).
         */
        public static function ensure() {
                global $wpdb;
                $need = array(
                        $wpdb->prefix . self::MODELS_TABLE,
                        $wpdb->prefix . self::PROFILES_TABLE,
                        $wpdb->prefix . self::API_KEYS_TABLE,
                        $wpdb->prefix . self::USER_PROFILES_TABLE,
                        $wpdb->prefix . self::AGENT_JOBS_TABLE,
                );
                foreach ( $need as $t ) {
                        if ( $wpdb->get_var( $wpdb->prepare( 'SHOW TABLES LIKE %s', $t ) ) !== $t ) {
                                self::install();
                                return;
                        }
                }
                // v0.17.0 — per-machine job targeting: the target column on
                // installs created before 0.17.0 (dbDelta only helps when the
                // table itself is missing, so migrate explicitly).
                $ajobs = $wpdb->prefix . self::AGENT_JOBS_TABLE;
                $cols  = $wpdb->get_col( "DESCRIBE {$ajobs}", 0 );
                if ( is_array( $cols ) && ! in_array( 'target', $cols, true ) ) {
                        $wpdb->query( "ALTER TABLE {$ajobs} ADD COLUMN target VARCHAR(100) NOT NULL DEFAULT '' AFTER agent_version" );
                }
                // v0.21.0 — فایل کانفیگ مدل‌های آزمایشی (huawei_config_bundle).
                $models = $wpdb->prefix . self::MODELS_TABLE;
                $mcols  = $wpdb->get_col( "DESCRIBE {$models}", 0 );
                if ( is_array( $mcols ) && ! empty( $mcols ) && ! in_array( 'bundle_file', $mcols, true ) ) {
                        $wpdb->query( "ALTER TABLE {$models} ADD COLUMN bundle_file VARCHAR(255) NOT NULL DEFAULT '' AFTER config_backup" );
                }
        }

        private static function models_table() {
                global $wpdb;
                return $wpdb->prefix . self::MODELS_TABLE;
        }

        private static function profiles_table() {
                global $wpdb;
                return $wpdb->prefix . self::PROFILES_TABLE;
        }

        /* ---------------- مدل‌ها ---------------- */

        /**
         * ذخیره (درج/به‌روزرسانی) مدل.
         *
         * @param array $data کلیدها: slug, brand, base_model, display_name, wifi, engine,
         *                    config_main, config_backup, sw_hint, schema_json, docs, id (اختیاری).
         * @return int شناسه مدل.
         */
        public static function save_model( $data ) {
                global $wpdb;
                $t = self::models_table();
                $now = current_time( 'mysql' );
                $row = array(
                        'slug'          => sanitize_title( $data['slug'] ),
                        'brand'         => sanitize_text_field( $data['brand'] ?? '' ),
                        'base_model'    => sanitize_text_field( $data['base_model'] ?? '' ),
                        'display_name'  => sanitize_text_field( $data['display_name'] ?? '' ),
                        'wifi'          => isset( $data['wifi'] ) && null !== $data['wifi'] ? (int) $data['wifi'] : null,
                        'engine'        => sanitize_text_field( $data['engine'] ?? 'huawei_igd_xml' ),
                        'config_main'   => sanitize_text_field( $data['config_main'] ?? '' ),
                        'config_backup' => sanitize_text_field( $data['config_backup'] ?? '' ),
                        'sw_hint'       => sanitize_text_field( $data['sw_hint'] ?? '' ),
                        'schema_json'   => isset( $data['schema_json'] ) ? wp_json_encode( $data['schema_json'], JSON_UNESCAPED_UNICODE ) : '',
                        'docs'          => isset( $data['docs'] ) ? (string) $data['docs'] : '',
                        'updated_at'    => $now,
                );
                // v0.22.0 — bundle_file فقط وقتی caller صریحاً فرستاده باشد در
                // رکورد می‌نشیند؛ مهاجرت‌های قدیمی (بازذخیرهٔ اسکیما) نباید فایل
                // کانفیگ مدل‌های #آزمایشی را پاک کنند.
                if ( array_key_exists( 'bundle_file', $data ) ) {
                        $row['bundle_file'] = sanitize_text_field( $data['bundle_file'] );
                }
                if ( empty( $row['slug'] ) ) {
                        $row['slug'] = sanitize_title( $row['base_model'] . ( $row['brand'] ? '-' . $row['brand'] : '' ) );
                }
                if ( ! empty( $data['id'] ) ) {
                        $wpdb->update( $t, $row, array( 'id' => (int) $data['id'] ) );
                        return (int) $data['id'];
                }
                // اگر اسلاگ موجود است، به‌روزرسانی کن.
                $existing = $wpdb->get_var( $wpdb->prepare( "SELECT id FROM {$t} WHERE slug = %s", $row['slug'] ) );
                if ( $existing ) {
                        $wpdb->update( $t, $row, array( 'id' => (int) $existing ) );
                        return (int) $existing;
                }
                $row['created_at'] = $now;
                $wpdb->insert( $t, $row );
                return (int) $wpdb->insert_id;
        }

        public static function get_models() {
                global $wpdb;
                $t = self::models_table();
                return $wpdb->get_results( "SELECT * FROM {$t} ORDER BY display_name ASC", ARRAY_A );
        }

        public static function get_model( $id ) {
                global $wpdb;
                $t = self::models_table();
                return $wpdb->get_row( $wpdb->prepare( "SELECT * FROM {$t} WHERE id = %d", (int) $id ), ARRAY_A );
        }

        public static function get_model_by_base( $base_model ) {
                global $wpdb;
                $t = self::models_table();
                return $wpdb->get_row( $wpdb->prepare( "SELECT * FROM {$t} WHERE UPPER(base_model) = %s LIMIT 1", strtoupper( (string) $base_model ) ), ARRAY_A );
        }

        public static function delete_model( $id ) {
                global $wpdb;
                $wpdb->delete( self::models_table(), array( 'id' => (int) $id ) );
                $wpdb->delete( self::profiles_table(), array( 'model_id' => (int) $id ) );
        }

        /* ---------------- پروفایل‌ها ---------------- */

        /**
         * ذخیره پروفایل.
         *
         * @param array $data کلیدها: id (اختیاری), model_id, name, is_default, data (آرایه مقادیر).
         * @return int
         */
        public static function save_profile( $data ) {
                global $wpdb;
                $t   = self::profiles_table();
                $now = current_time( 'mysql' );
                $row = array(
                        'model_id'   => (int) ( $data['model_id'] ?? 0 ),
                        'name'       => sanitize_text_field( $data['name'] ?? 'بدون نام' ),
                        'is_default' => empty( $data['is_default'] ) ? 0 : 1,
                        'data_json'  => wp_json_encode( $data['data'] ?? new stdClass(), JSON_UNESCAPED_UNICODE ),
                        'updated_at' => $now,
                );
                if ( ! empty( $row['is_default'] ) ) {
                        // فقط یک پروفایل پیش‌فرض برای هر مدل.
                        $wpdb->update( $t, array( 'is_default' => 0 ), array( 'model_id' => $row['model_id'] ) );
                }
                if ( ! empty( $data['id'] ) ) {
                        $wpdb->update( $t, $row, array( 'id' => (int) $data['id'] ) );
                        return (int) $data['id'];
                }
                $row['created_at'] = $now;
                $wpdb->insert( $t, $row );
                return (int) $wpdb->insert_id;
        }

        public static function get_profiles( $model_id ) {
                global $wpdb;
                $t = self::profiles_table();
                return $wpdb->get_results( $wpdb->prepare( "SELECT * FROM {$t} WHERE model_id = %d ORDER BY is_default DESC, name ASC", (int) $model_id ), ARRAY_A );
        }

        public static function get_profile( $id ) {
                global $wpdb;
                $t = self::profiles_table();
                return $wpdb->get_row( $wpdb->prepare( "SELECT * FROM {$t} WHERE id = %d", (int) $id ), ARRAY_A );
        }

        public static function delete_profile( $id ) {
                global $wpdb;
                $wpdb->delete( self::profiles_table(), array( 'id' => (int) $id ) );
        }

        /* ---------------- کلیدهای API ---------------- */

        private static function keys_table() {
                global $wpdb;
                return $wpdb->prefix . self::API_KEYS_TABLE;
        }

        /**
         * ساخت کلید جدید برای کاربر. کلید کامل برگردانده می‌شود و — طبق درخواست
         * مالک (v0.16.4) — برای مشاهده/کپی مجدد در پنل هم ذخیره می‌شود
         * (کلید پل قبلاً هم خام در wp-options ذخیره می‌شد؛ اینجا هم‌سياست).
         *
         * @param int    $user_id شناسه کاربر.
         * @param string $note    توضیح دلخواه.
         * @return array ['id'=>, 'key'=>, 'prefix'=>]
         */
        public static function create_api_key( $user_id, $note = '' ) {
                global $wpdb;
                $t     = self::keys_table();
                $raw   = 'cfgk_' . bin2hex( random_bytes( 20 ) );
                $now   = current_time( 'mysql' );
                $wpdb->insert( $t, array(
                        'user_id'    => (int) $user_id,
                        'key_hash'   => hash( 'sha256', $raw ),
                        'key_raw'    => $raw,
                        'key_prefix' => substr( $raw, 0, 12 ) . '…',
                        'note'       => sanitize_text_field( $note ),
                        'status'     => 'active',
                        'created_at' => $now,
                ) );
                return array( 'id' => (int) $wpdb->insert_id, 'key' => $raw, 'prefix' => substr( $raw, 0, 12 ) . '…' );
        }

        public static function list_api_keys() {
                global $wpdb;
                $t = self::keys_table();
                return $wpdb->get_results( "SELECT k.id, k.user_id, u.user_login, k.key_raw, k.key_prefix, k.note, k.status, k.created_at, k.last_used_at, k.last_ip
                        FROM {$t} k LEFT JOIN {$wpdb->users} u ON u.ID = k.user_id ORDER BY k.id DESC", ARRAY_A );
        }

        public static function revoke_api_key( $id ) {
                global $wpdb;
                $wpdb->update( self::keys_table(), array( 'status' => 'revoked' ), array( 'id' => (int) $id ) );
        }

        public static function delete_api_key( $id ) {
                global $wpdb;
                $wpdb->delete( self::keys_table(), array( 'id' => (int) $id ) );
        }

        /**
         * احراز هویت کلید: برگرداندن ردیف کلید فعال یا null.
         *
         * @param string $raw_key کلید خام.
         * @return array|null
         */
        public static function find_api_key( $raw_key ) {
                global $wpdb;
                if ( '' === trim( (string) $raw_key ) ) {
                        return null;
                }
                $t   = self::keys_table();
                $row = $wpdb->get_row( $wpdb->prepare( "SELECT * FROM {$t} WHERE key_hash = %s AND status = 'active' LIMIT 1", hash( 'sha256', trim( $raw_key ) ) ), ARRAY_A );
                if ( $row ) {
                        $wpdb->update( $t, array( 'last_used_at' => current_time( 'mysql' ), 'last_ip' => isset( $_SERVER['REMOTE_ADDR'] ) ? sanitize_text_field( $_SERVER['REMOTE_ADDR'] ) : '' ), array( 'id' => (int) $row['id'] ) );
                }
                return $row;
        }

        /* ---------------- پروفایل‌های اختصاصی کاربر ---------------- */

        private static function user_profiles_table() {
                global $wpdb;
                return $wpdb->prefix . self::USER_PROFILES_TABLE;
        }

        public static function save_user_profile( $data ) {
                global $wpdb;
                $t   = self::user_profiles_table();
                $now = current_time( 'mysql' );
                $row = array(
                        'user_id'    => (int) ( $data['user_id'] ?? 0 ),
                        'model_id'   => (int) ( $data['model_id'] ?? 0 ),
                        'name'       => sanitize_text_field( $data['name'] ?? 'بدون نام' ),
                        'is_default' => empty( $data['is_default'] ) ? 0 : 1,
                        'data_json'  => wp_json_encode( $data['data'] ?? new stdClass(), JSON_UNESCAPED_UNICODE ),
                        'updated_at' => $now,
                );
                if ( ! empty( $row['is_default'] ) ) {
                        $wpdb->query( $wpdb->prepare( "UPDATE {$t} SET is_default = 0 WHERE user_id = %d AND model_id = %d", $row['user_id'], $row['model_id'] ) );
                }
                if ( ! empty( $data['id'] ) ) {
                        $wpdb->update( $t, $row, array( 'id' => (int) $data['id'] ) );
                        return (int) $data['id'];
                }
                $row['created_at'] = $now;
                $wpdb->insert( $t, $row );
                return (int) $wpdb->insert_id;
        }

        public static function get_user_profiles( $user_id, $model_id = 0 ) {
                global $wpdb;
                $t = self::user_profiles_table();
                if ( $model_id > 0 ) {
                        return $wpdb->get_results( $wpdb->prepare( "SELECT * FROM {$t} WHERE user_id = %d AND model_id = %d ORDER BY is_default DESC, name ASC", (int) $user_id, (int) $model_id ), ARRAY_A );
                }
                return $wpdb->get_results( $wpdb->prepare( "SELECT * FROM {$t} WHERE user_id = %d ORDER BY model_id, is_default DESC, name ASC", (int) $user_id ), ARRAY_A );
        }

        public static function get_user_profile( $id ) {
                global $wpdb;
                $t = self::user_profiles_table();
                return $wpdb->get_row( $wpdb->prepare( "SELECT * FROM {$t} WHERE id = %d", (int) $id ), ARRAY_A );
        }

        public static function delete_user_profile( $id ) {
                global $wpdb;
                $wpdb->delete( self::user_profiles_table(), array( 'id' => (int) $id ) );
        }

        /* ---------------- کارهای ایجنت (پل توسعه) ---------------- */

        private static function agent_jobs_table() {
                global $wpdb;
                return $wpdb->prefix . self::AGENT_JOBS_TABLE;
        }

        /**
         * درج کار جدید در صف ایجنت.
         *
         * @param string $type    نوع کار.
         * @param array  $params  پارامترها.
         * @param int    $timeout سقف اجرا (ثانیه).
         * @param string $target  شناسهٔ ماشین مقصد (خالی = هر ایجنتی).
         * @return int شناسه کار.
         */
        public static function create_agent_job( $type, $params = array(), $timeout = 120, $target = '' ) {
                global $wpdb;
                $t   = self::agent_jobs_table();
                $now = current_time( 'mysql' );
                $wpdb->insert( $t, array(
                        'type'       => strtolower( preg_replace( '/[^a-z0-9_.\-]/i', '', (string) $type ) ), // نقطهٔ نوع‌ها (telnet.run) حفظ شود
                        'payload'    => wp_json_encode( is_array( $params ) ? $params : array(), JSON_UNESCAPED_UNICODE ),
                        'timeout'    => (int) $timeout,
                        'status'     => 'pending',
                        'target'     => sanitize_text_field( (string) $target ),
                        'created_at' => $now,
                ) );
                return (int) $wpdb->insert_id;
        }

        /**
         * کارهای در انتظار را برای یک ایجنت قفل می‌کند و برمی‌گرداند.
         * کارهای ادعاشدهِ قدیمی (بیش از CLAIM_TTL) اول به صف برمی‌گردند.
         *
         * @param string $agent_id شناسه ایجنت.
         * @param int    $limit    حداکثر تعداد.
         * @return array
         */
        public static function claim_agent_jobs( $agent_id, $limit = 5 ) {
                global $wpdb;
                $t   = self::agent_jobs_table();
                $now = current_time( 'mysql' );
                // رها کردن ادعاهای مرده.
                $wpdb->query( $wpdb->prepare(
                        "UPDATE {$t} SET status = 'pending', claimed_at = NULL WHERE status = 'claimed' AND claimed_at IS NOT NULL AND claimed_at < DATE_SUB(%s, INTERVAL %d SECOND)",
                        $now,
                        (int) apply_filters( 'configrator_agent_claim_ttl', 900 )
                ) );
                $ids = $wpdb->get_col( $wpdb->prepare(
                        "SELECT id FROM {$t} WHERE status = 'pending' AND (target = '' OR target = %s) ORDER BY id ASC LIMIT %d",
                        sanitize_text_field( (string) $agent_id ),
                        (int) $limit
                ) );
                if ( ! $ids ) {
                        return array();
                }
                $in = implode( ',', array_map( 'intval', $ids ) );
                $wpdb->query( $wpdb->prepare( "UPDATE {$t} SET status = 'claimed', claimed_at = %s, agent_id = %s WHERE id IN ({$in})", $now, sanitize_text_field( (string) $agent_id ) ) );
                return $wpdb->get_results( "SELECT * FROM {$t} WHERE id IN ({$in}) ORDER BY id ASC", ARRAY_A );
        }

        /**
         * ذخیره نتیجه یک کار.
         *
         * @param int    $id       شناسه کار.
         * @param bool   $ok       موفقیت.
         * @param mixed  $result   نتیجه (آرایه‌ای که JSON می‌شود).
         * @param string $agent_id شناسه ایجنت.
         * @param string $version  نسخه ایجنت.
         * @return bool
         */
        public static function save_agent_job_result( $id, $ok, $result, $agent_id = '', $version = '' ) {
                global $wpdb;
                $t = self::agent_jobs_table();
                return false !== $wpdb->update( $t, array(
                        'status'        => $ok ? 'done' : 'failed',
                        'ok'            => $ok ? 1 : 0,
                        'result'        => wp_json_encode( $result, JSON_UNESCAPED_UNICODE ),
                        'agent_id'      => sanitize_text_field( (string) $agent_id ),
                        'agent_version' => sanitize_text_field( (string) $version ),
                        'finished_at'   => current_time( 'mysql' ),
                ), array( 'id' => (int) $id ) );
        }

        public static function get_agent_job( $id ) {
                global $wpdb;
                $t = self::agent_jobs_table();
                return $wpdb->get_row( $wpdb->prepare( "SELECT * FROM {$t} WHERE id = %d", (int) $id ), ARRAY_A );
        }

        public static function list_agent_jobs( $limit = 20 ) {
                global $wpdb;
                $t = self::agent_jobs_table();
                return $wpdb->get_results( $wpdb->prepare( "SELECT * FROM {$t} ORDER BY id DESC LIMIT %d", (int) $limit ), ARRAY_A );
        }

        /**
         * شمارش کارها بر اساس وضعیت (برای پایش پل).
         *
         * @param string $status وضعیت (pending/claimed/done/failed) — خالی = همه.
         * @return int
         */
        public static function count_agent_jobs( $status = '' ) {
                global $wpdb;
                $t = self::agent_jobs_table();
                if ( '' === (string) $status ) {
                        return (int) $wpdb->get_var( "SELECT COUNT(*) FROM {$t}" );
                }
                return (int) $wpdb->get_var( $wpdb->prepare( "SELECT COUNT(*) FROM {$t} WHERE status = %s", (string) $status ) );
        }

        /**
         * حذف کارهای تمام‌شده قدیمی (نگهداری روزانه).
         *
         * @param int $days روز نگهداری.
         * @return int/false
         */
        public static function purge_agent_jobs( $days = 7 ) {
                global $wpdb;
                $t = self::agent_jobs_table();
                return $wpdb->query( $wpdb->prepare(
                        "DELETE FROM {$t} WHERE status IN ('done','failed') AND finished_at IS NOT NULL AND finished_at < DATE_SUB(%s, INTERVAL %d DAY)",
                        current_time( 'mysql' ),
                        (int) $days
                ) );
        }

        /**
         * تبدیل داده پروفایل به رِسیپی اعمال (فرم استاندارد درایور).
         * نگاشت بر اساس schema مدل: گروه‌های wan_* به آیتم‌های wans[] و
         * گروه‌های tr069/wifi با map مستقیم به کلیدهای رِسیپی.
         *
         * @param array $model رکورد مدل.
         * @param array $profile رکورد پروفایل.
         * @return array رِسیپی.
         */
        public static function recipe_from_profile( $model, $profile ) {
                $recipe = array();
                $schema = json_decode( (string) ( $model['schema_json'] ?? '' ), true );
                $data   = json_decode( (string) ( $profile['data_json'] ?? '' ), true );
                if ( ! is_array( $schema ) || ! is_array( $data ) ) {
                        return $recipe;
                }
                $wans = array();
                foreach ( ( $schema['groups'] ?? array() ) as $group ) {
                        $gid = $group['id'] ?? '';
                        $map = $group['map'] ?? array();
                        if ( 'tr069' === $gid || 'wifi' === $gid ) {
                                foreach ( $map as $field_id => $recipe_key ) {
                                        if ( isset( $data[ $gid . '.' . $field_id ] ) ) {
                                                $val = $data[ $gid . '.' . $field_id ];
                                                $ftype = $group['field_types'][ $field_id ] ?? '';
                                                if ( 'bool' === $ftype ) {
                                                        $val = (int) (bool) $val;
                                                } elseif ( 'number' === $ftype ) {
                                                        $val = is_numeric( $val ) ? $val + 0 : $val; // int/float برای اعداد.
                                                }
                                                $recipe[ $recipe_key ] = $val;
                                        }
                                }
                                continue;
                        }
                        if ( 0 === strpos( $gid, 'wan_' ) && ! empty( $group['service'] ) ) {
                                $wan = array(
                                        'service' => $group['service'],
                                        'type'    => 'ip',
                                        'enabled' => 0,
                                        'nat'     => 0,
                                );
                                foreach ( ( $group['fields'] ?? array() ) as $f ) {
                                        $fid = $f['id'];
                                        if ( ! isset( $data[ $gid . '.' . $fid ] ) ) {
                                                continue;
                                        }
                                        $val = $data[ $gid . '.' . $fid ];
                                        if ( 'bool' === ( $f['type'] ?? '' ) ) {
                                                $val = (int) (bool) $val;
                                        }
                                        if ( 'enable' === $fid ) {
                                                $wan['enabled'] = (int) (bool) $val;
                                        } elseif ( 'type' === $fid ) {
                                                $wan['type'] = ( 'ppp' === $val ) ? 'ppp' : 'ip';
                                        } elseif ( 'nat' === $fid ) {
                                                $wan['nat'] = (int) (bool) $val;
                                        } elseif ( 'addressing' === $fid ) {
                                                $wan['addressing'] = $val;
                                        } else {
                                                $wan[ $fid ] = $val;
                                        }
                                }
                                $wans[] = $wan;
                                continue;
                        }
                        // v0.12.0 — گروه‌های عمودی جدید (voice/lan/time/system): هر گروه با
                        // نقشهٔ خودش به یک زیردیکشنری از کلیدهای رِسیپی تبدیل می‌شود و
                        // درایور آن را با set_voice/set_lan/set_time/set_system اعمال می‌کند.
                        if ( isset( $group['map'] ) && is_array( $group['map'] ) && ! empty( $group['map'] ) ) {
                                $grp = array();
                                foreach ( $group['map'] as $field_id => $recipe_key ) {
                                        if ( ! isset( $data[ $gid . '.' . $field_id ] ) ) {
                                                continue;
                                        }
                                        $val   = $data[ $gid . '.' . $field_id ];
                                        $ftype = $group['field_types'][ $field_id ] ?? '';
                                        if ( 'bool' === $ftype ) {
                                                $val = (int) (bool) $val;
                                        } elseif ( 'number' === $ftype ) {
                                                $val = is_numeric( $val ) ? $val + 0 : $val;
                                        }
                                        $grp[ $recipe_key ] = $val;
                                }
                                if ( ! empty( $grp ) ) {
                                        $recipe[ $gid ] = $grp;
                                }
                        }
                }
                if ( $wans ) {
                        $recipe['wans'] = $wans;
                }
                return $recipe;
        }
}
