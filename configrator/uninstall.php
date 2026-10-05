<?php
/**
 * حذف کامل پلاگین: پاک‌سازی تنظیمات و فایل‌های ذخیره‌شده.
 *
 * @package configrator
 */

if ( ! defined( 'WP_UNINSTALL_PLUGIN' ) ) {
	exit;
}

delete_option( 'configrator_settings' );

$upload = wp_upload_dir();
$base   = trailingslashit( $upload['basedir'] ) . 'configrator';
if ( is_dir( $base ) ) {
	$it = new RecursiveIteratorIterator(
		new RecursiveDirectoryIterator( $base, FilesystemIterator::SKIP_DOTS ),
		RecursiveIteratorIterator::CHILD_FIRST
	);
	foreach ( $it as $file ) {
		if ( $file->isDir() ) {
			@rmdir( $file->getPathname() );
		} else {
			@unlink( $file->getPathname() );
		}
	}
	@rmdir( $base );
}
