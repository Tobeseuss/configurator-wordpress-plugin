<?php
/**
 * مدل‌های «فایل کانفیگ آزمایشی» (v0.21.0).
 *
 * اپراتور فایل بکاپ کانفیگ مودم (خروجی Export Configuration مودم‌های هوآوی —
 * XML با ریشهٔ InternetGatewayDevice) را از پنل مدیریت آپلود می‌کند و یک
 * مدل مودم جدید با موتور huawei_config_bundle ساخته می‌شود. این مدل‌ها با
 * هشتگ #آزمایشی مشخص می‌شوند و وقتی در اپ دسکتاپ انتخاب و اعمال شوند،
 * همان فایل بکاپ روی مودم نوشته می‌شود (مسیر restore-only: پوش gzip +
 * جایگزینی hw_ctree.xml + ریبوت) — بدون رِسیپی و بدون تغییری در بقیهٔ
 * تنظیمات؛ کل کانفیگ مودم همان محتوای فایل آپلودی می‌شود.
 *
 * @package configrator
 */

if ( ! defined( 'ABSPATH' ) ) {
	exit;
}

class Configrator_Bundles {

	const ENGINE = 'huawei_config_bundle';
	const TAG = '#آزمایشی';
	const MAX_BYTES = 2097152; // 2 MB — پوشهٔ واقعی این فایل‌ها ۱۴۰-۱۹۰ کیلوبایت است.

	/**
	 * مسیر پوشهٔ باندل‌ها (uploads/configrator/bundles).
	 *
	 * @return string
	 */
	public static function dir() {
		Configrator_Plugin::ensure_storage_dirs();
		$d = Configrator_Plugin::storage_path( 'bundles' );
		if ( ! is_dir( $d ) ) {
			wp_mkdir_p( $d );
		}
		return $d;
	}

	/**
	 * آدرس عمومی پوشهٔ باندل‌ها.
	 *
	 * @return string
	 */
	public static function url_dir() {
		$u = wp_upload_dir();
		return trailingslashit( $u['baseurl'] ) . 'configrator/bundles';
	}

	/**
	 * آدرس فایل کانفیگ یک مدل باندلی (null برای مدل‌های معمولی).
	 *
	 * @param array $m رکورد مدل.
	 * @return string|null
	 */
	public static function url_for_model( $m ) {
		if ( ( $m['engine'] ?? '' ) !== self::ENGINE || empty( $m['bundle_file'] ) ) {
			return null;
		}
		$slug = preg_replace( '/[^a-z0-9\-]/i', '', (string) ( $m['slug'] ?? '' ) );
		if ( '' === $slug ) {
			return null;
		}
		return self::url_dir() . '/' . $slug . '.xml';
	}

	/**
	 * اعتبارسنجی محتوای فایل: XML با ریشهٔ InternetGatewayDevice و سقف حجم.
	 *
	 * @param string $xml متن فایل.
	 * @return true|string true یا پیام خطا.
	 */
	public static function validate( $xml ) {
		$xml = (string) $xml;
		if ( '' === trim( $xml ) ) {
			return 'فایل خالی است.';
		}
		if ( strlen( $xml ) > self::MAX_BYTES ) {
			return 'فایل بزرگ‌تر از سقف ۲ مگابایت است.';
		}
		$head = substr( ltrim( $xml ), 0, 400 );
		if ( false === strpos( $head, '<InternetGatewayDevice' ) ) {
			return 'فایل کانفیگ معتبر نیست — ریشهٔ XML باید InternetGatewayDevice باشد (خروجی Export Configuration مودم‌های هوآوی).';
		}
		return true;
	}

	/**
	 * ذخیرهٔ محتوای باندل برای اسلاگ مدل. فایل قبلی جایگزین می‌شود.
	 *
	 * @param string $slug اسلاگ مدل.
	 * @param string $xml متن XML.
	 * @return true|string true یا پیام خطا.
	 */
	public static function store( $slug, $xml ) {
		$slug = preg_replace( '/[^a-z0-9\-]/i', '', (string) $slug );
		if ( '' === $slug ) {
			return 'اسلاگ مدل نامعتبر است.';
		}
		$ok = self::validate( $xml );
		if ( true !== $ok ) {
			return $ok;
		}
		// نرمال‌سازی BOM/خطوط (محتوای XML همان‌طور که هست ذخیره می‌شود؛ فقط BOM حذف می‌شود).
		if ( 0 === strpos( $xml, "\xEF\xBB\xBF" ) ) {
			$xml = substr( $xml, 3 );
		}
		$dest = self::dir() . '/' . $slug . '.xml';
		if ( false === file_put_contents( $dest, $xml ) ) {
			return 'نوشتن فایل در پوشهٔ uploads ناموفق بود.';
		}
		return true;
	}

	/**
	 * ساخت/به‌روزرسانی مدل باندلی از فرم آپلود.
	 *
	 * @param array $f کلیدها: base_model, display_name, brand, sw_hint, wifi, xml.
	 * @return array ['ok'=>true, 'id'=>..] یا ['ok'=>false, 'err'=>..].
	 */
	public static function create_or_update_model( $f ) {
		$base = sanitize_text_field( $f['base_model'] ?? '' );
		if ( '' === $base ) {
			return array( 'ok' => false, 'err' => 'نام مدل (Base Model) الزامی است.' );
		}
		$display = sanitize_text_field( $f['display_name'] ?? '' );
		if ( '' === $display ) {
			$display = $base;
		}
		// هشتگ آزمایشی — یک‌بار (اگر از قبل باشد تکرار نمی‌شود).
		if ( false === strpos( $display, self::TAG ) ) {
			$display .= ' ' . self::TAG;
		}
		$slug = sanitize_title( $base );
		$existing = Configrator_DB::get_model_by_base( $base );
		$ok = self::store( $slug, (string) ( $f['xml'] ?? '' ) );
		if ( true !== $ok ) {
			return array( 'ok' => false, 'err' => $ok );
		}
		$schema = array(
			'kind'        => 'config_bundle',
			'description' => 'مدل آزمایشی تعریف‌شده با فایل کانفیگ — اعمال = بازنویسی کل کانفیگ مودم با همین فایل.',
			'bundle_file' => $slug . '.xml',
		);
		$docs = "### مدل آزمایشی (فایل کانفیگ)\n"
			. "- فایل: `{$slug}.xml` (آپلودشده از پنل مدیریت).\n"
			. "- اعمال در اپ: کل کانفیگ مودم با این فایل جایگزین می‌شود (backup خودکار مودم قبل از نوشتن گرفته می‌شود) و مودم ریبوت می‌شود.\n"
			. "- برای مدل شدن دائمی: پس از تأیید عملکرد، مدل را در پنل ویرایش و موتور آن را به huawei_igd_xml تغییر دهید و باندل را حذف کنید.\n";
		$model_id = Configrator_DB::save_model( array(
			'id'           => $existing ? (int) $existing['id'] : 0,
			'slug'         => $slug,
			'brand'        => sanitize_text_field( $f['brand'] ?? 'Experimental' ),
			'base_model'   => $base,
			'display_name' => $display,
			'wifi'         => 0,
			'engine'       => self::ENGINE,
			'config_main'  => '/mnt/jffs2/hw_ctree.xml',
			'config_backup'=> '/mnt/jffs2/hw_ctree_bak.xml',
			'sw_hint'      => sanitize_text_field( $f['sw_hint'] ?? '' ),
			'schema_json'  => $schema,
			'docs'         => $docs,
			'bundle_file'  => $slug . '.xml',
		) );
		return array( 'ok' => true, 'id' => $model_id );
	}
}
