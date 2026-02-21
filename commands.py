import asyncio
from pyrogram import Client, filters, enums
from pyrogram.types import Message, InlineKeyboardMarkup, InlineKeyboardButton, CallbackQuery
from config.config import OWNER_ID, ACTIVE_BOTS
import shutil
import os
from database.database import get_bot_name_db, get_group_db, get_channel_db, get_must_join_status_db, set_must_join_status_db, get_join_text_db, set_join_text_db, get_infophoto_text_db, set_infophoto_text_db, set_bot_name_db, set_group_db, set_channel_db, get_served_chats_count_db, get_served_users_count_db, get_bot_data_db
from bot_system import BotSystem

async def get_dev_id_for_bot(bot_username: str) -> int or None:
    from database.database import Bots
    bot_data = await Bots.find_one({"bot_username": bot_username}, {"dev": 1})
    return bot_data.get("dev") if bot_data else None

@Client.on_message(filters.command(["غادر", "غادري"], ""))
async def leave_group_command(client: Client, message: Message):
    bot_username = client.me.username
    dev_id = await get_dev_id_for_bot(bot_username)
    if message.from_user.id not in OWNER_ID and message.from_user.id != dev_id:
        return await message.reply_text("**↯︰فقط المطور يمكنه استخدام الأمر.**")

    if message.chat.type in [enums.ChatType.GROUP, enums.ChatType.SUPERGROUP]:
        kb = InlineKeyboardMarkup([
            [InlineKeyboardButton("⦗ نعم ⦘", callback_data="confirm_leave_yes"),
             InlineKeyboardButton("⦗ لا ⦘", callback_data="confirm_leave_no")]
        ])
        await message.reply_text(f"**↯︰هل تريد فعلاً مغادرة البوت من {message.chat.title}؟**", reply_markup=kb)

@Client.on_callback_query(filters.regex(r"^confirm_leave_"))
async def handle_leave_callback(client: Client, query: CallbackQuery):
    bot_username = client.me.username
    dev_id = await get_dev_id_for_bot(bot_username)
    if int(query.from_user.id) not in OWNER_ID and int(query.from_user.id) != int(dev_id):
        return await query.answer("⚠️ ليس لديك صلاحية تنفيذ هذا الأمر.", show_alert=True)

    if query.data == "confirm_leave_yes":
        await query.message.edit_text("**↯︰يغادر البوت الآن...**")
        await client.leave_chat(query.message.chat.id)
    else:
        await query.message.edit_text("**↯︰تم إلغاء المغادرة.**")

@Client.on_message(filters.command(["⦗ ترويج للبوت ⦘", "ترويج الميوزك"], ""))
async def promote_command(client: Client, message: Message):
    bot_username = client.me.username
    dev_id = await get_dev_id_for_bot(bot_username)
    if message.from_user.id in OWNER_ID or message.from_user.id == dev_id:
        kb = InlineKeyboardMarkup([
            [InlineKeyboardButton("⦗ ترويج بالصورة ⦘", callback_data="promote_photo"),
             InlineKeyboardButton("⦗ ترويج بدون صورة ⦘", callback_data="promote_text")],
            [InlineKeyboardButton("⦗ إلغاء الترويج ⦘", callback_data="promote_cancel")]
        ])
        await message.reply("**↯︰اختر الآن نوع الترويج للبوت:**", reply_markup=kb)
    else:
        await message.reply("**↯︰عذراً، هذا الأمر يخص مطور البوت أو المطور الأساسي فقط.**")

