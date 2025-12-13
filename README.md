# Telegram-bot

بوت تيليجرام لإدارة وحماية المجموعات يحتوي على ميزات أساسية للتشغيل السريع.

الملف الرئيسي لتشغيل البوت: `bot.py`

إعداد سريع:

1. أنشئ بيئة افتراضية وركّب الاعتماديات:

```bash
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

2. عيّن متغير البيئة `BOT_TOKEN` برمز البوت الخاص بك:

```bash
export BOT_TOKEN="<your-token-here>"
```

3. شغّل البوت:

```bash
python bot.py
```

ملاحظات ومزايا:
- أوامر إدارة: `/ban`, `/kick`, `/mute`, `/unmute`, `/warn`, `/warnings`
- حماية من الروابط: يحذف الروابط التلقائية غير المصرح بها
- ألعاب بسيطة: `/guess`, `/dice`, `/trivia` (موجودة كقالب)
- يستخدم SQLite (`data.db`) لتخزين الإنذارات والإعدادات
 - إعدادات قابلة للتخصيص لكل مجموعة عبر أوامر: `/setwelcome`, `/setantilink`, `/setantispam`, `/setwarnlimit`, `/setmuteduration`, `/linkchannel`, `/settings`
 - تحكّم من المحادثة الخاصة: `/mygroups` يتيح للإداريين إدارة إعدادات مجموعاتهم عبر واجهة أزرار
 - نظام رُتب وصلاحيات: أوامر `/createrole`, `/setrole`, `/myrole` (قواعد بيانات `roles` و`user_roles`)
 - إعادة توجيه منشورات القناة إلى المجموعات المرتبطة تلقائياً

توسعات مقترحة:
- تكامل مع API أسئلة للمزيد من أسئلة `trivia`
- لوحة إدارة ويب لإعدادات المجموعات
- دعم متعدد اللغات
