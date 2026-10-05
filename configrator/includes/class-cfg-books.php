<?php
/**
 * کتابچه‌های آموزش تلنت (اصل اساسی ۷).
 *
 * برای هر مدل مودم یک فایل HTML مستقل (بدون وابستگی خارجی، قابل مطالعه آفلاین)
 * تولید می‌شود: کتابچه مدل شناخته‌شده (HG8120C) در پوشه telnet-books پلاگین
 * دست‌نویس و جامع است؛ برای مدل‌های جدید در زمان discovery، یک کتابچه پایه
 * (دانش خانواده + مشخصات مدل) به‌صورت خودکار در uploads ساخته می‌شود.
 *
 * @package configrator
 */

if ( ! defined( 'ABSPATH' ) ) {
	exit;
}

class Configrator_Books {

	/**
	 * مسیر/آدرس کتابچه یک مدل: اول فایل همراه پلاگین، بعد فایل تولیدی uploads؛
	 * اگر هیچ‌کدام نباشد، همان لحظه تولید می‌شود.
	 *
	 * @param array $m رکورد مدل.
	 * @return string|null آدرس عمومی فایل.
	 */
	public static function url_for_model( $m ) {
		$slug = preg_replace( '/[^a-z0-9\-]/i', '', (string) ( $m['slug'] ?? '' ) );
		if ( '' === $slug ) {
			return null;
		}
		$shipped = CONFIGRATOR_DIR . 'telnet-books/' . $slug . '.html';
		if ( is_file( $shipped ) ) {
			return CONFIGRATOR_URL . 'telnet-books/' . $slug . '.html';
		}
		$gen = self::dir() . '/' . $slug . '.html';
		if ( ! is_file( $gen ) ) {
			self::generate_and_store( $m, $gen );
		}
		return self::url_dir() . '/' . $slug . '.html';
	}

	private static function dir() {
		Configrator_Plugin::ensure_storage_dirs();
		$d = Configrator_Plugin::storage_path( 'books' );
		if ( ! is_dir( $d ) ) {
			wp_mkdir_p( $d );
		}
		return $d;
	}

	private static function url_dir() {
		$u = wp_upload_dir();
		return trailingslashit( $u['baseurl'] ) . 'configrator/books';
	}

	private static function generate_and_store( $m, $dest ) {
		$html = self::render_template( $m );
		file_put_contents( $dest, $html );
	}

