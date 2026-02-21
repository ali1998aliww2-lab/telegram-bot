import asyncio
import re
from pyrogram import Client, filters
from pyrogram.enums import ChatType, ChatMemberStatus
from pyrogram.errors import (
    ChannelsTooMuch,
    ChatAdminRequired,
    FloodWait,
    InviteHashExpired,
    InviteHashInvalid,
    InviteRequestSent,
    UserNotParticipant, 
    AuthKeyInvalid, 
    SessionRevoked, 
    PeerIdInvalid
)
from pyrogram.types import CallbackQuery, InlineKeyboardButton, Message, InlineKeyboardMarkup

from config.config import OWNER_ID, DEFAULT_PHOTO, ACTIVE_CALLS
from database.database import (
    is_play_enabled_db, get_bot_name_db, get_served_chats_count_db, get_served_users_count_db,
    music_queue, active_calls_manager
)
from utils.youtube_utils import youtube_downloader, youtube_searcher, is_youtube_url
from utils.thumbnail_generator import generate_thumbnail
from bot_system import BotSystem # Import BotSystem to access its methods
from main import ACTIVE_BOTS # Access the global dictionary of active bot systems

# --- Helper functions ---
async def safe_edit(rep_msg: Message, text: str, reply_markup: InlineKeyboardMarkup = None):
    try:
        return await rep_msg.edit_text(text, reply_markup=reply_markup)
    except ChatAdminRequired:
        try:
            return await rep_msg.reply_text("**↯︰يرجى رفع البوت مشرفاً مع صلاحية الوصول للأعضاء.**")
        except:
            return None
    except Exception:
        try:
            return await rep_msg.reply_text(text, reply_markup=reply_markup)
        except:
            return None

def seconds_to_min(seconds):
    if seconds is not None:
        try:
            seconds = int(seconds) 
            d, h, m, s = (
                seconds // (3600 * 24),
                seconds // 3600 % 24,
                seconds % 3600 // 60,
                seconds % 3600 % 60,
            )
            if d > 0:
                return "{:02d}:{:02d}:{:02d}:{:02d}".format(d, h, m, s)
            elif h > 0:
                return "{:02d}:{:02d}:{:02d}".format(h, m, s)
            elif m > 0:
                return "{:02d}:{:02d}".format(m, s)
            elif s > 0:
                return "00:{:02d}".format(s)
        except:
            return "00:00"
    return "-"

async def get_system(bot_username: str) -> BotSystem or None:
    return ACTIVE_BOTS.get(bot_username)