@Client.on_callback_query(filters.regex(r"^promote_"))
async def handle_promote_callbacks(client: Client, query: CallbackQuery):
    bot_username = client.me.username
    dev_id = await get_dev_id_for_bot(bot_username)    
    if query.data == "promote_cancel":
        return await query.message.edit_text("**↯︰تم إلغاء عملية الترويج.**")    
    if query.from_user.id not in OWNER_ID and query.from_user.id != dev_id:
        return await query.answer("⚠️ ليس لديك صلاحية تنفيذ هذا الأمر.", show_alert=True)

    await query.answer("↯︰بدأ الترويج.. يرجى عدم تكرار الأمر لتجنب الحظر.", show_alert=True)
    await query.message.edit_text("**↯︰جاري إعداد الرسالة وبدء النشر الشامل...**")    
    
    bot_name = await get_bot_name_db(bot_username)
    # Fetch developer user info
    dev_user = None
    try:
        dev_user = await client.get_users(dev_id)
    except Exception:
        pass
    username_text = f"@{dev_user.username}" if dev_user and dev_user.username else "غير متاح"

    caption = f"""**↯︰ اهلا بك في بوت {bot_name}
        
↯︰ بوت ميوزك في المجموعات والقنوات
↯︰ الاول من حيث الاداء وسرعة  
↯︰ يمكنك اضافته الى قناتك او مجموعتك
↯︰ سرعه ، امان ، عدم توقف ، خدمات تسليه
↯︰ تحميل من اليوتيوب بالخاص او المجموعه
↯︰ مطور البوت ↫ ⦗ {username_text} ⦘ 
↯︰ معرف البوت ↫⦗ @{bot_username} ⦘**"""
    
    kb = InlineKeyboardMarkup([[InlineKeyboardButton("⦗ أضف البوت إلى مجموعتك ⦘", url=f"https://t.me/{bot_username}?startgroup=True")]])
    
    success = 0
    failed = 0
    uploaded_photo_id = None
    
    # Get served chats and users from the specific bot's database
    from database.database import get_bot_data_db
    bot_db = get_bot_data_db(bot_username)
    
    targets_cursors = [bot_db.chats.find({}), bot_db.users.find({})]
    
    temp_photo = None
    try:
        if query.data == "promote_photo":
            me = await client.get_me()
            if me.photo:
                temp_photo = await client.download_media(me.photo.big_file_id, file_name=f"bot_{bot_username}.jpg")
            else:
                await query.message.edit_text("**↯︰البوت لا يملك صورة بروفايل، سيتم الترويج بدون صورة.**")

        for cursor in targets_cursors:
            async for target in cursor:
                t_id = target.get("chat_id") or target.get("user_id")
                if not t_id: continue
                try:
                    t_id = int(t_id) 
                    if temp_photo and os.path.exists(temp_photo):
                        if not uploaded_photo_id:
                            msg = await client.send_photo(t_id, temp_photo, caption=caption, reply_markup=kb)
                            uploaded_photo_id = msg.photo.file_id
                        else:
                            await client.send_photo(t_id, uploaded_photo_id, caption=caption, reply_markup=kb)
                    else:
                        await client.send_message(t_id, caption, reply_markup=kb)
                    success += 1
                    await asyncio.sleep(0.1) 
                except FloodWait as e:
                    await asyncio.sleep(e.value)
                except Exception:
                    failed += 1
                    continue
        await query.message.reply_text(
            f"**↯︰اكتمل الترويج بنجاح!**\n\n"
            f"**↯︰الناجحة ↫ ⦗ {success} ⦘**\n"
            f"**↯︰الفاشلة ↫ ⦗ {failed} ⦘**"
        )
    except Exception as e:
        print(f"[ERROR]: Error in promotion: {e}")
    finally:
        if temp_photo and os.path.exists(temp_photo):
            os.remove(temp_photo)

@Client.on_message(filters.command(["مطور السورس", "مطور سورس", "⦗ مطور السورس ⦘", "مبرمج السورس", "المبرمج"], ""))
async def source_developer_command(client: Client, message: Message):
    if not message.from_user:
        return
    
    # Assuming OWNER_ID[0] is the source developer's ID
    source_dev_id = OWNER_ID[0] if OWNER_ID else None
    if not source_dev_id:
        return await message.reply_text("**↯︰لم يتم تحديد مطور السورس.**")

    photo_path = None
    try:
        user = await client.get_users(source_dev_id)
        chat = await client.get_chat(source_dev_id) # Get chat to access bio
        name = user.first_name
        bio = chat.bio if chat and chat.bio else "لا يوجد"
        usernames = []
        if user.usernames: 
            usernames.extend([f"@{u.username}" for u in user.usernames])
        elif user.username:
            usernames.append(f"@{user.username}")
        username_text = " ".join(usernames) if usernames else "لا يوجد"
        photo_path = await client.download_media(user.photo.big_file_id) if user.photo else None

        title = message.chat.title or message.chat.first_name
        mention = message.from_user.mention if message.from_user else "مستخدم مخفي"
        notification_text = f"**↯︰هناك من بحاجه للمساعده**\n↯︰العضو ↫ ⦗ {mention} ⦘\n↯︰المكان ↫ ⦗ {title} ⦘"
        try:
            await client.send_message(source_dev_id, notification_text)
        except Exception:
            pass

        caption = f"**↯︰Information programmer ↯.\n          ━─━─────━─────━─━\n↯︰Name ↬ ⦗ {name} ⦘** \n**↯︰User ↫ ⦗ {username_text} ⦘**\n**↯︰Bio ↫ ⦗ {bio} ⦘**"
        reply_markup = InlineKeyboardMarkup([[InlineKeyboardButton(f"⦗ {name} ⦘", user_id=int(source_dev_id))]])
        if photo_path:
            await message.reply_photo(photo=photo_path, caption=caption, reply_markup=reply_markup)
        else:
            await message.reply_text(caption, reply_markup=reply_markup)
    except Exception as e:
        print(f"[ERROR]: Error in source_developer_command: {e}")
    finally:
        if photo_path and os.path.exists(photo_path):
            os.remove(photo_path)

