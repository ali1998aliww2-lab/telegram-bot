import asyncio
from pyrogram import Client, filters
from pyrogram.types import Message, InlineKeyboardMarkup, InlineKeyboardButton, CallbackQuery
from config.config import OWNER_ID, ACTIVE_BOTS
from database.database import Bots
from bot_system import BotSystem

async def get_dev_id_for_bot(bot_username: str) -> int or None:
    bot_data = await Bots.find_one({"bot_username": bot_username}, {"dev": 1})
    return bot_data.get("dev") if bot_data else None

@Client.on_message(filters.command(["newbot", "صنع بوت جديد"], ""))
async def new_bot_command(client: Client, message: Message):
    user_id = message.from_user.id
    if user_id not in OWNER_ID:
        return await message.reply_text("**↯︰هذا الأمر يخص { مطور السورس } فقط.**")

    m = await message.reply_text("**↯︰أهلاً بك في صانع البوتات الجديد!**\n\n**↯︰الخطوة 1/3: يرجى إرسال API_ID الخاص بالبوت.**")
    try:
        api_id_msg = await client.ask(message.chat.id, "", timeout=120)
        api_id = int(api_id_msg.text)
    except asyncio.TimeoutError:
        return await m.edit_text("**↯︰انتهى الوقت. تم إلغاء العملية.**")
    except ValueError:
        return await m.edit_text("**↯︰API_ID غير صالح. يرجى إرسال رقم صحيح.**")

    await m.edit_text("**↯︰الخطوة 2/3: يرجى إرسال API_HASH الخاص بالبوت.**")
    try:
        api_hash_msg = await client.ask(message.chat.id, "", timeout=120)
        api_hash = api_hash_msg.text
    except asyncio.TimeoutError:
        return await m.edit_text("**↯︰انتهى الوقت. تم إلغاء العملية.**")

    await m.edit_text("**↯︰الخطوة 3/3: يرجى إرسال BOT_TOKEN الخاص بالبوت.**")
    try:
        bot_token_msg = await client.ask(message.chat.id, "", timeout=120)
        bot_token = bot_token_msg.text
    except asyncio.TimeoutError:
        return await m.edit_text("**↯︰انتهى الوقت. تم إلغاء العملية.**")

    await m.edit_text("**↯︰جاري التحقق من بيانات البوت وإنشاء الجلسة...**")
    try:
        # Test bot token and get bot info
        test_bot = Client(":memory:", api_id=api_id, api_hash=api_hash, bot_token=bot_token)
        await test_bot.start()
        bot_info = await test_bot.get_me()
        bot_username = bot_info.username
        await test_bot.stop()

        # Check if bot already exists
        if await Bots.find_one({"bot_username": bot_username}):
            return await m.edit_text(f"**↯︰البوت @{bot_username} موجود بالفعل في المصنع.**")

        # Create assistant session
        await m.edit_text("**↯︰البيانات صحيحة! الآن يرجى إرسال رقم هاتفك مع رمز الدولة لإنشاء جلسة المساعد.**\n**↯︰مثال: +9639XXXXXXXXX**")
        phone_number_msg = await client.ask(message.chat.id, "", timeout=300) # 5 minutes timeout
        phone_number = phone_number_msg.text

        temp_assistant_client = Client(
            name=f"temp_assistant_{bot_username}",
            api_id=api_id,
            api_hash=api_hash,
            in_memory=True
        )
        await temp_assistant_client.connect()
        
        sent_code = await temp_assistant_client.send_code(phone_number)
        await m.edit_text("**↯︰تم إرسال رمز التحقق إلى رقم هاتفك. يرجى إرسال الرمز الآن.**")
        code_msg = await client.ask(message.chat.id, "", timeout=120)
        code = code_msg.text

        await m.edit_text("**↯︰جاري التحقق من الرمز...**")
        try:
            await temp_assistant_client.sign_in(phone_number, sent_code.phone_code_hash, code)
        except Exception as e:
            await temp_assistant_client.disconnect()
            return await m.edit_text(f"**↯︰رمز التحقق غير صحيح أو انتهت صلاحيته. تم إلغاء العملية.**\n`{e}`")

        session_string = await temp_assistant_client.export_session_string()
        await temp_assistant_client.disconnect()

        # Save bot to database
        await Bots.insert_one({
            "api_id": api_id,
            "api_hash": api_hash,
            "token": bot_token,
            "bot_username": bot_username,
            "session": session_string,
            "dev": user_id # Assigning the creator as the developer
        })

        # Start the new bot system
        system = BotSystem(bot_username, api_id, api_hash)
        await system.start(bot_token, session_string)
        ACTIVE_BOTS[bot_username] = system

        await m.edit_text(f"**↯︰تم إنشاء البوت @{bot_username} بنجاح وتشغيله!**\n**↯︰يمكنك الآن إضافته إلى مجموعاتك.**")

    except asyncio.TimeoutError:
        await m.edit_text("**↯︰انتهى الوقت. تم إلغاء العملية.**")
    except Exception as e:
        print(f"[ERROR]: Error creating new bot: {e}")
        await m.edit_text(f"**↯︰حدث خطأ أثناء إنشاء البوت:**\n`{e}`")