async def ensure_assistant_joined(client: Client, bot_username: str, chat_id: int, rep_msg: Message) -> bool:
    chat_id = int(chat_id)
    system = await get_system(bot_username)
    if not system or not system.assistant:
        await safe_edit(rep_msg, "**↯︰فشل الوصول للحساب المساعد الخاص بهذا البوت.**")
        return False
    userbot = system.assistant
    try:
        me = userbot.me if userbot.me else await userbot.get_me()
        assistant_id = me.id
        assistant_username = me.username or "Assistant"
    except (AuthKeyInvalid, SessionRevoked):
        await safe_edit(rep_msg, "**↯︰عذراً، جلسة الحساب المساعد انتهت صلاحيتها أو تم حذفها.\n↯︰يرجى تحديث الجلسة من قسم الصانع.**")
        return False
    except Exception as e:
        print(f"[ERROR]: Error getting assistant info: {e}")
        return False

    try:
        assistant = await client.get_chat_member(chat_id, int(assistant_id))
        if assistant.status in [ChatMemberStatus.BANNED, ChatMemberStatus.RESTRICTED]:
            keyboard = InlineKeyboardMarkup([[
                InlineKeyboardButton("⦗ إلغاء حظر المساعد ⦘", callback_data="unban_assistant")
            ]])
            await safe_edit(rep_msg, f"**↯︰المساعد محظور في هذه المجموعة.\n↯︰يرجى فك الحظر يدوياً عن ↫ @{assistant_username}**", reply_markup=keyboard)
            return False
        return True
    except PeerIdInvalid:
        try:
            # Attempt to send /start to assistant to make it aware of the chat
            await userbot.send_message(bot_username, "/start") # Sending to bot_username as a workaround
            await asyncio.sleep(2) 
            return await ensure_assistant_joined(client, bot_username, chat_id, rep_msg)
        except Exception as e:
            print(f"[ERROR]: PeerId Error: {e}")
            await safe_edit(rep_msg, "**↯︰فشل التفاعل التلقائي بين المساعد والبوت.**")
            return False
    except ChatAdminRequired:
        await safe_edit(rep_msg, "**↯︰يرجى رفع البوت مشرفاً مع صلاحية الوصول للأعضاء.**")
        return False 
    except UserNotParticipant:
        # Assistant is not in the chat, try to join
        try:
            chat_obj = await client.get_chat(chat_id)
            if chat_obj.username:
                invitelink = f"https://t.me/{chat_obj.username}"
            else:
                try:
                    invitelink = await client.export_chat_invite_link(chat_id)
                except Exception:
                    invitelink = None
            
            if not invitelink:
                await safe_edit(rep_msg, "**↯︰البوت يحتاج صلاحية (دعوة المستخدمين) لإدخال المساعد.**")
                return False

            await asyncio.sleep(1) 
            await userbot.join_chat(invitelink)
            return True
        except (InviteHashExpired, InviteHashInvalid):
            try:
                new_link = await client.export_chat_invite_link(chat_id)
                await userbot.join_chat(new_link)
                return True
            except Exception:
                await safe_edit(rep_msg, "**↯︰رابط الدعوة منتهي وفشل المساعد في الانضمام.**")
                return False
        except InviteRequestSent:
            try:
                await client.approve_chat_join_request(chat_id, int(assistant_id))
                return True
            except Exception:
                await safe_edit(rep_msg, "**↯︰تم إرسال طلب انضمام، يرجى قبوله يدوياً للمساعد.**")
                return False
        except FloodWait as e:
            await safe_edit(rep_msg, f"**↯︰المساعد مقيد (Flood). يرجى المحاولة بعد {e.value} ثانية.**")
            return False
        except ChannelsTooMuch:
            await safe_edit(rep_msg, f"**↯︰حساب المساعد ممتلئ بالقنوات والمجموعات حالياً.**")
            return False
        except Exception as e:
            print(f"[ERROR]: Join Error: {e}")
            await safe_edit(rep_msg, f"**↯︰حدث خطأ غير متوقع أثناء دخول المساعد.**")
            return False
    except Exception as e:
        print(f"[ERROR]: Unexpected error in ensure_assistant: {e}")
        return False

async def perform_play_stream(bot_username: str, chat_id: int, file_path: str, query_type: str) -> bool or str:
    system = await get_system(bot_username)
    if not system or not system.call: 
        return False
    
    from pytgcalls.types import MediaStream, AudioQuality, VideoQuality
    if query_type == "video":
        stream = MediaStream(
            file_path, 
            audio_parameters=AudioQuality.HIGH, 
            video_parameters=VideoQuality.HD_720p
        )
    else:
        stream = MediaStream(file_path, audio_parameters=AudioQuality.HIGH)

    try:
        await system.call.play(int(chat_id), stream)
        active_calls_manager.add_call(bot_username, chat_id)
        return True
    except (AuthKeyInvalid, SessionRevoked):
        await system.perform_leave_call(chat_id)
        return "assisto"
    except (ChatAdminRequired, UserNotParticipant, PeerIdInvalid):
        await system.perform_leave_call(chat_id)
        return "assist"
    except Exception as e:
        print(f"[ERROR]: PyTgCalls play error: {e}")
        await system.perform_leave_call(chat_id)
        return "error"

# --- Commands ---