@Client.on_message(filters.command(["المطور", "⦗ مطور البوت ⦘", "panel", "لوحة التحكم"], ""))
async def bot_developer_panel_command(client: Client, message: Message):
    bot_username = client.me.username
    dev_id = await get_dev_id_for_bot(bot_username)
    user_id = message.from_user.id

    if user_id not in OWNER_ID and user_id != dev_id:
        return await message.reply_text("**↯︰هذا الأمر يخص { مطور السورس } أو مطور البوت فقط.**")

    keyboard = InlineKeyboardMarkup(
        [
            [InlineKeyboardButton("⦗ تنظيف المشتركين ⦘", callback_data="panel_clean_users"),
             InlineKeyboardButton("⦗ تنظيف المجموعات ⦘", callback_data="panel_clean_chats")],
            [InlineKeyboardButton("⦗ اعلان البوت ⦘", callback_data="panel_broadcast_panel"),
             InlineKeyboardButton("⦗ الردود العامه ⦘", callback_data="panel_general_replies_panel")],
            [InlineKeyboardButton("⦗ اضف رد عام ⦘", callback_data="panel_add_general_reply"),
             InlineKeyboardButton("⦗ مسح تخزين البوت ⦘", callback_data="panel_clear_bot_storage")],
            [InlineKeyboardButton("⦗ اوامر اخرى ⦘", callback_data="panel_other_commands_panel"),
             InlineKeyboardButton("⦗ الغاء الامر ⦘", callback_data="panel_cancel_command")]
        ]
    )
    await message.reply_text("**↯︰أهلاً بك في لوحة تحكم البوت!**\n\n**↯︰اختر الإجراء الذي تريده:**", reply_markup=keyboard)


