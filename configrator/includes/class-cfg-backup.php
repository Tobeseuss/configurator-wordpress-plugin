<?php
/**
 * مدیریت بکاپ‌ها: باندل ZIP به‌ازای هر عملیات + آرشیو فریمور (dedup بر اساس نسخه).
 *
 * ساختار باندل (zip):
 *   meta.json       ← زمینه (میزبان/مدل/فریمور/تاریخ/پروفایل)
 *   hw_ctree.xml    ← کانفیگ رمزگشایی‌شده (خوانا)
 *   hw_ctree.xml.gz ← دقیقاً همان فایلی که روی مودم بارگذاری شده (برای بازگردانی)
 *   hw_boardinfo    ← هویت سخت‌افزاری مودم
 *   deviceinfo.txt  ← خروجی display deviceInfo/display version
 *   mtd.txt         ← جدول پارتیشن‌های فلش
 *
 * بازگردانی فقط کانفیگ را برمی‌گرداند (فریمور هرگز توسط پلاگین تغییر نمی‌کند و
 * آرشیو فریمور صرفاً برای مقایسه/بازیابی در سطح فلش توسط تکنسین ارشد است).
 *
 * نگهداری باندل‌ها: بر اساس تنظیم backup_retention_hours (پیش‌فرض ۷۲ ساعت).
 * آرشیو فریمور به‌ازای هر نسخه فریمور dedup می‌شود و مشمول حذف زمانی نیست.
 *
 * @package configrator
 */

if ( ! defined( 'ABSPATH' ) ) {
	exit;
}

class Configrator_Backup {

	/**
	 * ساخت باندل ZIP عملیات.
	 *
	 * @param array $a کلیدها: id(اختیاری), host, model, sw, op, profile,
	 *                config_xml, config_gz_path, boardinfo_path, deviceinfo_txt, mtd_txt.
	 * @return array ['id'=>, 'path'=>, 'meta'=>]
	 * @throws RuntimeException
	 */
	public static function create_bundle( $a ) {
		if ( ! class_exists( 'ZipArchive' ) ) {
			throw new RuntimeException( 'افزونه zip در PHP فعال نیست — ساخت باندل بکاپ ممکن نشد' );
		}
		Configrator_Plugin::ensure_storage_dirs();
		$id   = ! empty( $a['id'] ) ? preg_replace( '/[^a-z0-9\-]/i', '', $a['id'] ) : ( 'bundle-' . gmdate( 'Ymd-His' ) . '-' . wp_generate_password( 4, false, false ) );
		$path = self::dir() . '/' . $id . '.zip';

		$meta = array(
			'id'       => $id,
			'host'     => $a['host'] ?? '',
			'model'    => $a['model'] ?? '',
			'sw'       => $a['sw'] ?? '',
			'op'       => $a['op'] ?? 'prepare',
			'profile'  => $a['profile'] ?? '',
			'created'  => current_time( 'mysql' ),
			'plugin'   => CONFIGRATOR_VERSION,
		);

		$zip = new ZipArchive();
		if ( true !== $zip->open( $path, ZipArchive::CREATE | ZipArchive::OVERWRITE ) ) {
			throw new RuntimeException( 'ساخت فایل zip بکاپ ناموفق بود: ' . $path );
		}
		$zip->addFromString( 'meta.json', wp_json_encode( $meta, JSON_PRETTY_PRINT | JSON_UNESCAPED_UNICODE ) );
		if ( ! empty( $a['config_xml'] ) ) {
			$zip->addFromString( 'hw_ctree.xml', $a['config_xml'] );
		}
		if ( ! empty( $a['config_gz_path'] ) && is_readable( $a['config_gz_path'] ) ) {
			$zip->addFile( $a['config_gz_path'], 'hw_ctree.xml.gz' );
		}
		if ( ! empty( $a['boardinfo_path'] ) && is_readable( $a['boardinfo_path'] ) ) {
			$zip->addFile( $a['boardinfo_path'], 'hw_boardinfo' );
		}
		if ( ! empty( $a['deviceinfo_txt'] ) ) {
			$zip->addFromString( 'deviceinfo.txt', $a['deviceinfo_txt'] );
		}
		if ( ! empty( $a['mtd_txt'] ) ) {
			$zip->addFromString( 'mtd.txt', $a['mtd_txt'] );
		}
		$zip->close();

		return array( 'id' => $id, 'path' => $path, 'meta' => $meta );
	}

	/**
	 * فهرست باندل‌ها (تازه‌ترین اول).
	 *
	 * @return array
	 */
	public static function list_bundles() {
		$dir = self::dir();
		$out = array();
		foreach ( glob( $dir . '/bundle-*.zip' ) as $f ) {
			$id   = basename( $f, '.zip' );
			$meta = self::read_meta( $id, $f );
			$out[] = array(
				'id'      => $id,
				'size'    => filesize( $f ),
				'mtime'   => filemtime( $f ),
				'meta'    => $meta,
			);
		}
		usort( $out, function ( $x, $y ) {
			return strcmp( $y['id'], $x['id'] );
		} );
		return $out;
	}