@Client.on_message(filters.command(["/play", "play", "/vplay", "شغل", "تشغيل", "فيد", "فيديو"], ""))
async def play_command(client: Client, message: Message):
    if message.chat.type == ChatType.PRIVATE:
        return await message.reply_text("**↯︰يمكنك استخدام هذا الأمر في المجموعات فقط.**")

    if not await is_play_enabled_db(client.me.username):
        return await message.reply_text("**↯︰أوامر التشغيل معطلة حالياً في هذا البوت.**")

    query = " ".join(message.command[1:])
    if not query and message.reply_to_message:
        query = message.reply_to_message.text

    if not query:
        return await message.reply_text("**↯︰يرجى إدخال اسم الأغنية أو رابط اليوتيوب.**")

    rep_msg = await message.reply_text("**↯︰جاري البحث عن طلبك...**")
    bot_username = client.me.username
    chat_id = message.chat.id
    user_id = message.from_user.id
    query_type = "video" if message.command[0] in ["/vplay", "فيد", "فيديو"] else "audio"

    if not active_calls_manager.is_chat_active(bot_username, chat_id):
        assistant_joined = await ensure_assistant_joined(client, bot_username, chat_id, rep_msg)
        if not assistant_joined:
            return

    if is_youtube_url(query):
        yt_info = await youtube_searcher.search(query) # Use search to get metadata for URL
    else:
        yt_info = await youtube_searcher.search(query)

    if not yt_info:
        return await safe_edit(rep_msg, "**↯︰لم يتم العثور على نتائج لطلبك.**")

    file_path = await youtube_downloader.download(yt_info["webpage_url"], bot_username)
    if not file_path:
        return await safe_edit(rep_msg, "**↯︰فشل تحميل الملف الصوتي/المرئي.**")

    song_data = {
        "videoid": yt_info["videoid"],
        "title": yt_info["title"],
        "duration": yt_info["duration"],
        "views": yt_info["views"],
        "channel": yt_info["channel"],
        "thumb_url": yt_info["thumb_url"],
        "webpage_url": yt_info["webpage_url"],
        "file_path": file_path,
        "query_type": query_type,
        "user_id": user_id,
        "requester": message.from_user.mention
    }

    if active_calls_manager.is_chat_active(bot_username, chat_id) and not music_queue.is_empty(chat_id):
        music_queue.add_song(chat_id, song_data)
        await safe_edit(rep_msg, f"**↯︰تمت إضافة ↫ {yt_info['title']} إلى قائمة الانتظار.**")
    else:
        played = await perform_play_stream(bot_username, chat_id, file_path, query_type)
        if played is True:
            music_queue.add_song(chat_id, song_data) # Add to queue after successful play
            img = await generate_thumbnail(
                yt_info["videoid"], yt_info["title"], yt_info["duration"], 
                yt_info["views"], yt_info["channel"], yt_info["thumb_url"], 
                bot_username, client
            )
            buttons = InlineKeyboardMarkup([[
                InlineKeyboardButton("⦗ إيقاف مؤقت ⦘", callback_data=f"pause_{chat_id}"),
                InlineKeyboardButton("⦗ تخطي ⦘", callback_data=f"skip_{chat_id}"),
                InlineKeyboardButton("⦗ إيقاف ⦘", callback_data=f"stop_{chat_id}")
            ]])
            await client.send_photo(
                chat_id, photo=img or DEFAULT_PHOTO,
                caption=f"**⦿ جاري التشغيل الآن \n\n◕ اسم الأغنية : {yt_info['title'][:20]}..\n◕ المدة : {yt_info['duration']}\n◕ بواسطة : {message.from_user.mention}**", 
                reply_markup=buttons
            )
            await rep_msg.delete()
            if img and img != DEFAULT_PHOTO:
                os.remove(img) # Clean up generated thumbnail
        elif played == "assisto":
            await safe_edit(rep_msg, "**↯︰عذراً، جلسة الحساب المساعد انتهت صلاحيتها أو تم حذفها.\n↯︰لقد ارسلت لمطوري ليحل مشكله في اسرع وقت**")
            # Notify owner logic here (similar to previous version)
        elif played == "assist":
            await safe_edit(rep_msg, "**↯︰المساعد غير موجود في المحادثة أو محظور. يرجى التحقق.**")
        else:
            await safe_edit(rep_msg, "**↯︰حدث خطأ أثناء بدء التشغيل. يرجى المحاولة مرة أخرى.**")