@Client.on_callback_query(filters.regex(r"^panel_"))
async def handle_panel_callbacks(client: Client, query: CallbackQuery):
    action = query.data.split("_")[1]
    bot_username = client.me.username
    dev_id = await get_dev_id_for_bot(bot_username)
    user_id = query.from_user.id

    if user_id not in OWNER_ID and user_id != dev_id:
        return await query.answer("⚠️ ليس لديك صلاحية تنفيذ هذا الأمر.", show_alert=True)

    if action == "clean_users":
        await query.answer("جاري تنظيف المشتركين...", show_alert=True)
        bot_db = get_bot_data_db(bot_username)
        deleted_count = 0
        async for user_doc in bot_db.users.find({}):
            try:
                await client.get_users(user_doc["user_id"])
            except Exception:
                await bot_db.users.delete_one({"user_id": user_doc["user_id"]})
                deleted_count += 1
        await query.message.reply_text(f"**↯︰تم تنظيف {deleted_count} مشترك غير موجود.**")
    elif action == "clean_chats":
        await query.answer("جاري تنظيف المجموعات...", show_alert=True)
        bot_db = get_bot_data_db(bot_username)
        deleted_count = 0
        async for chat_doc in bot_db.chats.find({}):
            try:
                await client.get_chat(chat_doc["chat_id"])
            except Exception:
                await bot_db.chats.delete_one({"chat_id": chat_doc["chat_id"]})
                deleted_count += 1
        await query.message.reply_text(f"**↯︰تم تنظيف {deleted_count} مجموعة غير موجودة.**")
    elif action == "broadcast_panel":
        from plugins.broadcast import broadcast_section_command
        await broadcast_section_command(client, query.message)
    elif action == "general_replies_panel":
        await query.message.edit_text("**↯︰لوحة تحكم الردود العامة:**\n\n**↯︰اختر الإجراء:**", reply_markup=InlineKeyboardMarkup([
            [InlineKeyboardButton("⦗ عرض الردود ⦘", callback_data="panel_view_general_replies")],
            [InlineKeyboardButton("⦗ إضافة رد جديد ⦘", callback_data="panel_add_general_reply_start")],
            [InlineKeyboardButton("⦗ حذف رد ⦘", callback_data="panel_delete_general_reply_start")],
            [InlineKeyboardButton("⦗ رجوع ⦘", callback_data="panel_back_to_main")]
        ]))
    elif action == "add_general_reply_start":
        await query.message.edit_text("**↯︰أرسل الآن الكلمة المفتاحية للرد العام (مثال: اهلا).**")
        try:
            keyword_msg = await client.ask(query.message.chat.id, "", timeout=60)
            keyword = keyword_msg.text.strip()
            if not keyword:
                return await query.message.reply_text("**↯︰لم يتم إدخال كلمة مفتاحية. تم إلغاء العملية.**")
            
            await query.message.reply_text("**↯︰أرسل الآن نص الرد العام (يمكن أن يكون نصاً، صورة، فيديو، إلخ).**")
            reply_content_msg = await client.ask(query.message.chat.id, "", timeout=300)
            if not reply_content_msg.text and not reply_content_msg.photo and not reply_content_msg.video and not reply_content_msg.document:
                return await query.message.reply_text("**↯︰لم يتم إرسال محتوى للرد. تم إلغاء العملية.**")
            
            bot_db = get_bot_data_db(bot_username)
            await bot_db.general_replies.update_one(
                {"keyword": keyword},
                {"$set": {
                    "keyword": keyword,
                    "content": reply_content_msg.to_json()
                }},
                upsert=True
            )
            await query.message.reply_text(f"**↯︰تم إضافة الرد العام بنجاح للكلمة المفتاحية: `{keyword}`**")
        except asyncio.TimeoutError:
            await query.message.reply_text("**↯︰انتهى الوقت. تم إلغاء عملية إضافة الرد العام.**")
        except Exception as e:
            await query.message.reply_text(f"**↯︰حدث خطأ أثناء إضافة الرد العام:**\n`{e}`")
    elif action == "view_general_replies":
        bot_db = get_bot_data_db(bot_username)
        replies_cursor = bot_db.general_replies.find({})
        replies_list = []
        async for reply in replies_cursor:
            replies_list.append(f"- `{reply['keyword']}`")
        
        if not replies_list:
            await query.message.reply_text("**↯︰لا توجد ردود عامة حالياً.**")
        else:
            await query.message.reply_text("**↯︰قائمة الردود العامة:**\n" + "\n".join(replies_list))
    elif action == "delete_general_reply_start":
        await query.message.edit_text("**↯︰أرسل الآن الكلمة المفتاحية للرد العام الذي تريد حذفه.**")
        try:
            keyword_msg = await client.ask(query.message.chat.id, "", timeout=60)
            keyword = keyword_msg.text.strip()
            if not keyword:
                return await query.message.reply_text("**↯︰لم يتم إدخال كلمة مفتاحية. تم إلغاء العملية.**")
            
            bot_db = get_bot_data_db(bot_username)
            result = await bot_db.general_replies.delete_one({"keyword": keyword})
            if result.deleted_count > 0:
                await query.message.reply_text(f"**↯︰تم حذف الرد العام للكلمة المفتاحية: `{keyword}` بنجاح.**")
            else:
                await query.message.reply_text(f"**↯︰لم يتم العثور على رد عام للكلمة المفتاحية: `{keyword}`.**")
        except asyncio.TimeoutError:
            await query.message.reply_text("**↯︰انتهى الوقت. تم إلغاء عملية حذف الرد العام.**")
        except Exception as e:
            await query.message.reply_text(f"**↯︰حدث خطأ أثناء حذف الرد العام:**\n`{e}`")
    elif action == "back_to_main":
        await bot_developer_panel_command(client, query.message)
    elif action == "other_commands_panel":
        await query.message.edit_text("**↯︰لوحة تحكم الأوامر الأخرى:**\n\n**↯︰اختر الإجراء:**", reply_markup=InlineKeyboardMarkup([
            [InlineKeyboardButton("⦗ الإحصائيات ⦘", callback_data="panel_stats")],
            [InlineKeyboardButton("⦗ المكالمات النشطة ⦘", callback_data="panel_active_calls")],
            [InlineKeyboardButton("⦗ قائمة البوتات ⦘", callback_data="panel_list_bots")],
            [InlineKeyboardButton("⦗ حظر/إلغاء حظر مستخدم ⦘", callback_data="panel_block_unblock_user_panel")],
            [InlineKeyboardButton("⦗ رجوع ⦘", callback_data="panel_back_to_main")]
        ]))
    elif action == "stats":
        bot_db = get_bot_data_db(bot_username)
        users_count = await get_served_users_count_db(bot_username)
        chats_count = await get_served_chats_count_db(bot_username)
        await query.message.reply_text(f"**↯︰إحصائيات البوت:**\n\n**↯︰عدد المستخدمين: {users_count}**\n**↯︰عدد المجموعات: {chats_count}**")
    elif action == "active_calls":
        from database.database import active_calls_manager
        active_calls = active_calls_manager.get_active_calls_for_bot(bot_username)
        if not active_calls:
            await query.message.reply_text("**↯︰لا توجد مكالمات صوتية نشطة حالياً.**")
        else:
            calls_list = []
            for chat_id in active_calls:
                try:
                    chat = await client.get_chat(chat_id)
                    calls_list.append(f"- {chat.title} (`{chat_id}`)")
                except Exception:
                    calls_list.append(f"- مجموعة غير معروفة (`{chat_id}`)")
            await query.message.reply_text("**↯︰المكالمات الصوتية النشطة:**\n" + "\n".join(calls_list))
    elif action == "list_bots":
        from database.database import Bots
        bots_list = []
        async for bot_data in Bots.find({"dev": dev_id}):
            bot_username_item = bot_data["bot_username"]
            status = "✅ يعمل" if bot_username_item in ACTIVE_BOTS else "❌ متوقف"
            bots_list.append(f"@{bot_username_item} - {status}")
        
        if not bots_list:
            await query.message.reply_text("**↯︰لم تقم بإنشاء أي بوتات بعد.**")
        else:
            await query.message.reply_text("**↯︰بوتاتك المصنعة:**\n" + "\n".join(bots_list))
    elif action == "block_unblock_user_panel":
        await query.message.edit_text("**↯︰لوحة تحكم حظر/إلغاء حظر المستخدمين:**\n\n**↯︰اختر الإجراء:**", reply_markup=InlineKeyboardMarkup([
            [InlineKeyboardButton("⦗ حظر مستخدم ⦘", callback_data="panel_block_user_start")],
            [InlineKeyboardButton("⦗ إلغاء حظر مستخدم ⦘", callback_data="panel_unblock_user_start")],
            [InlineKeyboardButton("⦗ عرض المحظورين ⦘", callback_data="panel_view_blocked_users")],
            [InlineKeyboardButton("⦗ رجوع ⦘", callback_data="panel_back_to_other_commands")]
        ]))
    elif action == "block_user_start":
        await query.message.edit_text("**↯︰أرسل الآن معرف المستخدم (ID) الذي تريد حظره.**")
        try:
            user_id_msg = await client.ask(query.message.chat.id, "", timeout=60)
            user_id_to_block = int(user_id_msg.text)
            from database.database import add_blocked_user_db
            await add_blocked_user_db(user_id_to_block)
            await query.message.reply_text(f"**↯︰تم حظر المستخدم `{user_id_to_block}` بنجاح.**")
        except asyncio.TimeoutError:
            await query.message.reply_text("**↯︰انتهى الوقت. تم إلغاء عملية الحظر.**")
        except ValueError:
            await query.message.reply_text("**↯︰معرف مستخدم غير صالح. يرجى إرسال رقم صحيح.**")
        except Exception as e:
            await query.message.reply_text(f"**↯︰حدث خطأ أثناء حظر المستخدم:**\n`{e}`")
    elif action == "unblock_user_start":
        await query.message.edit_text("**↯︰أرسل الآن معرف المستخدم (ID) الذي تريد إلغاء حظره.**")
        try:
            user_id_msg = await client.ask(query.message.chat.id, "", timeout=60)
            user_id_to_unblock = int(user_id_msg.text)
            from database.database import del_blocked_user_db
            await del_blocked_user_db(user_id_to_unblock)
            await query.message.reply_text(f"**↯︰تم إلغاء حظر المستخدم `{user_id_to_unblock}` بنجاح.**")
        except asyncio.TimeoutError:
            await query.message.reply_text("**↯︰انتهى الوقت. تم إلغاء عملية إلغاء الحظر.**")
        except ValueError:
            await query.message.reply_text("**↯︰معرف مستخدم غير صالح. يرجى إرسال رقم صحيح.**")
        except Exception as e:
            await query.message.reply_text(f"**↯︰حدث خطأ أثناء إلغاء حظر المستخدم:**\n`{e}`")
    elif action == "view_blocked_users":
        from database.database import block_user_col
        blocked_users_cursor = block_user_col.find({})
        blocked_users_list = []
        async for user_doc in blocked_users_cursor:
            blocked_users_list.append(f"- `{user_doc["user_id"]}`")
        
        if not blocked_users_list:
            await query.message.reply_text("**↯︰لا يوجد مستخدمون محظورون حالياً.**")
        else:
            await query.message.reply_text("**↯︰قائمة المستخدمين المحظورين:**\n" + "\n".join(blocked_users_list))
    elif action == "back_to_other_commands":
        await query.message.edit_text("**↯︰لوحة تحكم الأوامر الأخرى:**\n\n**↯︰اختر الإجراء:**", reply_markup=InlineKeyboardMarkup([
            [InlineKeyboardButton("⦗ الإحصائيات ⦘", callback_data="panel_stats")],
            [InlineKeyboardButton("⦗ المكالمات النشطة ⦘", callback_data="panel_active_calls")],
            [InlineKeyboardButton("⦗ قائمة البوتات ⦘", callback_data="panel_list_bots")],
            [InlineKeyboardButton("⦗ حظر/إلغاء حظر مستخدم ⦘", callback_data="panel_block_unblock_user_panel")],
            [InlineKeyboardButton("⦗ رجوع ⦘", callback_data="panel_back_to_main")]
        ]))
    elif action == "cancel_command":
        await query.message.edit_text("**↯︰تم إلغاء الأمر.**")
    