	/**
	 * خواندن meta از داخل zip (بدون استخراج کامل).
	 *
	 * @param string $id   شناسه.
	 * @param string|null $path مسیر (اختیاری).
	 * @return array|null
	 */
	public static function read_meta( $id, $path = null ) {
		if ( ! class_exists( 'ZipArchive' ) ) {
			return null;
		}
		$path = $path ? $path : self::dir() . '/' . preg_replace( '/[^a-z0-9\-]/i', '', $id ) . '.zip';
		if ( ! is_file( $path ) ) {
			return null;
		}
		$zip = new ZipArchive();
		if ( true !== $zip->open( $path ) ) {
			return null;
		}
		$meta = null;
		$raw  = $zip->getFromName( 'meta.json' );
		if ( false !== $raw ) {
			$meta = json_decode( $raw, true );
		}
		$zip->close();
		return $meta;
	}

	/**
	 * استخراج یک فایل از باندل (مثلاً hw_ctree.xml.gz برای بازگردانی).
	 *
	 * @param string $id       شناسه باندل.
	 * @param string $entry    نام فایل داخل zip.
	 * @param string $dest     مسیر مقصد.
	 * @return bool
	 */
	public static function extract_entry( $id, $entry, $dest ) {
		if ( ! class_exists( 'ZipArchive' ) ) {
			return false;
		}
		$path = self::dir() . '/' . preg_replace( '/[^a-z0-9\-]/i', '', $id ) . '.zip';
		if ( ! is_file( $path ) ) {
			return false;
		}
		$zip = new ZipArchive();
		if ( true !== $zip->open( $path ) ) {
			return false;
		}
		$ok = false !== $zip->extractTo( dirname( $dest ) . '/__cfg_extract_tmp__', array( $entry ) );
		if ( $ok ) {
			$src = dirname( $dest ) . '/__cfg_extract_tmp__/' . $entry;
			$ok  = is_file( $src ) && copy( $src, $dest );
			@unlink( $src );
			@rmdir( dirname( $dest ) . '/__cfg_extract_tmp__' );
		}
		$zip->close();
		return $ok;
	}

	/**
	 * ذخیره باندل آپلودشده (zip) برای بازیابی.
	 *
	 * @param string $tmp_src مسیر موقت فایل آپلودی.
	 * @param string $orig_name نام اصلی فایل.
	 * @return array مثل create_bundle.
	 * @throws RuntimeException
	 */
	public static function save_uploaded( $tmp_src, $orig_name ) {
		if ( ! class_exists( 'ZipArchive' ) ) {
			throw new RuntimeException( 'افزونه zip در PHP فعال نیست' );
		}
		if ( ! is_file( $tmp_src ) || filesize( $tmp_src ) < 200 ) {
			throw new RuntimeException( 'فایل آپلودی نامعتبر است' );
		}
		$zip = new ZipArchive();
		if ( true !== $zip->open( $tmp_src ) ) {
			throw new RuntimeException( 'فایل zip قابل باز کردن نیست' );
		}
		$has_cfg = $zip->locateName( 'hw_ctree.xml.gz' ) !== false;
		$raw_meta = $zip->getFromName( 'meta.json' );
		$zip->close();
		if ( ! $has_cfg ) {
			throw new RuntimeException( 'این zip یک باندل بکاپ معتبر نیست (hw_ctree.xml.gz یافت نشد)' );
		}
		$meta      = $raw_meta ? json_decode( $raw_meta, true ) : array();
		$base      = sanitize_file_name( pathinfo( $orig_name, PATHINFO_FILENAME ) );
		$id        = 'bundle-' . gmdate( 'Ymd-His' ) . '-up-' . wp_generate_password( 4, false, false );
		$dest      = self::dir() . '/' . $id . '.zip';
		if ( ! move_uploaded_file( $tmp_src, $dest ) && ! copy( $tmp_src, $dest ) ) {
			throw new RuntimeException( 'ذخیره فایل آپلودی ناموفق بود' );
		}
		$new_meta = array(
			'id'      => $id,
			'host'    => $meta['host'] ?? '',
			'model'   => $meta['model'] ?? '',
			'sw'      => $meta['sw'] ?? '',
			'op'      => 'uploaded',
			'profile' => $meta['profile'] ?? '',
			'created' => current_time( 'mysql' ),
			'plugin'  => CONFIGRATOR_VERSION,
			'orig_name' => $orig_name,
		);
		// بازنویسی meta.json داخل zip.
		$zip = new ZipArchive();
		$zip->open( $dest );
		$zip->addFromString( 'meta.json', wp_json_encode( $new_meta, JSON_PRETTY_PRINT | JSON_UNESCAPED_UNICODE ) );
		$zip->close();
		return array( 'id' => $id, 'path' => $dest, 'meta' => $new_meta );
	}