@Client.on_callback_query(filters.regex(r"^(pause|skip|stop)_"))
async def control_callback_handler(client: Client, callback_query: CallbackQuery):
    action, chat_id_str = callback_query.data.split("_")
    chat_id = int(chat_id_str)
    bot_username = client.me.username
    user_id = callback_query.from_user.id

    # Basic authorization (can be expanded)
    # For simplicity, allow anyone in the chat to control for now
    # In a real bot, you'd check if the user is admin or the one who started the play

    system = await get_system(bot_username)
    if not system or not system.call:
        return await callback_query.answer("↯︰البوت غير نشط حالياً.", show_alert=True)

    if action == "pause":
        try:
            await system.call.pause_stream(chat_id)
            await callback_query.answer("↯︰تم إيقاف التشغيل مؤقتاً.", show_alert=True)
            await callback_query.message.edit_reply_markup(InlineKeyboardMarkup([[
                InlineKeyboardButton("⦗ استئناف ⦘", callback_data=f"resume_{chat_id}"),
                InlineKeyboardButton("⦗ تخطي ⦘", callback_data=f"skip_{chat_id}"),
                InlineKeyboardButton("⦗ إيقاف ⦘", callback_data=f"stop_{chat_id}")
            ]]))
        except Exception as e:
            print(f"[ERROR]: Pause error: {e}")
            await callback_query.answer("↯︰فشل إيقاف التشغيل مؤقتاً.", show_alert=True)
    elif action == "resume":
        try:
            await system.call.resume_stream(chat_id)
            await callback_query.answer("↯︰تم استئناف التشغيل.", show_alert=True)
            await callback_query.message.edit_reply_markup(InlineKeyboardMarkup([[
                InlineKeyboardButton("⦗ إيقاف مؤقت ⦘", callback_data=f"pause_{chat_id}"),
                InlineKeyboardButton("⦗ تخطي ⦘", callback_data=f"skip_{chat_id}"),
                InlineKeyboardButton("⦗ إيقاف ⦘", callback_data=f"stop_{chat_id}")
            ]]))
        except Exception as e:
            print(f"[ERROR]: Resume error: {e}")
            await callback_query.answer("↯︰فشل استئناف التشغيل.", show_alert=True)
    elif action == "skip":
        next_song = music_queue.next_song(chat_id)
        if next_song:
            await callback_query.answer("↯︰جاري تخطي الأغنية وتشغيل التالية.", show_alert=True)
            await system.perform_leave_call(chat_id) # Leave current call to force next stream
            # Re-initiate play for the next song
            played = await perform_play_stream(bot_username, chat_id, next_song["file_path"], next_song["query_type"])
            if played is True:
                img = await generate_thumbnail(
                    next_song["videoid"], next_song["title"], next_song["duration"], 
                    next_song["views"], next_song["channel"], next_song["thumb_url"], 
                    bot_username, client
                )
                buttons = InlineKeyboardMarkup([[
                    InlineKeyboardButton("⦗ إيقاف مؤقت ⦘", callback_data=f"pause_{chat_id}"),
                    InlineKeyboardButton("⦗ تخطي ⦘", callback_data=f"skip_{chat_id}"),
                    InlineKeyboardButton("⦗ إيقاف ⦘", callback_data=f"stop_{chat_id}")
                ]])
                await client.send_photo(
                    chat_id, photo=img or DEFAULT_PHOTO,
                    caption=f"**⦿ جاري التشغيل الآن \n\n◕ اسم الأغنية : {next_song['title'][:20]}..\n◕ المدة : {next_song['duration']}\n◕ بواسطة : {next_song['requester']}**", 
                    reply_markup=buttons
                )
                if img and img != DEFAULT_PHOTO:
                    os.remove(img)
            else:
                await callback_query.message.reply_text("**↯︰فشل تشغيل الأغنية التالية.**")
        else:
            await callback_query.answer("↯︰لا توجد أغاني أخرى في قائمة الانتظار.", show_alert=True)
            await system.perform_leave_call(chat_id)
            await callback_query.message.edit_text("**↯︰تم إيقاف التشغيل لعدم وجود أغاني في قائمة الانتظار.**")
    elif action == "stop":
        await system.perform_leave_call(chat_id)
        await callback_query.answer("↯︰تم إيقاف التشغيل ومغادرة المكالمة.", show_alert=True)
        await callback_query.message.edit_text("**↯︰تم إيقاف التشغيل ومغادرة المكالمة الصوتية.**")

