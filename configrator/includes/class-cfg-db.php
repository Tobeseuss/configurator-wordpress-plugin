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

	const MODELS_TABLE   = 'configrator_models';
	const PROFILES_TABLE = 'configrator_profiles';

	/**
	 * ساخت جداول در صورت نبود (dbDelta).
	 */
	public static function install() {
		global $wpdb;
		require_once ABSPATH . 'wp-admin/includes/upgrade.php';
		$charset = $wpdb->get_charset_collate();
		$models  = $wpdb->prefix . self::MODELS_TABLE;
		$prof    = $wpdb->prefix . self::PROFILES_TABLE;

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

		dbDelta( $sql1 );
		dbDelta( $sql2 );
	}

	/**
	 * اطمینان از وجود جداول (برای نصب‌های قبلی).
	 */
	public static function ensure() {
		global $wpdb;
		$models = $wpdb->prefix . self::MODELS_TABLE;
		if ( $wpdb->get_var( $wpdb->prepare( 'SHOW TABLES LIKE %s', $models ) ) !== $models ) {
			self::install();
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
						$recipe[ $recipe_key ] = ( 'bool' === ( $group['field_types'][ $field_id ] ?? '' ) ) ? (int) (bool) $val : $val;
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
			}
		}
		if ( $wans ) {
			$recipe['wans'] = $wans;
		}
		return $recipe;
	}
}
