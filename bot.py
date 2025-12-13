import logging
import os
import re
import random
from datetime import datetime, timedelta

from telegram import Update, ChatPermissions, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    ApplicationBuilder,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    ContextTypes,
    filters,
)

from db import DB
from modules import roles as roles_mod

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

TOKEN = os.getenv("BOT_TOKEN")
if not TOKEN:
    raise RuntimeError("Please set BOT_TOKEN environment variable (see config.py.example)")

# in-memory games
guess_games = {}


def is_user_admin(chat_member):
    return chat_member.status in ("administrator", "creator")


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("مرحباً! أرسل /help لعرض الأوامر.")


async def help_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = (
        "أوامر الإدارة:\n"
        "/ban - حظر مستخدم (reply أو @id)\n"
        "/kick - طرد مستخدم (reply أو @id)\n"
        "/mute - كتم (reply أو @id)\n"
        "/unmute - فك الكتم\n"
        "/warn - إضافة إنذار\n"
        "/warnings - عرض الإنذارات\n"
        "\nميزات ترفيهية:\n"
        "/guess - لعبة تخمين رقم\n"
        "/dice - رمية نرد\n"
    )
    await update.message.reply_text(text)


async def ban(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.message.chat.type in ("group", "supergroup"):
        return
    bot = context.bot
    sender = await bot.get_chat_member(update.effective_chat.id, update.effective_user.id)
    if not is_user_admin(sender):
        await update.message.reply_text("فقط الإداريون يمكنهم استخدام هذا الأمر.")
        return
    # target via reply
    if update.message.reply_to_message:
        user_id = update.message.reply_to_message.from_user.id
    elif context.args:
        try:
            user_id = int(context.args[0])
        except Exception:
            await update.message.reply_text("استخدم reply أو id رقمي.")
            return
    else:
        await update.message.reply_text("Reply على رسالة المستخدم أو اكتب معرفه.")
        return
    try:
        await bot.ban_chat_member(update.effective_chat.id, user_id)
        await update.message.reply_text("تم الحظر.")
    except Exception as e:
        await update.message.reply_text(f"خطأ: {e}")


async def setwelcome(update: Update, context: ContextTypes.DEFAULT_TYPE):
    bot = context.bot
    sender = await bot.get_chat_member(update.effective_chat.id, update.effective_user.id)
    if not is_user_admin(sender):
        await update.message.reply_text("فقط الإداريون يمكنهم استخدام هذا الأمر.")
        return
    text = " " .join(context.args) if context.args else (update.message.reply_to_message.text if update.message.reply_to_message else None)
    if not text:
        await update.message.reply_text("استخدم: /setwelcome نص أو رد على رسالة")
        return
    db: DB = context.bot_data.get('db')
    db.set_welcome(update.effective_chat.id, text)
    await update.message.reply_text("تم حفظ رسالة الترحيب.")


async def set_antilink(update: Update, context: ContextTypes.DEFAULT_TYPE):
    bot = context.bot
    sender = await bot.get_chat_member(update.effective_chat.id, update.effective_user.id)
    if not is_user_admin(sender):
        await update.message.reply_text("فقط الإداريون يمكنهم استخدام هذا الأمر.")
        return
    if not context.args:
        await update.message.reply_text("استخدم: /setantilink on|off")
        return
    val = 1 if context.args[0].lower() in ("on", "1", "true", "enable") else 0
    db: DB = context.bot_data.get('db')
    db.set_setting(update.effective_chat.id, 'anti_link', val)
    await update.message.reply_text(f"تم ضبط منع الروابط: {'مفعل' if val else 'معطل'}")


async def set_antispam(update: Update, context: ContextTypes.DEFAULT_TYPE):
    bot = context.bot
    sender = await bot.get_chat_member(update.effective_chat.id, update.effective_user.id)
    if not is_user_admin(sender):
        await update.message.reply_text("فقط الإداريون يمكنهم استخدام هذا الأمر.")
        return
    if not context.args:
        await update.message.reply_text("استخدم: /setantispam <threshold> <window_seconds>")
        return
    try:
        thresh = int(context.args[0])
        window = int(context.args[1]) if len(context.args) > 1 else 10
    except Exception:
        await update.message.reply_text("قيم غير صحيحة.")
        return
    db: DB = context.bot_data.get('db')
    db.set_setting(update.effective_chat.id, 'anti_spam_threshold', thresh)
    db.set_setting(update.effective_chat.id, 'anti_spam_window', window)
    await update.message.reply_text(f"تم ضبط مضاد السبام: {thresh} رسالة في {window}s")


async def set_warnlimit(update: Update, context: ContextTypes.DEFAULT_TYPE):
    bot = context.bot
    sender = await bot.get_chat_member(update.effective_chat.id, update.effective_user.id)
    if not is_user_admin(sender):
        await update.message.reply_text("فقط الإداريون يمكنهم استخدام هذا الأمر.")
        return
    if not context.args:
        await update.message.reply_text("استخدم: /setwarnlimit <count>")
        return
    try:
        limit = int(context.args[0])
    except Exception:
        await update.message.reply_text("قيمة غير صحيحة.")
        return
    db: DB = context.bot_data.get('db')
    db.set_setting(update.effective_chat.id, 'warn_limit', limit)
    await update.message.reply_text(f"تم ضبط حد الإنذارات إلى {limit}")


async def set_mute_duration(update: Update, context: ContextTypes.DEFAULT_TYPE):
    bot = context.bot
    sender = await bot.get_chat_member(update.effective_chat.id, update.effective_user.id)
    if not is_user_admin(sender):
        await update.message.reply_text("فقط الإداريون يمكنهم استخدام هذا الأمر.")
        return
    if not context.args:
        await update.message.reply_text("استخدم: /setmuteduration <minutes>")
        return
    try:
        minutes = int(context.args[0])
    except Exception:
        await update.message.reply_text("قيمة غير صحيحة.")
        return
    db: DB = context.bot_data.get('db')
    db.set_setting(update.effective_chat.id, 'mute_duration', minutes)
    await update.message.reply_text(f"تم ضبط مدة الكتم الافتراضية إلى {minutes} دقيقة")


async def link_channel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    bot = context.bot
    sender = await bot.get_chat_member(update.effective_chat.id, update.effective_user.id)
    if not is_user_admin(sender):
        await update.message.reply_text("فقط الإداريون يمكنهم استخدام هذا الأمر.")
        return
    if not context.args:
        await update.message.reply_text("استخدم: /linkchannel @channelusername أو id")
        return
    channel = context.args[0]
    db: DB = context.bot_data.get('db')
    db.set_linked_channel(update.effective_chat.id, channel)
    await update.message.reply_text(f"تم ربط القناة: {channel}")


async def show_settings(update: Update, context: ContextTypes.DEFAULT_TYPE):
    db: DB = context.bot_data.get('db')
    s = db.get_settings(update.effective_chat.id)
    text = (
        f"إعدادات المجموعة:\nترحيب: {s.get('welcome') or 'غير محدد'}\n"
        f"منع روابط: {'مفعل' if s.get('anti_link') else 'معطل'}\n"
        f"حد الإنذارات: {s.get('warn_limit')}\n"
        f"مدة الكتم (دقائق): {s.get('mute_duration')}\n"
        f"مضاد سبام: {s.get('anti_spam_threshold')} msgs / {s.get('anti_spam_window')}s\n"
        f"القناة المرتبطة: {s.get('linked_channel') or 'لا توجد'}\n"
    )
    await update.message.reply_text(text)


async def mygroups(update: Update, context: ContextTypes.DEFAULT_TYPE):
    # list groups where the user is admin (by checking settings table)
    if update.effective_chat.type != 'private':
        await update.message.reply_text("استخدم هذا الأمر في المحادثة الخاصة معي.")
        return
    db: DB = context.bot_data.get('db')
    groups = db.get_all_groups()
    bot = context.bot
    choices = []
    for gid in groups:
        try:
            member = await bot.get_chat_member(gid, update.effective_user.id)
            if member.status in ('administrator', 'creator'):
                # fetch title
                chat = await bot.get_chat(gid)
                choices.append((chat.title or str(gid), gid))
        except Exception:
            continue
    if not choices:
        await update.message.reply_text("لم تُعثر على مجموعات يمكنك إدارتها.")
        return
    buttons = [
        [InlineKeyboardButton(text=title, callback_data=f"manage:{gid}")]
        for title, gid in choices
    ]
    await update.message.reply_text("اختر المجموعة لإدارة إعداداتها:", reply_markup=InlineKeyboardMarkup(buttons))


async def manage_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    data = q.data
    if not data.startswith('manage:'):
        return
    chat_id = int(data.split(':', 1)[1])
    db: DB = context.bot_data.get('db')
    s = db.get_settings(chat_id)
    text = (
        f"إعدادات: {chat_id}\nمنع روابط: {'مفعل' if s.get('anti_link') else 'معطل'}\n"
        f"حد الإنذارات: {s.get('warn_limit')}\n"
        f"مدة الكتم: {s.get('mute_duration')} دقيقة\n"
        f"قناة مرتبطة: {s.get('linked_channel') or 'لا'}\n"
    )
    buttons = [
        [InlineKeyboardButton(f"Toggle links ({'ON' if s.get('anti_link') else 'OFF'})", callback_data=f"toggle_antilink:{chat_id}")],
        [InlineKeyboardButton("Set warn limit", callback_data=f"set_warn_ui:{chat_id}")],
        [InlineKeyboardButton("Link channel", callback_data=f"link_channel_ui:{chat_id}")],
    ]
    await q.edit_message_text(text, reply_markup=InlineKeyboardMarkup(buttons))


async def callback_router(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    data = q.data
    db: DB = context.bot_data.get('db')
    if data.startswith('toggle_antilink:'):
        cid = int(data.split(':', 1)[1])
        s = db.get_settings(cid)
        new = 0 if s.get('anti_link') else 1
        db.set_setting(cid, 'anti_link', new)
        await q.edit_message_text(f"تم تحديث منع الروابط: {'مفعل' if new else 'معطل'}")
        return
    if data.startswith('set_warn_ui:'):
        cid = int(data.split(':', 1)[1])
        await q.edit_message_text("أرسل الآن الرقم الجديد لحد الإنذارات باستخدام رسالة عادية.")
        # store state to expect next message - simplified: store in bot_data
        context.bot_data['expect_warn_limit_from'] = cid
        return
    if data.startswith('link_channel_ui:'):
        cid = int(data.split(':', 1)[1])
        await q.edit_message_text("أرسل الآن @channelusername أو id للقناة لربطها.")
        context.bot_data['expect_link_channel_from'] = cid
        return


async def private_text_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    # handles follow-up messages for UI flows
    if update.effective_chat.type != 'private':
        return
    # fallthrough: allow other private commands like creating roles from private chat later


async def create_role_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_chat.type not in ("group", "supergroup"):
        await update.message.reply_text("استخدام هذا الأمر داخل المجموعة كمشرف.")
        return
    bot = context.bot
    sender = await bot.get_chat_member(update.effective_chat.id, update.effective_user.id)
    if not is_user_admin(sender):
        await update.message.reply_text("فقط الإداريون يمكنهم استخدام هذا الأمر.")
        return
    if not context.args:
        await update.message.reply_text("استخدم: /createrole <role_name> [perm1,perm2,...]")
        return
    role_name = context.args[0]
    perms = ''
    if len(context.args) > 1:
        perms = ' '.join(context.args[1:])
    db: DB = context.bot_data.get('db')
    db.create_role(update.effective_chat.id, role_name, perms)
    await update.message.reply_text(f"تم إنشاء الرتبة {role_name} بالصلاحيات: {perms}")


async def setrole_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    # assign a role to a user
    if update.effective_chat.type not in ("group", "supergroup"):
        await update.message.reply_text("استخدام هذا الأمر داخل المجموعة كمشرف.")
        return
    bot = context.bot
    sender = await bot.get_chat_member(update.effective_chat.id, update.effective_user.id)
    if not is_user_admin(sender):
        await update.message.reply_text("فقط الإداريون يمكنهم استخدام هذا الأمر.")
        return
    if update.message.reply_to_message:
        target = update.message.reply_to_message.from_user
    elif context.args:
        try:
            target = int(context.args[0])
            # role name should be next arg
            role_name = context.args[1] if len(context.args) > 1 else None
        except Exception:
            await update.message.reply_text("استخدم reply على المستخدم أو اكتب id ثم اسم الرتبة")
            return
    else:
        await update.message.reply_text("Reply على رسالة المستخدم أو اكتب معرفه ثم اسم الرتبة.")
        return
    role_name = context.args[-1] if context.args else None
    if not role_name:
        await update.message.reply_text("استخدم: /setrole <role_name> كآخر معامل أو reply مع /setrole <role_name>")
        return
    uid = target.id if not isinstance(target, int) else target
    db: DB = context.bot_data.get('db')
    db.set_user_role(update.effective_chat.id, uid, role_name)
    await update.message.reply_text(f"تم تعيين الرتبة {role_name} للمستخدم.")


async def myrole_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_chat.type not in ("group", "supergroup"):
        await update.message.reply_text("استخدم هذا الأمر داخل المجموعة.")
        return
    uid = update.effective_user.id
    db: DB = context.bot_data.get('db')
    role = db.get_user_role(update.effective_chat.id, uid)
    if not role:
        await update.message.reply_text("ليس لديك رتبة خاصة; تعتمد الصلاحيات على كونك إداريًا.")
    else:
        perms = db.get_role_permissions(update.effective_chat.id, role)
        await update.message.reply_text(f"رتبتك: {role}\nصلاحيات: {perms}")
    user = update.effective_user
    db: DB = context.bot_data.get('db')
    text = update.message.text.strip()
    if 'expect_warn_limit_from' in context.bot_data:
        cid = context.bot_data.pop('expect_warn_limit_from')
        try:
            val = int(text)
            db.set_setting(cid, 'warn_limit', val)
            await update.message.reply_text(f"تم ضبط حد الإنذارات للمجموعة {cid} إلى {val}")
        except Exception:
            await update.message.reply_text("قيمة غير صحيحة.")
        return
    if 'expect_link_channel_from' in context.bot_data:
        cid = context.bot_data.pop('expect_link_channel_from')
        db.set_linked_channel(cid, text)
        await update.message.reply_text(f"تم ربط القناة {text} بالمجموعة {cid}")
        return



async def kick(update: Update, context: ContextTypes.DEFAULT_TYPE):
    bot = context.bot
    sender = await bot.get_chat_member(update.effective_chat.id, update.effective_user.id)
    if not is_user_admin(sender):
        await update.message.reply_text("فقط الإداريون يمكنهم استخدام هذا الأمر.")
        return
    if update.message.reply_to_message:
        user_id = update.message.reply_to_message.from_user.id
    elif context.args:
        try:
            user_id = int(context.args[0])
        except Exception:
            await update.message.reply_text("استخدم reply أو id رقمي.")
            return
    else:
        await update.message.reply_text("Reply على رسالة المستخدم أو اكتب معرفه.")
        return
    try:
        await bot.ban_chat_member(update.effective_chat.id, user_id)
        await bot.unban_chat_member(update.effective_chat.id, user_id)
        await update.message.reply_text("تم الطرد.")
    except Exception as e:
        await update.message.reply_text(f"خطأ: {e}")


async def mute(update: Update, context: ContextTypes.DEFAULT_TYPE):
    bot = context.bot
    sender = await bot.get_chat_member(update.effective_chat.id, update.effective_user.id)
    if not is_user_admin(sender):
        await update.message.reply_text("فقط الإداريون يمكنهم استخدام هذا الأمر.")
        return
    if update.message.reply_to_message:
        user_id = update.message.reply_to_message.from_user.id
    elif context.args:
        try:
            user_id = int(context.args[0])
        except Exception:
            await update.message.reply_text("استخدم reply أو id رقمي.")
            return
    else:
        await update.message.reply_text("Reply على رسالة المستخدم أو اكتب معرفه.")
        return
    minutes = 30
    if len(context.args) >= 2:
        try:
            minutes = int(context.args[1])
        except Exception:
            minutes = 30
    until = datetime.utcnow() + timedelta(minutes=minutes)
    try:
        await bot.restrict_chat_member(
            update.effective_chat.id,
            user_id,
            permissions=ChatPermissions(can_send_messages=False),
            until_date=until,
        )
        await update.message.reply_text(f"تم كتم المستخدم لمدة {minutes} دقيقة.")
    except Exception as e:
        await update.message.reply_text(f"خطأ: {e}")


async def unmute(update: Update, context: ContextTypes.DEFAULT_TYPE):
    bot = context.bot
    sender = await bot.get_chat_member(update.effective_chat.id, update.effective_user.id)
    if not is_user_admin(sender):
        await update.message.reply_text("فقط الإداريون يمكنهم استخدام هذا الأمر.")
        return
    if update.message.reply_to_message:
        user_id = update.message.reply_to_message.from_user.id
    elif context.args:
        try:
            user_id = int(context.args[0])
        except Exception:
            await update.message.reply_text("استخدم reply أو id رقمي.")
            return
    else:
        await update.message.reply_text("Reply على رسالة المستخدم أو اكتب معرفه.")
        return
    try:
        await bot.restrict_chat_member(
            update.effective_chat.id,
            user_id,
            permissions=ChatPermissions(can_send_messages=True, can_send_media_messages=True, can_send_other_messages=True, can_add_web_page_previews=True),
        )
        await update.message.reply_text("تم فك الكتم.")
    except Exception as e:
        await update.message.reply_text(f"خطأ: {e}")


async def warn(update: Update, context: ContextTypes.DEFAULT_TYPE):
    db: DB = context.bot_data.get('db')
    if update.message.reply_to_message:
        user = update.message.reply_to_message.from_user
    elif context.args:
        try:
            user = int(context.args[0])
        except Exception:
            await update.message.reply_text("استخدم reply أو id رقمي.")
            return
    else:
        await update.message.reply_text("Reply على رسالة المستخدم أو اكتب معرفه.")
        return
    reason = "" if len(context.args) < 2 else " ".join(context.args[1:])
    try:
        uid = user.id if not isinstance(user, int) else user
        db.add_warning(update.effective_chat.id, uid, reason, created_by=update.effective_user.username or str(update.effective_user.id))
        count = db.count_warnings(update.effective_chat.id, uid)
        await update.message.reply_text(f"تم إضافة إنذار. العدد الآن: {count}")
    except Exception as e:
        await update.message.reply_text(f"خطأ: {e}")


async def warnings_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    db: DB = context.bot_data.get('db')
    if update.message.reply_to_message:
        user = update.message.reply_to_message.from_user
    elif context.args:
        try:
            user = int(context.args[0])
        except Exception:
            await update.message.reply_text("استخدم reply أو id رقمي.")
            return
    else:
        await update.message.reply_text("Reply على رسالة المستخدم أو اكتب معرفه.")
        return
    uid = user.id if not isinstance(user, int) else user
    rows = db.get_warnings(update.effective_chat.id, uid)
    if not rows:
        await update.message.reply_text("لا توجد إنذارات.")
        return
    text = "الإنذارات:\n"
    for r in rows:
        text += f"- {r[3]} (بواسطة {r[4]})\n"
    await update.message.reply_text(text)


async def anti_link_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = update.message
    if not msg or not msg.text:
        return
    if msg.chat.type not in ("group", "supergroup"):
        return
    text = msg.text.lower()
    db: DB = context.bot_data.get('db')
    s = db.get_settings(msg.chat.id)
    if re.search(r"t\.me|telegram\.me|joinchat", text):
        if not s.get('anti_link'):
            return
        bot = context.bot
        member = await bot.get_chat_member(msg.chat.id, msg.from_user.id)
        if is_user_admin(member):
            return
        try:
            await msg.delete()
            await msg.reply_text("تم حذف رابط غير مصرح به.")
        except Exception:
            pass


async def channel_forward_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    # forward channel posts to linked groups
    msg = update.message
    if not msg:
        return
    if msg.chat.type != 'channel':
        return
    channel_id = f"@{msg.chat.username}" if msg.chat.username else str(msg.chat.id)
    db: DB = context.bot_data.get('db')
    groups = db.get_groups_by_linked_channel(channel_id)
    if not groups:
        return
    for gid in groups:
        try:
            await context.bot.copy_message(chat_id=gid, from_chat_id=msg.chat.id, message_id=msg.message_id)
        except Exception:
            pass


# simple anti-spam in-memory
message_timestamps = {}  # key: (chat_id,user_id) -> list of ts


async def anti_spam_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = update.message
    if not msg or msg.chat.type not in ("group", "supergroup"):
        return
    uid_key = (msg.chat.id, msg.from_user.id)
    now = int(datetime.utcnow().timestamp())
    db: DB = context.bot_data.get('db')
    s = db.get_settings(msg.chat.id)
    window = s.get('anti_spam_window', 10)
    thresh = s.get('anti_spam_threshold', 5)
    times = message_timestamps.get(uid_key, [])
    # append and prune
    times = [t for t in times if now - t <= window]
    times.append(now)
    message_timestamps[uid_key] = times
    if len(times) > thresh:
        # take action: add warning and mute for configured duration
        try:
            db.add_warning(msg.chat.id, msg.from_user.id, 'anti-spam', created_by='auto')
            mute_minutes = s.get('mute_duration', 30)
            until = datetime.utcnow() + timedelta(minutes=mute_minutes)
            await context.bot.restrict_chat_member(msg.chat.id, msg.from_user.id, permissions=ChatPermissions(can_send_messages=False), until_date=until)
            await msg.reply_text(f"تم كتم {msg.from_user.full_name} مؤقتاً بسبب السبام.")
        except Exception:
            pass


async def guess_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    target = random.randint(1, 50)
    key = (update.effective_chat.id, update.effective_user.id)
    guess_games[key] = target
    await update.message.reply_text("بدأت لعبة التخمين! خمن رقماً بين 1 و 50.")


async def guess_msg(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.message or not update.message.text:
        return
    try:
        num = int(update.message.text.strip())
    except Exception:
        return
    key = (update.effective_chat.id, update.effective_user.id)
    if key not in guess_games:
        return
    target = guess_games[key]
    if num == target:
        await update.message.reply_text("ممتاز! خمنت الرقم الصحيح.")
        del guess_games[key]
    elif num < target:
        await update.message.reply_text("أعلى!")
    else:
        await update.message.reply_text("أدنى!")


async def dice(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_dice()


async def error_handler(update: object, context: ContextTypes.DEFAULT_TYPE) -> None:
    logger.error(msg="Exception while handling an update:", exc_info=context.error)


def main():
    app = ApplicationBuilder().token(TOKEN).build()
    db = DB("data.db")
    app.bot_data['db'] = db

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_cmd))
    app.add_handler(CommandHandler("ban", ban))
    app.add_handler(CommandHandler("setwelcome", setwelcome))
    app.add_handler(CommandHandler("setantilink", set_antilink))
    app.add_handler(CommandHandler("setantispam", set_antispam))
    app.add_handler(CommandHandler("setwarnlimit", set_warnlimit))
    app.add_handler(CommandHandler("setmuteduration", set_mute_duration))
    app.add_handler(CommandHandler("linkchannel", link_channel))
    app.add_handler(CommandHandler("settings", show_settings))
    app.add_handler(CommandHandler("kick", kick))
    app.add_handler(CommandHandler("mute", mute))
    app.add_handler(CommandHandler("unmute", unmute))
    app.add_handler(CommandHandler("warn", warn))
    app.add_handler(CommandHandler("warnings", warnings_cmd))
    app.add_handler(CommandHandler("guess", guess_start))
    app.add_handler(CommandHandler("dice", dice))
    app.add_handler(CommandHandler("mygroups", mygroups))
    app.add_handler(CommandHandler("createrole", create_role_cmd))
    app.add_handler(CommandHandler("setrole", setrole_cmd))
    app.add_handler(CommandHandler("myrole", myrole_cmd))
    # handlers order: anti-spam -> anti-link -> games
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, anti_spam_handler))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, anti_link_handler))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, guess_msg))
    # channel posts forwarding
    app.add_handler(MessageHandler(filters.ALL & filters.ChatType.CHANNEL, channel_forward_handler))

    # private management handlers (for admins to control their groups via private chat)
    app.add_handler(CallbackQueryHandler(manage_callback, pattern=r'^manage:'))
    app.add_handler(CallbackQueryHandler(callback_router))
    app.add_handler(MessageHandler(filters.TEXT & filters.ChatType.PRIVATE, private_text_handler))

    app.add_error_handler(error_handler)

    logger.info("Bot started")
    app.run_polling()


if __name__ == "__main__":
    main()