@Client.on_message(filters.command(["⦗ تعطيل التواصل ⦘", "⦗ تفعيل التواصل ⦘"], ""))
async def toggle_pv_command(client: Client, message: Message):
    bot_username = client.me.username
    dev_id = await get_dev_id_for_bot(bot_username)
    user_id = message.from_user.id
    
    # Only owner or bot developer can use this command
    if user_id not in OWNER_ID and user_id != dev_id:
        return await message.reply_text("**↯︰هذا الامر يخص { مطور السورس } أو مطور البوت.**")

    from config.config import OFF_PV
    text = message.text
    if text == "⦗ تفعيل التواصل ⦘":
        if bot_username not in OFF_PV:
            return await message.reply_text("**↯︰التواصل مفعل من قبل.**")
        OFF_PV.remove(bot_username)
        await message.reply_text("**↯︰تم تفعيل التواصل بنجاح.**")
        
    elif text == "⦗ تعطيل التواصل ⦘":
        if bot_username in OFF_PV:
            return await message.reply_text("**↯︰التواصل معطل من قبل.**")
        OFF_PV.append(bot_username)
        await message.reply_text("**↯︰تم تعطيل التواصل بنجاح.**")

@Client.on_message(filters.private)
async def private_message_handler(client: Client, message: Message):
    bot_username = client.me.username
    from config.config import OFF_PV
    if bot_username in OFF_PV:
        message.continue_propagation()
        return

    # Check for must join channel (if enabled)
    from plugins.start import check_must_join_channel
    if await check_must_join_channel(client, message):
        return

    user_id = message.chat.id
    dev_id = await get_dev_id_for_bot(bot_username)
    owner_ids = list(OWNER_ID)

    # If message is from owner or bot developer, handle forwarding/replying
    if message.from_user.id == dev_id or message.from_user.id in owner_ids or message.from_user.id == client.me.id:
        if message.reply_to_message:
            target_user_id = None
            f_origin = message.reply_to_message.forward_origin
            if f_origin:
                if hasattr(f_origin, "sender_user") and f_origin.sender_user:
                    target_user_id = f_origin.sender_user.id
                elif f_origin.type == "hidden_user":
                    return await message.reply_text("**↯︰عذراً، هذا المستخدم أخفى حسابه ولا يمكنني الرد عليه.**")
                elif f_origin.type == "channel":
                    target_user_id = f_origin.chat.id
            if target_user_id:
                try:
                    await message.copy(int(target_user_id))
                    await message.reply_text("**↯︰تم إرسال ردك للمستخدم بنجاح.**")
                except Exception as e:
                    await message.reply_text(f"**↯︰فشل الإرسال، السبب: {e}**")
            else:
                await message.reply_text("**↯︰لم أتمكن من العثور على أيدي المستخدم في هذه الرسالة.**")
    else:
        # Forward message to bot developer
        try:
            if dev_id:
                await message.forward(dev_id)
            else:
                await message.reply_text("**↯︰عذراً، لا يوجد مطور محدد لهذا البوت لاستقبال رسالتك.**")
        except Exception:
            pass
    message.continue_propagation()

