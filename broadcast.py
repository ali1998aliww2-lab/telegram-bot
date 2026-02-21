import asyncio
from pyrogram import Client, filters
from pyrogram.types import Message, InlineKeyboardMarkup, InlineKeyboardButton, CallbackQuery
from config.config import OWNER_ID
from database.database import Bots, get_bot_data_db, get_served_chats_count_db, get_served_users_count_db

async def get_dev_id_for_bot(bot_username: str) -> int or None:
    bot_data = await Bots.find_one({"bot_username": bot_username}, {"dev": 1})
    return bot_data.get("dev") if bot_data else None

async def broadcast_section_command(client: Client, message: Message):
    bot_username = client.me.username
    dev_id = await get_dev_id_for_bot(bot_username)
    user_id = message.from_user.id

    if user_id not in OWNER_ID and user_id != dev_id:
        return await message.reply_text("**↯︰ليس لديك صلاحية تنفيذ هذا الأمر.**")

    chats_count = await get_served_chats_count_db(bot_username)
    users_count = await get_served_users_count_db(bot_username)

    keyboard = InlineKeyboardMarkup(
        [
            [InlineKeyboardButton(f"⦗ إذاعة للمجموعات ({chats_count}) ⦘", callback_data="broadcast_to_chats")],
            [InlineKeyboardButton(f"⦗ إذاعة للمستخدمين ({users_count}) ⦘", callback_data="broadcast_to_users")],
            [InlineKeyboardButton("⦗ إلغاء ⦘", callback_data="cancel_broadcast")]
        ]
    )
    await message.reply_text("**↯︰اختر نوع الإذاعة التي تريد إرسالها:**", reply_markup=keyboard)


@Client.on_callback_query(filters.regex(r"^broadcast_to_"))
async def handle_broadcast_callbacks(client: Client, query: CallbackQuery):
    bot_username = client.me.username
    dev_id = await get_dev_id_for_bot(bot_username)
    user_id = query.from_user.id

    if user_id not in OWNER_ID and user_id != dev_id:
        return await query.answer("⚠️ ليس لديك صلاحية تنفيذ هذا الأمر.", show_alert=True)

    broadcast_type = query.data.split("_")[2] # \'chats\' or \'users\'

    await query.message.edit_text(
        f"**↯︰أرسل الآن الرسالة التي تريد إذاعتها إلى { \'المجموعات\' if broadcast_type == \'chats\' else \'المستخدمين\' }.**\n\n"
        "**↯︰يمكنك إرسال نص، صورة، فيديو، أو أي نوع من الرسائل.**"
    )

    try:
        broadcast_message = await client.ask(query.message.chat.id, "", timeout=300)
        if not broadcast_message.text and not broadcast_message.photo and not broadcast_message.video and not broadcast_message.document:
            return await query.message.reply_text("**↯︰لم يتم إرسال أي محتوى للإذاعة. تم إلغاء العملية.**")

        confirm_kb = InlineKeyboardMarkup([
            [InlineKeyboardButton("⦗ تأكيد الإذاعة ⦘", callback_data=f"confirm_broadcast_{broadcast_type}"),
             InlineKeyboardButton("⦗ إلغاء ⦘", callback_data="cancel_broadcast")]
        ])
        await broadcast_message.copy(query.message.chat.id, caption="**↯︰هل أنت متأكد من إرسال هذه الرسالة كإذاعة؟**", reply_markup=confirm_kb)
        
        # Store the message for later use
        client.broadcast_temp_message = broadcast_message

    except asyncio.TimeoutError:
        await query.message.reply_text("**↯︰انتهى الوقت. تم إلغاء عملية الإذاعة.**")
    except Exception as e:
        await query.message.reply_text(f"**↯︰حدث خطأ أثناء إعداد الإذاعة:**\n`{e}`")

@Client.on_callback_query(filters.regex(r"^(confirm_broadcast|cancel_broadcast)"))
async def handle_broadcast_confirmation(client: Client, query: CallbackQuery):
    bot_username = client.me.username
    dev_id = await get_dev_id_for_bot(bot_username)
    user_id = query.from_user.id

    if user_id not in OWNER_ID and user_id != dev_id:
        return await query.answer("⚠️ ليس لديك صلاحية تنفيذ هذا الأمر.", show_alert=True)

    if query.data == "cancel_broadcast":
        client.broadcast_temp_message = None
        return await query.message.edit_text("**↯︰تم إلغاء عملية الإذاعة.**")

    broadcast_type = query.data.split("_")[2]
    broadcast_message = getattr(client, "broadcast_temp_message", None)

    if not broadcast_message:
        return await query.message.edit_text("**↯︰لم يتم العثور على رسالة الإذاعة. يرجى البدء من جديد.**")

    await query.message.edit_text(f"**↯︰جاري بدء الإذاعة إلى { \'المجموعات\' if broadcast_type == \'chats\' else \'المستخدمين\' }...**")

    success_count = 0
    failed_count = 0
    
    bot_db = get_bot_data_db(bot_username)

    if broadcast_type == "chats":
        target_cursor = bot_db.chats.find({})
    else: # broadcast_type == "users"
        target_cursor = bot_db.users.find({})

    async for target in target_cursor:
        target_id = target.get("chat_id") or target.get("user_id")
        if not target_id: continue
        try:
            await broadcast_message.copy(int(target_id))
            success_count += 1
            await asyncio.sleep(0.1) # Small delay to avoid flood waits
        except Exception:
            failed_count += 1
            continue
    
    await query.message.reply_text(
        f"**↯︰اكتملت عملية الإذاعة!**\n\n"
        f"**↯︰الناجحة ↫ ⦗ {success_count} ⦘**\n"
        f"**↯︰الفاشلة ↫ ⦗ {failed_count} ⦘**"
    )
    client.broadcast_temp_message = None # Clear stored message

@Client.on_callback_query(filters.regex("close_panel"))
async def close_panel_callback(client: Client, query: CallbackQuery):
    await query.message.delete()
