<?php
/**
 * درایور NZT-8120C — ترمینال GPON با پلتفرم هوآوی (Dopra/HULK2).
 *
 * کالبدشکافی زنده از طریق پل میدانی (۲۰۲۶-۱۰-۰۸، research/NZT-8120C-RESEARCH.md):
 *   - ModelName = NZT-8120C، سخت‌افزار 1746.A، فریمور V3R017C10S120 (V300R017C10SPC120B075)
 *   - این مدل بازبرند NZT از سخت‌افزار HG8120C است (boardtype.cfg همین برد،
 *     product="HG8120C"؛ OUI یکسان 00259E) — بنر وب «Internet Box 1000»
 *   - بدون وایفای (نبود رادیو/WLANConfiguration — هم‌ساخت HG8120C)
 *   - همان معماری کانفیگ: /mnt/jffs2/hw_ctree.xml + hw_ctree_bak.xml
 *     (هر دو فایل در حالت بومی 01 00 00 00 + AES — مثل ZG1200-E1)
 *   - همان زنجیره دسترسی: telnet root/admin → WAP> → su (بی‌رمز) → shell
 *   - voice_h248sip فعال است (پورت POTS) — بلوک Voice/SIP خانواده معتبر است
 *   - سریال نمونه آزمایشی: 48575443308EF8AD (پیشوند HWTC) — display sn کار می‌کند
 *
 * بنابراین کل پایپ‌لاین درایور HG8120C (خانواده WAP هوآوی) روی این مدل هم
 * معتبر است؛ این کلاس فقط هویت درایور و متادیتا را متفاوت می‌کند.
 *
 * @package configrator
 */

if ( ! defined( 'ABSPATH' ) ) {
	exit;
}

class Configrator_Driver_NZT8120C extends Configrator_Driver_HG8120C {

	/**
	 * شناسایی با بازنویسی هویت درایور.
	 *
	 * @return array
	 */
	public function detect() {
		$info           = parent::detect();
		$info['driver'] = 'nzt8120c';
		// این مدل هرگز وایفای ندارد (تأیید زنده: نبود WLANConfiguration + وب بدون wlanFlag).
		$info['wifi']   = false;
		return $info;
	}
}