@Client.on_message(filters.command("⦗ تعيين اسم البوت ⦘", ""))
async def set_bot_name_command(client: Client, message: Message):
    bot_username = client.me.username
    dev_id = await get_dev_id_for_bot(bot_username)
    if message.from_user.id != dev_id and message.from_user.id not in OWNER_ID:
        return await message.reply_text("**↯︰هذا الأمر يخص مطور البوت فقط.**")

    try:
        ask_res = await client.ask(
            message.chat.id, 
            "**↯︰ارسل الآن الاسم الجديد الذي تريده للبوت .**", 
            timeout=60
        )
        new_name = ask_res.text
        if new_name is None:
            return
        await set_bot_name_db(bot_username, new_name)
        await message.reply_text(f"**↯︰تم تغيير اسم البوت بنجاح إلى ↫ {new_name} ✨**")
    except asyncio.TimeoutError:
        await message.reply_text("**↯︰انتهى الوقت أو حدث خطأ.**")

@Client.on_message(filters.command("⦗ تعيين كليشة الانضمام ⦘", ""))
async def set_join_text_command(client: Client, message: Message):
    bot_username = client.me.username
    dev_id = await get_dev_id_for_bot(bot_username)
    if message.from_user.id != dev_id and message.from_user.id not in OWNER_ID:
        return await message.reply_text("**↯︰هذا الأمر يخص مطور البوت فقط.**")
    try:
        ask_res = await client.ask(
            message.chat.id, 
            "**↯︰ارسل الآن الكليشة الجديدة التي ستظهر عند طلب الانضمام.**\n\n"
            "↯︰يمكنك استخدام `{bot_name}` ليتم استبداله باسم البوت تلقائياً.", 
            timeout=120
        )
        if ask_res.text:
            new_text = ask_res.text
            await set_join_text_db(bot_username, new_text)
            await message.reply_text("**↯︰تم حفظ كليشة طلبات الانضمام بنجاح ✨**")
    except asyncio.TimeoutError:
        await message.reply_text("**↯︰حدث خطأ أو انتهى الوقت المسموح (دقيقتين).**")

