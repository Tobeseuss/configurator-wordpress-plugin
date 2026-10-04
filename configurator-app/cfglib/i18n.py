"""Bilingual strings (fa/en) for the Configurator app."""

_STRINGS = {
    "fa": {
        "app_title": "Configurator — پیکربندی مودم فیبر نوری",
        "site_url": "آدرس سایت",
        "api_key": "کلید API",
        "connect": "اتصال",
        "reset_creds": "تغییر/حذف کلید ذخیره‌شده",
        "connected_as": "متصل به سرور به‌عنوان",
        "refresh_db": "بروزرسانی از سرور",
        "last_sync": "آخرین همگام‌سازی",
        "models": "مدل‌های مودم",
        "profiles": "پروفایل‌ها",
        "host": "آدرس مودم",
        "conn_test": "تست اتصال",
        "detect": "شناسایی مودم",
        "apply": "اعمال پروفایل",
        "log": "لاگ عملیات",
        "reachable": "مودم در دسترس است — نیازی به قطع اینترنت نیست.",
        "not_reachable": "اتصال به مودم برقرار نشد؛ اینترنت را قطع و فقط به مودم وصل شوید یا IP کارت شبکه را اصلاح کنید.",
        "model_detected": "مودم شناسایی شد",
        "sync_done": "دیتابیس مدل‌ها و پروفایل‌ها بروزرسانی شد",
        "key_saved": "کلید ذخیره شد — دفعات بعد پرسیده نمی‌شود",
        "err_key": "کلید API نامعتبر است یا سایت در دسترس نیست",
        "working": "در حال اجرا…",
        "exit": "خروج",
        "settings_menu": "تنظیمات اتصال",
        "lang_menu": "زبان / Language",
    },
    "en": {
        "app_title": "Configurator — fiber modem provisioning",
        "site_url": "Site URL",
        "api_key": "API key",
        "connect": "Connect",
        "reset_creds": "Change/remove stored key",
        "connected_as": "Connected to server as",
        "refresh_db": "Update from server",
        "last_sync": "Last sync",
        "models": "Modem models",
        "profiles": "Profiles",
        "host": "Modem address",
        "conn_test": "Connection test",
        "detect": "Detect modem",
        "apply": "Apply profile",
        "log": "Operation log",
        "reachable": "Modem reachable — no need to disconnect your internet.",
        "not_reachable": "Modem not reachable; disconnect internet, connect only to the modem, or fix your NIC IP.",
        "model_detected": "Modem detected",
        "sync_done": "Models & profiles database updated",
        "key_saved": "Key saved — will not be asked again",
        "err_key": "Invalid API key or site unreachable",
        "working": "Working…",
        "exit": "Exit",
        "settings_menu": "Connection settings",
        "lang_menu": "Language / زبان",
    },
}


class I18n:
    lang = "fa"

    @classmethod
    def t(cls, key):
        return _STRINGS.get(cls.lang, _STRINGS["fa"]).get(key, key)