	/**
	 * قالب کتابچه پایه برای مدل‌های جدید — دانش خانواده + مشخصات مدل.
	 * مدل‌های شناخته‌شده (فعلاً HG8120C) کتابچه دست‌نویس کامل دارند.
	 *
	 * @param array $m رکورد مدل.
	 * @return string HTML کامل RTL.
	 */
	public static function render_template( $m ) {
		$schema  = json_decode( (string) ( $m['schema_json'] ?? '' ), true );
		$groups  = is_array( $schema ) ? ( $schema['groups'] ?? array() ) : array();
		$group_rows = '';
		foreach ( $groups as $g ) {
			$group_rows .= '<tr><td>' . htmlspecialchars( (string) ( $g['title'] ?? '' ), ENT_QUOTES, 'UTF-8' ) . '</td><td>';
			$fs = array();
			foreach ( ( $g['fields'] ?? array() ) as $f ) {
				$fs[] = htmlspecialchars( (string) ( $f['label'] ?? '' ), ENT_QUOTES, 'UTF-8' );
			}
			$group_rows .= implode( '، ', $fs ) . '</td></tr>';
		}
		$brand = htmlspecialchars( (string) ( $m['brand'] ?? '' ), ENT_QUOTES, 'UTF-8' );
		$model = htmlspecialchars( (string) ( $m['base_model'] ?? '' ), ENT_QUOTES, 'UTF-8' );
		$sw    = htmlspecialchars( (string) ( $m['sw_hint'] ?? '' ), ENT_QUOTES, 'UTF-8' );

		return <<<HTML
<!DOCTYPE html>
<html lang="fa" dir="rtl">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>کتابچه تلنت {$brand} {$model}</title>
<style>
body{font-family:Tahoma,Vazirmatn,sans-serif;background:#f5f7fa;color:#1f2937;margin:0;padding:24px;line-height:2}
.card{background:#fff;border:1px solid #e5e7eb;border-radius:12px;padding:18px 22px;margin:14px 0}
h1{color:#1d4ed8}h2{color:#111827;border-bottom:2px solid #eef1f4;padding-bottom:6px}
code,pre{font-family:Consolas,monospace;direction:ltr;text-align:left}
pre{background:#0f172a;color:#e2e8f0;padding:12px;border-radius:8px;overflow-x:auto;font-size:13px}
code{background:#eef2ff;padding:2px 6px;border-radius:4px}
table{border-collapse:collapse;width:100%}td,th{border:1px solid #e5e7eb;padding:8px}
th{background:#f3f4f6}
.warn{background:#fef2f2;border-color:#fecaca}
.ok{background:#ecfdf5;border-color:#a7f3d0}
</style>
</head>
<body>
<h1>کتابچه آموزش تلنت — {$brand} {$model}</h1>
<div class="card ok">این کتابچه به‌صورت خودکار هنگام ثبت مدل ساخته شده است و «دانش پایه خانواده» دستگاه را پوشش می‌دهد. بخش‌های ویژه همین مدل پس از تحقیق میدانی تکمیل و فایل جایگزین می‌شود.</div>

<div class="card"><h2>۱) مشخصات این مدل</h2>
<ul>
<li>مدل پایه: {$model} — برند: {$brand}</li>
<li>فریمور شناخته‌شده: {$sw}</li>
<li>وایفای: {$m['wifi']}</li>
<li>محل کانفیگ: <code>{$m['config_main']}</code> — کپی بوت: <code>{$m['config_backup']}</code></li>
</ul></div>

<div class="card"><h2>۲) اتصال تلنت</h2>
<p>در ویندوز امکان Telnet Client را از Control Panel → Programs → Turn Windows features on/off فعال کنید. سپس در CMD:</p>
<pre>telnet 192.168.100.1
Login: root
Password: admin</pre>
<p>پرامپت <code>WAP&gt;</code> یعنی در سطح کاربر هستید. با <code>su</code> به <code>SU_WAP&gt;</code> و با <code>shell</code> به شل لینوکس <code>WAP(Dopra Linux) #</code> می‌روید. در شل با <code>stty -echo</code> اکو را خاموش کنید.</p></div>

<div class="card"><h2>۳) تنظیمات قابل تغییر این مدل (اسکیمای ثبت‌شده)</h2>
<table><tr><th>گروه</th><th>فیلدها</th></tr>{$group_rows}</table></div>

<div class="card"><h2>۴) دانش پایه خانواده هوآوی WAP</h2>
<ul>
<li>کانفیگ اصلی: <code>/mnt/jffs2/hw_ctree.xml</code> (gzip) — کپی بوت: <code>hw_ctree_bak.xml</code> (همیشه خوانا)</li>
<li>خواندن: <code>zcat /mnt/jffs2/hw_ctree_bak.xml</code> یا انتقال با <code>tftp -p</code></li>
<li>نوشتن: ویرایش XML → <code>gzip</code> → <code>cp</code> روی فلش → <code>sync</code> → <code>reboot</code></li>
<li>هرگز XML نامعتبر ننویسید و قبل از تغییر بکاپ بگیرید.</li>
</ul></div>

<div class="card warn"><h2>۵) هشدارها</h2>
<ul>
<li>با فعال شدن TR-069، اپراتور می‌تواند از راه دور دستگاه را بازپیکربندی کند.</li>
<li>خواندن rootfs «فعال» با dd باعث هنگ دستگاه می‌شود.</li>
<li>نشست‌های تلنت محدودند؛ پیام «too many connections» یعنی اسلات آزاد نیست — چند دقیقه صبر کنید.</li>
</ul></div>

<div class="card">تولیدشده توسط Configrator v{$GLOBALS['CONFIGRATOR_BOOK_VERSION']}</div>
</body></html>
HTML;
	}
}