@Client.on_message(filters.command("⦗ تعيين كليشة الصورة ⦘", ""))
async def set_infophoto_text_command(client: Client, message: Message):
    bot_username = client.me.username
    dev_id = await get_dev_id_for_bot(bot_username)
    if message.from_user.id != dev_id and message.from_user.id not in OWNER_ID:
        return await message.reply_text("**↯︰هذا الأمر يخص مطور البوت فقط.**")
    try:
        ask_res = await client.ask(
            message.chat.id, 
            "**↯︰ارسل الآن النص الذي تريد ظهوره أعلى الصورة التشغيل.**\n"
            "**↯︰مثال ↫ Source X playing**`", 
            timeout=60
        )
        if ask_res.text:
            new_text = ask_res.text
            await set_infophoto_text_db(bot_username, new_text)
            await message.reply_text(f"**↯︰تم تحديث نص الصورة بنجاح إلى ↫** `{new_text}`")
    except asyncio.TimeoutError:
        await message.reply_text("**↯︰انتهى الوقت أو حدث خطأ.**")

@Client.on_message(filters.command(["⦗ تعطيل الاشتراك الإجباري ⦘", "⦗ تفعيل الاشتراك الإجباري ⦘"], ""))
async def toggle_must_join_command(client: Client, message: Message):
    bot_username = client.me.username
    dev_id = await get_dev_id_for_bot(bot_username)
    user_id = message.from_user.id
    
    if user_id not in OWNER_ID and user_id != dev_id:
        return await message.reply_text("**↯︰هذا الامر يخص { مطور السورس } أو مطور البوت.**")

    command = message.command[0]
    if "تعطيل" in command:
        await set_must_join_status_db(bot_username, "معطل")
        await message.reply_text("**↯︰تم تعطيل الاشتراك الإجباري بنجاح.**")
    else:
        await set_must_join_status_db(bot_username, "مفعل")
        await message.reply_text("**↯︰تم تفعيل الاشتراك الإجباري بنجاح.**")

@Client.on_message(filters.command(["⦗ تعين مجموعة البوت ⦘"], ""))
async def set_bot_group_command(client: Client, message: Message):
    bot_username = client.me.username
    dev_id = await get_dev_id_for_bot(bot_username)
    if message.from_user.id != dev_id and message.from_user.id not in OWNER_ID:
        return await message.reply_text("**↯︰هذا الأمر يخص مطور البوت فقط.**")

    try:
        ask_res = await client.ask(
            message.chat.id, 
            "**↯︰ارسل الآن رابط المجموعة الجديدة التي تريد ربطها بالبوت.**", 
            timeout=60
        )
        new_group_link = ask_res.text
        if new_group_link is None:
            return
        # Basic validation for Telegram link
        if not new_group_link.startswith("https://t.me/") and not new_group_link.startswith("@"):
            return await message.reply_text("**↯︰الرابط غير صالح. يرجى إرسال رابط تيليجرام صحيح.**")

        await set_group_db(bot_username, new_group_link)
        await message.reply_text(f"**↯︰تم تحديث رابط المجموعة بنجاح إلى ↫ {new_group_link} ✨**")
    except asyncio.TimeoutError:
        await message.reply_text("**↯︰انتهى الوقت أو حدث خطأ.**")

@Client.on_message(filters.command(["⦗ تعين قناة البوت ⦘"], ""))
async def set_bot_channel_command(client: Client, message: Message):
    bot_username = client.me.username
    dev_id = await get_dev_id_for_bot(bot_username)
    if message.from_user.id != dev_id and message.from_user.id not in OWNER_ID:
        return await message.reply_text("**↯︰هذا الأمر يخص مطور البوت فقط.**")

    try:
        ask_res = await client.ask(
            message.chat.id, 
            "**↯︰ارسل الآن رابط القناة الجديدة التي تريد ربطها بالبوت.**", 
            timeout=60
        )
        new_channel_link = ask_res.text
        if new_channel_link is None:
            return
        # Basic validation for Telegram link
        if not new_channel_link.startswith("https://t.me/") and not new_channel_link.startswith("@"):
            return await message.reply_text("**↯︰الرابط غير صالح. يرجى إرسال رابط تيليجرام صحيح.**")

        await set_channel_db(bot_username, new_channel_link)
        await message.reply_text(f"**↯︰تم تحديث رابط القناة بنجاح إلى ↫ {new_channel_link} ✨**")
    except asyncio.TimeoutError:
        await message.reply_text("**↯︰انتهى الوقت أو حدث خطأ.**")

@Client.on_message(filters.command("⦗ الكروبات ⦘", ""))
async def list_chats_command(client: Client, message: Message):
    bot_username = client.me.username
    dev_id = await get_dev_id_for_bot(bot_username)
    if message.from_user.id not in OWNER_ID and message.from_user.id != dev_id:
        return await message.reply_text("**↯︰هذا الامر يخص { مطور السورس } أو مطور البوت.**")

    chats_count = await get_served_chats_count_db(bot_username)
    await message.reply_text(f"**↯︰عدد المجموعات المخدمة: {chats_count}**")

