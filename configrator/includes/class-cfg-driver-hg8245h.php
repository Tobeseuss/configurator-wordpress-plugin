<?php
/**
 * درایور HG8245H — ترمینال GPON هوآوی با وایفای 2.4GHz (Dopra/HULK2، V3R016).
 *
 * کالبدشکافی زنده از طریق پل میدانی (۲۰۲۶-۱۰-۰۹، research/HG8245H-RESEARCH.md):
 *   - ModelName = HG8245، ProductClass = HG8245H؛ سخت‌افزار 130DC472؛
 *     فریمور V3R016C10S138 (mini هم‌نسخه)؛ سریال نمونه 485754435E05255F
 *   - **اولین مدل WiFiدار خانواده**: رادیو ath0 Atheros، فقط 2.4GHz
 *     (802.11b/g/n — X_HW_Standard 11bgn)، تا ۴ نمونه WLAN (پنل: SsidNum=1)
 *   - برخلاف V3R017+: فرمان su در این فریمور «چالش-پاسخ» است
 *     (Challenge:XXXXXXXX → رمز ۸کاراکتری مشتق‌شده — الگوریتم در
 *     telnet کتابخانهٔ اپ/ایجنت پیاده شده و زنده تأیید شده است)
 *   - شل این فریمور whitelist است (بدون cat/tftp/cp)؛ بنابراین:
 *       بکاپ = `backup cfg by tftp svrip <ip> remotefile <name>` در
 *              سطح SU_WAP> (فقط پورت ۶۹ — پورت سفارشی RetCode=0xf7204042)
 *       نوشتن = وب `set.cgi` شیء-به-شیء (همان API خود مودم) — آپلود فایل
 *              کامل (cfgfileupload) در تست زنده لایهٔ داینامیک وب را از
 *              کار انداخت و ممنوع شد (بخش ۸ سند پژوهش)
 *       ریبوت = فرمان `reboot` در همان شل whitelist (زنده تأیید شد)
 *   - وب: لاگین tid-cookie (md5 سه‌مرحله‌ای) → login.cgi → sid؛
 *     کاربر پیش‌فرض unitهای یارا: telecomadmin / admintelecom
 *
 * @package configrator
 */

if ( ! defined( 'ABSPATH' ) ) {
	exit;
}

class Configrator_Driver_HG8245H extends Configrator_Driver_HG8120C {

	/**
	 * شناسایی با بازنویسی هویت درایور.
	 *
	 * @return array
	 */
	public function detect() {
		$info           = parent::detect();
		$info['driver'] = 'hg8245h';
		// این مدل وایفای دارد (رادیو ath0، فقط باند 2.4GHz — تأیید زنده:
		// iwconfig ath0 + get wlan basic laninst 1 wlaninst 1).
		$info['wifi']   = true;
		return $info;
	}
}
