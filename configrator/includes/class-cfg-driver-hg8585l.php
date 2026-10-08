<?php
/**
 * درایور HG8585L — ترمینال GPON/EPON هوآوی (Dopra/HULK2).
 *
 * کالبدشکافی زنده از طریق پل میدانی (۲۰۲۶-۱۰-۰۸، research/HG8585L-RESEARCH.md):
 *   - ModelName = HG8585L، سخت‌افزار 1746.A (hard_version فایل: 9F6.A)؛
 *     فریمور V3R017C10S120 (standby: V3R016C10S138)، uboot 2010.03
 *   - این مدل هوآوی خالص است (بنر تلنت «Welcome Visiting Huawei Home Gateway»،
 *     ManufacturerOUI 00259E، هسته EchoLife_WAP 3.10.53-HULK2، BusyBox 1.18.4)؛
 *     وب با برند اپراتور «Internet Box 1000» عرضه می‌شود
 *   - بدون وایفای (تأیید سه‌گانه: تأیید کاربر + وب بدون wlan + wifi_param بلااستفاده؛
 *     iwpriv/iwconfig در BusyBox فقط ابزار عمومی خانواده‌اند)
 *   - همان معماری کانفیگ: /mnt/jffs2/hw_ctree.xml + hw_ctree_bak.xml +
 *     hw_default_ctree.xml — هر سه در فرمت بومی 01 00 00 00 + AES (مثل ZG1200-E1/NZT)
 *   - همان زنجیره دسترسی: telnet root/admin → WAP> → su (بی‌رمز) → shell
 *   - voice_h248sip فعال است (پورت POTS) — بلوک Voice/SIP خانواده معتبر است
 *   - /sbin/reboot اسکریپت شل است (umount -f /mnt/jffs2 …) → نردبان ریبوت
 *     v0.12.0 (shell reboot → CLI reset → busybox -f) لازم و کافی است
 *   - سریال نمونه آزمایشی: 48575443FF361763 (پیشوند HWTC) — display sn کار می‌کند
 *   - کلید AES در /etc/wap/aes_string (hex:13395537D2730554) یافت شد ولی
 *     الگوریتم کامل رمزگشایی بومی باز است — مسیر نوشتن gzip به آن نیازی ندارد
 *
 * بنابراین کل پایپ‌لاین درایور HG8120C (خانواده WAP هوآوی) روی این مدل هم
 * معتبر است؛ این کلاس فقط هویت درایور و متادیتا را متفاوت می‌کند.
 *
 * @package configrator
 */

if ( ! defined( 'ABSPATH' ) ) {
        exit;
}

class Configrator_Driver_HG8585L extends Configrator_Driver_HG8120C {

        /**
         * شناسایی با بازنویسی هویت درایور.
         *
         * @return array
         */
        public function detect() {
                $info           = parent::detect();
                $info['driver'] = 'hg8585l';
                // این مدل هرگز وایفای ندارد (تأیید زنده: وب بدون wlan + wifi_param بلااستفاده).
                $info['wifi']   = false;
                return $info;
        }
}
