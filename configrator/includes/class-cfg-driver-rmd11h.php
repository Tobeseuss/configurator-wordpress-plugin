<?php
/**
 * درایور RMD-11H — بازبرند EchoLife از سخت‌افزار HG8585L (Dopra/HULK2).
 *
 * کالیبراسیون زنده از طریق پل میدانی (۲۰۲۶-۱۱-۱۸، واحد آزمایشی
 * 485754437E3A9A6C در 192.168.100.1):
 *   - ModelName = RMD-11H؛ توضیح کارخانه «EchoLife RMD-11H GPON/EPON Terminal
 *     (CLASS B+/PX20+/…)»؛ سخت‌افزار 1746.A؛ فریمور V3R017C10S120 (standby
 *     همین)، uboot 2010.03، BusyBox 1.18.4 — دقیقاً همان ساخت HG8585L
 *   - هوآوی خالص: بنر تلنت «Welcome Visiting Huawei Home Gateway»،
 *     ManufacturerOUI 00259E، هسته 3.10.53-HULK2
 *   - بدون وایفای (تأیید زنده: بدون ath0 در ifconfig -a، بدون دیمن وایفای،
 *     `display wlan basic` → ERROR::Command is not right)
 *   - پورت صوت (POTS): دیمن voice فعال است — مثل HG8585L تک‌پورت
 *   - مسیر نوشتن کانفیگ همان خانواده (gzip + شل)؛ مسیر هویت
 *     (hw_boardinfo) هم روی این واحد به‌طور کامل اثبات شد: تغییر سریال و
 *     MAC + بازگردانی (v0.18.1)
 *   - busybox این فریمور md5sum ندارد — وریفای فلش با رفت‌وبرگشت TFTP
 *
 * کل پایپ‌لاین درایور HG8120C/HG8585L معتبر است؛ این کلاس فقط هویت درایور
 * و متادیتا را متفاوت می‌کند.
 *
 * @package configrator
 */

if ( ! defined( 'ABSPATH' ) ) {
        exit;
}

class Configrator_Driver_RMD11H extends Configrator_Driver_HG8585L {

        /**
         * شناسایی با بازنویسی هویت درایور.
         *
         * @return array
         */
        public function detect() {
                $info           = parent::detect();
                $info['driver'] = 'rmd11h';
                // بازبرند بدون وایفای (تأیید زنده ۲۰۲۶-۱۱-۱۸: بدون ath0/دیمن/CLI وایفای).
                $info['wifi']   = false;
                return $info;
        }
}