@Client.on_message(filters.command(["mybots", "بوتاتي"], ""))
async def my_bots_command(client: Client, message: Message):
    user_id = message.from_user.id
    if user_id not in OWNER_ID:
        return await message.reply_text("**↯︰هذا الأمر يخص { مطور السورس } فقط.**")

    bots_list = []
    async for bot_data in Bots.find({"dev": user_id}):
        bot_username = bot_data["bot_username"]
        status = "✅ يعمل" if bot_username in ACTIVE_BOTS else "❌ متوقف"
        bots_list.append(f"@{bot_username} - {status}")
    
    if not bots_list:
        return await message.reply_text("**↯︰لم تقم بإنشاء أي بوتات بعد.**")
    
    await message.reply_text("**↯︰بوتاتك المصنعة:**\n" + "\n".join(bots_list))

@Client.on_message(filters.command(["deletebot", "حذف بوت"], ""))
async def delete_bot_command(client: Client, message: Message):
    user_id = message.from_user.id
    if user_id not in OWNER_ID:
        return await message.reply_text("**↯︰هذا الأمر يخص { مطور السورس } فقط.**")

    if len(message.command) < 2:
        return await message.reply_text("**↯︰يرجى تحديد اسم مستخدم البوت المراد حذفه.**")
    
    bot_username_to_delete = message.command[1].replace("@", "")

    bot_data = await Bots.find_one({"bot_username": bot_username_to_delete})
    if not bot_data:
        return await message.reply_text(f"**↯︰البوت @{bot_username_to_delete} غير موجود.**")

    if bot_data.get("dev") != user_id and user_id not in OWNER_ID:
        return await message.reply_text("**↯︰ليس لديك صلاحية لحذف هذا البوت.**")

    kb = InlineKeyboardMarkup([
        [InlineKeyboardButton("⦗ نعم، احذف ⦘", callback_data=f"confirm_delete_{bot_username_to_delete}"),
         InlineKeyboardButton("⦗ لا، إلغاء ⦘", callback_data="cancel_delete")]
    ])
    await message.reply_text(f"**↯︰هل أنت متأكد من حذف البوت @{bot_username_to_delete}؟**\n**↯︰سيتم حذف جميع بياناته أيضاً.**", reply_markup=kb)

@Client.on_callback_query(filters.regex(r"^confirm_delete_"))
async def confirm_delete_callback(client: Client, query: CallbackQuery):
    action, bot_username_to_delete = query.data.split("_", 1)
    user_id = query.from_user.id

    bot_data = await Bots.find_one({"bot_username": bot_username_to_delete})
    if not bot_data:
        return await query.message.edit_text(f"**↯︰البوت @{bot_username_to_delete} غير موجود.**")

    if bot_data.get("dev") != user_id and user_id not in OWNER_ID:
        return await query.answer("⚠️ ليس لديك صلاحية لحذف هذا البوت.", show_alert=True)

    if action == "confirm_delete":
        m = await query.message.edit_text(f"**↯︰جاري حذف البوت @{bot_username_to_delete} وبياناته...**")
        try:
            # Stop the bot system if active
            system = ACTIVE_BOTS.get(bot_username_to_delete)
            if system:
                await system.stop()
                ACTIVE_BOTS.pop(bot_username_to_delete, None)
            
            # Delete from database
            await Bots.delete_one({"bot_username": bot_username_to_delete})
            
            # Delete bot-specific data database
            from database.database import yo
            await yo.drop_database(f"bot_data_{bot_username_to_delete}")

            await m.edit_text(f"**↯︰تم حذف البوت @{bot_username_to_delete} وجميع بياناته بنجاح.**")
        except Exception as e:
            await m.edit_text(f"**↯︰حدث خطأ أثناء حذف البوت:**\n`{e}`")
    elif action == "cancel_delete":
        await query.message.edit_text("**↯︰تم إلغاء عملية الحذف.**")