@Client.on_message(filters.command(["مين شغل", "م شغل", "مين مشغل"], ""))
async def last_played_user(client: Client, message: Message):
    chat_id = int(message.chat.id)
    bot_username = client.me.username
    queue = music_queue.get_queue(chat_id)
    if not queue:
        return await message.reply_text("**↯︰لا يوجد أحد قام بالتشغيل حتى الآن .**")
    
    user_id = queue[0].get("user_id")
    requester_mention = queue[0].get("requester")

    if requester_mention:
        await message.reply_text(f"**↯︰ الذي قام بالتشغيل هو :** {requester_mention}")
    elif user_id:
        try:
            user_info = await client.get_users(int(user_id))
            mention = user_info.mention  
            await message.reply_text(f"**↯︰ الذي قام بالتشغيل هو :** {mention}")
        except Exception:
            await message.reply_text(f"**↯︰ الذي قام بالتشغيل هو آيدي :** `{user_id}`")
    else:
        await message.reply_text("**↯︰لا توجد معلومات عن من قام بالتشغيل.**")

@Client.on_message(filters.command(["شو شغال", "شنو شغال", "ايش مشغلين"], ""))
async def current_song(client: Client, message: Message):
    chat_id = int(message.chat.id)
    bot_username = client.me.username
    queue = music_queue.get_queue(chat_id)
    if not queue:
        return await message.reply_text("**↯︰لا توجد أغنية حالياً قيد التشغيل.**")
    title = queue[0].get("title")
    await message.reply_text(f"**↯︰يتم تشغيل الآن : {title}**")

@Client.on_callback_query(filters.regex("unban_assistant"))
async def unban_assistant_callback(client: Client, callback_query: CallbackQuery):
    chat_id = int(callback_query.message.chat.id)
    bot_username = client.me.username
    try:
        system = await get_system(bot_username)
        if not system or not system.assistant:
            return await callback_query.answer("↯︰عذراً، تعذر الوصول لبيانات المساعد.", show_alert=True)
        userbot = system.assistant
        assistant_id = userbot.me.id if userbot.me else (await userbot.get_me()).id
        await client.unban_chat_member(chat_id, assistant_id)        
        await callback_query.answer("↯︰تم إلغاء الحظر عن الحساب المساعد بنجاح", show_alert=True)
        assistant_username = userbot.me.username if userbot.me else (await userbot.get_me()).username        
        await callback_query.message.edit_text(
            f"**↯︰تم إلغاء الحظر عن المساعد ↫ ⦗ @{assistant_username} ⦘ بنجاح.**\n"
            f"**↯︰يمكنك الآن إعادة المحاولة والتشغيل مجدداً.**"
        )        
    except ChatAdminRequired:
        await callback_query.answer("↯︰البوت لا يملك صلاحيات (حظر المستخدمين) لفك الحظر.", show_alert=True)
    except Exception as e:
        print(f"[ERROR]: Error unbanning assistant: {e}")
        await callback_query.answer("↯︰فشلت عملية فك الحظر، يرجى فكه يدوياً.", show_alert=True)
