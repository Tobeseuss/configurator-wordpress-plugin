<?php
/**
 * درایور ZG1200-E1 — ترمینال GPON با پلتفرم هوآوی (Dopra/HULK2).
 *
 * کالبدشکافی زنده از طریق پل میدانی (۲۰۲۶-۱۰-۰۷، research/ZG1200-E1-RESEARCH.md):
 *   - ModelName = ZG1200-E1، سخت‌افزار 8B7.A، فریمور V3R017C10S125 (V300R017C10SPC125)
 *   - بدون وایفای (نبود زیردرخت WLANConfiguration — هم‌ساخت HG8120C)
 *   - همان معماری کانفیگ: /mnt/jffs2/hw_ctree.xml + hw_ctree_bak.xml (فرمت باینری 01 00 00 00)
 *   - همان زنجیره دسترسی: telnet root/admin → WAP> → su → shell
 *   - هر دو فایل کانفیگ در حالت بومی/رمز بسته‌اند و مسیر نوشتن gzip یکسان است
 *
 * بنابراین کل پایپ‌لاین درایور HG8120C (خانواده WAP هوآوی) روی این مدل هم
 * معتبر است؛ این کلاس فقط هویت درایور و متادیتا را متفاوت می‌کند.
 *
 * @package configrator
 */

if ( ! defined( 'ABSPATH' ) ) {
	exit;
}

class Configrator_Driver_ZG1200E1 extends Configrator_Driver_HG8120C {

	/**
	 * شناسایی با بازنویسی هویت درایور.
	 *
	 * @return array
	 */
	public function detect() {
		$info           = parent::detect();
		$info['driver'] = 'zg1200e1';
		// این مدل هرگز وایفای ندارد (تأیید زنده: web wlanFlag و نبود WLANConfiguration).
		$info['wifi']   = false;
		return $info;
	}
}