@Client.on_message(filters.command(["session", "تحديث جلسة"], ""))
async def update_session_command(client: Client, message: Message):
    user_id = message.from_user.id
    if user_id not in OWNER_ID:
        return await message.reply_text("**↯︰هذا الأمر يخص { مطور السورس } فقط.**")

    if len(message.command) < 2:
        return await message.reply_text("**↯︰يرجى تحديد اسم مستخدم البوت لتحديث جلسته.**")
    
    bot_username_to_update = message.command[1].replace("@", "")

    bot_data = await Bots.find_one({"bot_username": bot_username_to_update})
    if not bot_data:
        return await message.reply_text(f"**↯︰البوت @{bot_username_to_update} غير موجود.**")

    if bot_data.get("dev") != user_id and user_id not in OWNER_ID:
        return await message.reply_text("**↯︰ليس لديك صلاحية لتحديث جلسة هذا البوت.**")

    m = await message.reply_text("**↯︰يرجى إرسال رقم هاتفك مع رمز الدولة لإنشاء جلسة المساعد الجديدة.**\n**↯︰مثال: +9639XXXXXXXXX**")
    try:
        phone_number_msg = await client.ask(message.chat.id, "", timeout=300)
        phone_number = phone_number_msg.text

        temp_assistant_client = Client(
            name=f"temp_assistant_{bot_username_to_update}",
            api_id=bot_data["api_id"],
            api_hash=bot_data["api_hash"],
            in_memory=True
        )
        await temp_assistant_client.connect()
        
        sent_code = await temp_assistant_client.send_code(phone_number)
        await m.edit_text("**↯︰تم إرسال رمز التحقق إلى رقم هاتفك. يرجى إرسال الرمز الآن.**")
        code_msg = await client.ask(message.chat.id, "", timeout=120)
        code = code_msg.text

        await m.edit_text("**↯︰جاري التحقق من الرمز...**")
        try:
            await temp_assistant_client.sign_in(phone_number, sent_code.phone_code_hash, code)
        except Exception as e:
            await temp_assistant_client.disconnect()
            return await m.edit_text(f"**↯︰رمز التحقق غير صحيح أو انتهت صلاحيته. تم إلغاء العملية.**\n`{e}`")

        new_session_string = await temp_assistant_client.export_session_string()
        await temp_assistant_client.disconnect()

        # Update session in database
        await Bots.update_one(
            {"bot_username": bot_username_to_update},
            {"$set": {"session": new_session_string}}
        )

        # Restart the bot system with new session
        system = ACTIVE_BOTS.get(bot_username_to_update)
        if system:
            await system.stop()
            ACTIVE_BOTS.pop(bot_username_to_update, None)
        
        new_system = BotSystem(bot_username_to_update, bot_data["api_id"], bot_data["api_hash"])
        await new_system.start(bot_data["token"], new_session_string)
        ACTIVE_BOTS[bot_username_to_update] = new_system

        await m.edit_text(f"**↯︰تم تحديث جلسة البوت @{bot_username_to_update} بنجاح وإعادة تشغيله!**")

    except asyncio.TimeoutError:
        await m.edit_text("**↯︰انتهى الوقت. تم إلغاء العملية.**")
    except Exception as e:
        print(f"[ERROR]: Error updating session: {e}")
        await m.edit_text(f"**↯︰حدث خطأ أثناء تحديث الجلسة:**\n`{e}`")