	public static function delete( $id ) {
		$id = preg_replace( '/[^a-z0-9\-]/i', '', $id );
		@unlink( self::dir() . '/' . $id . '.zip' );
	}

	public static function dir() {
		Configrator_Plugin::ensure_storage_dirs();
		return Configrator_Plugin::storage_path( 'backups' );
	}

	/**
	 * حذف باندل‌های قدیمی‌تر از سقف نگهداری (پیش‌فرض ۷۲ ساعت).
	 *
	 * @param int $hours ساعت.
	 * @return int تعداد حذف‌شده.
	 */
	public static function prune( $hours = 72 ) {
		$hours = max( 1, (int) $hours );
		$cut   = time() - $hours * HOUR_IN_SECONDS;
		$dir   = self::dir();
		$n     = 0;
		if ( is_dir( $dir ) ) {
			foreach ( glob( $dir . '/bundle-*.zip' ) as $f ) {
				if ( filemtime( $f ) < $cut ) {
					@unlink( $f );
					$n++;
				}
			}
		}
		return $n;
	}

	/* ---------------- آرشیو فریمور (dedup بر اساس نسخه) ---------------- */

	public static function fw_dir() {
		$d = Configrator_Plugin::storage_path( 'firmware' );
		if ( ! is_dir( $d ) ) {
			wp_mkdir_p( $d );
		}
		return $d;
	}

	/**
	 * شناسه آرشیو فریمور بر اساس مدل و نسخه نرم‌افزار.
	 */
	public static function fw_id( $model, $sw ) {
		return strtolower( preg_replace( '/[^a-z0-9\-]/i', '', $model . '-' . $sw ) );
	}

	public static function fw_archive_path( $fwid ) {
		return self::fw_dir() . '/' . $fwid . '.zip';
	}

	public static function fw_exists( $fwid ) {
		// کامل = فایل موجود و meta.json داخل آن نوشته شده باشد (fw_finalize در پایان اجرا می‌شود).
		if ( ! is_file( self::fw_archive_path( $fwid ) ) ) {
			return false;
		}
		if ( ! class_exists( 'ZipArchive' ) ) {
			return true;
		}
		$zip = new ZipArchive();
		if ( true !== $zip->open( self::fw_archive_path( $fwid ) ) ) {
			return false;
		}
		$complete = $zip->locateName( 'meta.json' ) !== false;
		$zip->close();
		return $complete;
	}

	/**
	 * ذخیره فایل پارتیشن در آرشیو فریمور (باز/تکمیل/بستن zip).
	 *
	 * @param string $fwid شناسه.
	 * @param string $entry نام داخل zip (مثل mtd11-rootfsA.gz).
	 * @param string $src   مسیر فایل محلی.
	 */
	public static function fw_add_file( $fwid, $entry, $src ) {
		$path = self::fw_archive_path( $fwid );
		$zip  = new ZipArchive();
		$flag = is_file( $path ) ? 0 : ( ZipArchive::CREATE | ZipArchive::OVERWRITE );
		if ( true !== $zip->open( $path, $flag ) ) {
			throw new RuntimeException( 'باز کردن آرشیو فریمور ناموفق بود' );
		}
		$zip->addFile( $src, $entry );
		$zip->close();
	}

	/**
	 * تکمیل آرشیو فریمور با فایل‌های متادیتا.
	 */
	public static function fw_finalize( $fwid, $model, $sw, $mtd_txt ) {
		$path = self::fw_archive_path( $fwid );
		$zip  = new ZipArchive();
		if ( true !== $zip->open( $path ) ) {
			throw new RuntimeException( 'باز کردن آرشیو فریمور ناموفق بود' );
		}
		$zip->addFromString( 'meta.json', wp_json_encode( array(
			'fwid'    => $fwid,
			'model'   => $model,
			'sw'      => $sw,
			'created' => current_time( 'mysql' ),
		), JSON_PRETTY_PRINT | JSON_UNESCAPED_UNICODE ) );
		if ( $mtd_txt ) {
			$zip->addFromString( 'mtd.txt', $mtd_txt );
		}
		$zip->close();
	}

	/**
	 * فهرست آرشیوهای فریمور.
	 */
	public static function fw_list() {
		$out = array();
		foreach ( glob( self::fw_dir() . '/*.zip' ) as $f ) {
			$out[] = array(
				'fwid'    => basename( $f, '.zip' ),
				'size'    => filesize( $f ),
				'mtime'   => filemtime( $f ),
			);
		}
		usort( $out, function ( $x, $y ) {
			return strcmp( $y['fwid'], $x['fwid'] );
		} );
		return $out;
	}
}