@Client.on_message(filters.command("⦗ المشتركين ⦘", ""))
async def list_users_command(client: Client, message: Message):
    bot_username = client.me.username
    dev_id = await get_dev_id_for_bot(bot_username)
    if message.from_user.id not in OWNER_ID and message.from_user.id != dev_id:
        return await message.reply_text("**↯︰هذا الامر يخص { مطور السورس } أو مطور البوت.**")

    users_count = await get_served_users_count_db(bot_username)
    await message.reply_text(f"**↯︰عدد المستخدمين المخدمين: {users_count}**")

@Client.on_message(filters.command("⦗ الاحصائيات ⦘", ""))
async def stats_command(client: Client, message: Message):
    bot_username = client.me.username
    dev_id = await get_dev_id_for_bot(bot_username)
    if message.from_user.id not in OWNER_ID and message.from_user.id != dev_id:
        return await message.reply_text("**↯︰هذا الامر يخص { مطور السورس } أو مطور البوت.**")

    chats_count = await get_served_chats_count_db(bot_username)
    users_count = await get_served_users_count_db(bot_username)
    
    stats_text = (
        f"**↯︰إحصائيات البوت @{bot_username} ⚡**\n"
        "**┄─━━━━━─┄**\n"
        f"**↯︰المجموعات المخدمة:** `{chats_count}` \n"
        f"**↯︰المستخدمون المخدمون:** `{users_count}` \n"
        "**┄─━━━━━─┄**"
    )
    await message.reply_text(stats_text)

@Client.on_message(filters.command("⦗ قسم المساعد ⦘", ""))
async def assistant_section_command(client: Client, message: Message):
    bot_username = client.me.username
    dev_id = await get_dev_id_for_bot(bot_username)
    if message.from_user.id not in OWNER_ID and message.from_user.id != dev_id:
        return await message.reply_text("**↯︰هذا الامر يخص { مطور السورس } أو مطور البوت.**")

    keyboard = InlineKeyboardMarkup([
        [InlineKeyboardButton("⦗ تغيير جلسة المساعد ⦘", callback_data="change_assistant_session")],
        [InlineKeyboardButton("⦗ إغلاق ⦘", callback_data="close_panel")]
    ])
    await message.reply_text("**↯︰أهلاً بك في قسم المساعد. اختر الإجراء:**", reply_markup=keyboard)

@Client.on_message(filters.command("⦗ قسم الاذاعه ⦘", ""))
async def broadcast_section_command(client: Client, message: Message):
    bot_username = client.me.username
    dev_id = await get_dev_id_for_bot(bot_username)
    if message.from_user.id not in OWNER_ID and message.from_user.id != dev_id:
        return await message.reply_text("**↯︰هذا الامر يخص { مطور السورس } أو مطور البوت.**")

    keyboard = InlineKeyboardMarkup([
        [InlineKeyboardButton("⦗ إذاعة للمجموعات ⦘", callback_data="broadcast_to_chats")],
        [InlineKeyboardButton("⦗ إذاعة للمستخدمين ⦘", callback_data="broadcast_to_users")],
        [InlineKeyboardButton("⦗ إغلاق ⦘", callback_data="close_panel")]
    ])
    await message.reply_text("**↯︰أهلاً بك في قسم الإذاعة. اختر نوع الإذاعة:**", reply_markup=keyboard)

@Client.on_message(filters.command("⦗ المكالمات النشطه ⦘", ""))
async def active_calls_command(client: Client, message: Message):
    bot_username = client.me.username
    dev_id = await get_dev_id_for_bot(bot_username)
    if message.from_user.id not in OWNER_ID and message.from_user.id != dev_id:
        return await message.reply_text("**↯︰هذا الامر يخص { مطور السورس } أو مطور البوت.**")

    from database.database import active_calls_manager
    active_chats = active_calls_manager.get_active_calls_for_bot(bot_username)
    if not active_chats:
        return await message.reply_text("**↯︰لا توجد مكالمات صوتية نشطة حالياً لهذا البوت.**")

    response_text = "**↯︰المكالمات الصوتية النشطة:**\n"
    for chat_id in active_chats:
        try:
            chat_info = await client.get_chat(chat_id)
            response_text += f"- {chat_info.title} (`{chat_id}`)\n"
        except Exception:
            response_text += f"- مجموعة غير معروفة (`{chat_id}`)\n"
    await message.reply_text(response_text)

@Client.on_message(filters.command(["/ping", "ping"], ""))
async def ping_command(client: Client, message: Message):
    start_time = asyncio.get_event_loop().time()
    reply_message = await message.reply_text("Pong!")
    end_time = asyncio.get_event_loop().time()
    ping_time = round((end_time - start_time) * 1000, 3)
    await reply_message.edit_text(f"**↯︰البوت يعمل بشكل جيد!**\n**↯︰وقت الاستجابة:** `{ping_time} ms`")
