import asyncio
from pyrogram import Client, filters
from pyrogram.types import Message, InlineKeyboardMarkup, InlineKeyboardButton
from config.config import OWNER_ID, ACTIVE_BOTS, DEVELOPERS
from database.database import Bots, get_bot_name_db, get_served_chats_count_db, get_served_users_count_db, block_user_col, get_blocked_users_count_db
from bot_system import BotSystem
import psutil
import shutil
import os

@Client.on_message(filters.command("⦗ تحديث المصنع ⦘", ""))
async def update_factory_command(client: Client, message: Message):
    user_id = message.from_user.id
    if user_id not in OWNER_ID:
        return await message.reply_text("**↯︰هذا الامر يخص { مطور السورس }**")

    m = await message.reply_text("**↯︰جاري إيقاف كافة البوتات والمساعدين وتنظيف الموارد...**")
    
    # Stop all active bots
    for bot_username in list(ACTIVE_BOTS.keys()):
        try:
            system = ACTIVE_BOTS.get(bot_username)
            if system:
                await system.stop() 
                ACTIVE_BOTS.pop(bot_username, None)
                print(f"[INFO]: System @{bot_username} stopped.")
        except Exception as e:
            print(f"[ERROR]: Error stopping @{bot_username}: {e}")

    await m.edit_text("**↯︰تم إغلاق كافة الأنظمة بنجاح. جاري إعادة تشغيل السورس الآن...**")
    # Restart the main process (this will re-run main.py and auto_start_bots)
    os.execv(os.sys.executable, [os.sys.executable, "main.py"])

@Client.on_message(filters.command("⦗ ترسيت البوتات ⦘", ""))
async def restart_bots_command(client: Client, message: Message):
    user_id = message.from_user.id
    if user_id not in OWNER_ID:
        return await message.reply_text("**↯︰هذا الامر يخص { مطور السورس }**")
    
    m = await message.reply_text("**↯︰جاري إيقاف البوتات النشطة وتنظيف الموارد...**")
    for bot_username in list(ACTIVE_BOTS.keys()):
        try:
            system = ACTIVE_BOTS.get(bot_username)
            if system:
                await system.stop() 
                ACTIVE_BOTS.pop(bot_username, None)
        except Exception as e:
            print(f"[ERROR]: Error during restart stop for {bot_username}: {e}")
    
    ACTIVE_BOTS.clear()
    DEVELOPERS.clear()

    await m.edit_text("**↯︰تم التنظيف بنجاح. جاري إعادة تشغيل المصنع الآن...**")
    try:        
        from main import auto_start_bots
        started_count, error_list = await auto_start_bots()
        if started_count == 0 and not error_list:
            await m.edit_text("**↯︰جميع البوتات تعمل بالفعل ولا يوجد جديد لتشغيله.**")
        else:
            final_msg = f"**↯︰تم الانتهاء من فحص التشغيل.**\n"
            final_msg += f"** تم تشغيل: {started_count} بوت جديد.**\n"
            if error_list:
                final_msg += "\n**قائمة الأخطاء:**\n"
                final_msg += "\n".join(error_list)
            await m.edit_text(final_msg)
    except Exception as e:
        await m.edit_text(f"**↯︰حدث خطأ أثناء إعادة التشغيل:**\n`{e}`")

@Client.on_message(filters.command("⦗ معلومات المصنع ⦘", ""))
async def factory_stats_command(client: Client, message: Message):
    user_id = message.from_user.id
    if user_id not in OWNER_ID:
        return await message.reply_text("**↯︰هذا الامر يخص { مطور السورس }**")

    m = await message.reply_text("**↯︰جاري جمع البيانات الشاملة فوراً...**")
    try:
        ram = psutil.virtual_memory()
        total_disk, used_disk, _ = shutil.disk_usage("/")
        cpu = psutil.cpu_percent()

        total_bots = await Bots.estimated_document_count()
        total_chats = 0
        total_users = 0
        
        # Aggregate counts from all sub-bot databases
        tasks = []
        async for bot_data in Bots.find({}, {"bot_username": 1}):
            bot_username = bot_data["bot_username"]
            from database.database import get_bot_data_db
            bot_db = get_bot_data_db(bot_username)
            tasks.append(bot_db.chats.estimated_document_count())
            tasks.append(bot_db.users.estimated_document_count())
        
        if tasks:
            results = await asyncio.gather(*tasks, return_exceptions=True)
            for idx in range(0, len(results), 2):
                res_chats = results[idx] if isinstance(results[idx], int) else 0
                res_users = results[idx+1] if isinstance(results[idx+1], int) else 0
                total_chats += res_chats
                total_users += res_users

        total_active_calls = active_calls_manager.get_total_active_calls()
        blocked_users_count = await get_blocked_users_count_db()

        stats_text = (
            "**↯︰إحصائيات سيرفر المصنع ⚡**\n"
            "**┄─━━━━━─┄**\n"
            f"**↯︰المعالج (CPU):** `{cpu}%` \n"
            f"**↯︰الرام:** `{ram.used / (1024**3):.2f} / {ram.total / (1024**3):.2f} GB` \n"
            f"**↯︰التخزين:** `{used_disk / (1024**3):.2f} / {total_disk / (1024**3):.2f} GB` \n"
            "**┄─━━━━━─┄**\n"
            "**↯︰حالة التشغيل الحالية:**\n"
            f"**↯︰البوتات الشغالة:** `{len(ACTIVE_BOTS)}` \n"
            f"**↯︰مكالمات صوتية نشطة:** `{total_active_calls}` \n"
            "**┄─━━━━━─┄**\n"
            "**↯︰الإحصائيات الشاملة:**\n"
            f"**↯︰إجمالي البوتات المصنعة:** `{total_bots}`\n"
            f"**↯︰إجمالي المجموعات المخدمة:** `{total_chats:,}`\n"
            f"**↯︰إجمالي المستخدمين المخدمين:** `{total_users:,}`\n"
            f"**↯︰المستخدمون المحظورون:** `{blocked_users_count}`\n"
            "**┄─━━━━━─┄**"
        )
        await m.edit_text(stats_text)
    except Exception as e:
        await m.edit_text(f"**⚠️ حدث خطأ أثناء جمع البيانات:**\n`{str(e)}`")

@Client.on_message(filters.command("⦗ تشغيل البوتات ⦘", ""))
async def turn_on_bots_command(client: Client, message: Message):
    user_id = message.from_user.id
    if user_id not in OWNER_ID:
        return await message.reply_text("**↯︰هذا الامر يخص { مطور السورس }**")

    m = await message.reply_text("**↯︰جاري فحص قاعدة البيانات وتشغيل البوتات...**")
    try:
        from main import auto_start_bots
        started_count, error_list = await auto_start_bots()
        if started_count == 0 and not error_list:
            return await m.edit_text("**↯︰جميع البوتات تعمل بالفعل ولا يوجد جديد لتشغيله.**")
        final_msg = f"**↯︰تم الانتهاء من فحص التشغيل.**\n"
        final_msg += f"** تم تشغيل: {started_count} بوت جديد.**\n"
        if error_list:
            final_msg += "\n**قائمة الأخطاء:**\n"
            final_msg += "\n".join(error_list)
        await m.edit_text(final_msg)
    except Exception as e:
        await m.edit_text(f"**حدث خطأ تقني أثناء محاولة التشغيل:**\n`{str(e)}` ")

@Client.on_message(filters.command("⦗ قائمة البوتات ⦘", ""))
async def list_bots_command(client: Client, message: Message):
    user_id = message.from_user.id
    if user_id not in OWNER_ID:
        return await message.reply_text("**↯︰هذا الامر يخص { مطور السورس }**")

    bots_list = []
    async for bot_data in Bots.find({}):
        bot_username = bot_data["bot_username"]
        dev_id = bot_data.get("dev")
        status = "✅ يعمل" if bot_username in ACTIVE_BOTS else "❌ متوقف"
        
        dev_info = ""
        if dev_id:
            try:
                dev_user = await client.get_users(dev_id)
                dev_info = f" (المطور: {dev_user.mention})"
            except Exception:
                dev_info = f" (المطور ID: `{dev_id}`)"
        bots_list.append(f"@{bot_username} - {status}{dev_info}")
    
    if not bots_list:
        return await message.reply_text("**↯︰لا توجد بوتات مصنعة حالياً.**")
    
    await message.reply_text("**↯︰قائمة البوتات المصنعة:**\n" + "\n".join(bots_list))

@Client.on_message(filters.command("⦗ حظر مستخدم ⦘", ""))
async def block_user_command(client: Client, message: Message):
    user_id = message.from_user.id
    if user_id not in OWNER_ID:
        return await message.reply_text("**↯︰هذا الامر يخص { مطور السورس }**")
    
    if len(message.command) < 2:
        return await message.reply_text("**↯︰يرجى تحديد معرف المستخدم لحظره.**")
    
    try:
        target_user_id = int(message.command[1])
        from database.database import add_blocked_user_db
        await add_blocked_user_db(target_user_id)
        await message.reply_text(f"**↯︰تم حظر المستخدم `{target_user_id}` بنجاح.**")
    except ValueError:
        await message.reply_text("**↯︰معرف المستخدم غير صالح.**")
    except Exception as e:
        await message.reply_text(f"**↯︰حدث خطأ أثناء حظر المستخدم:**\n`{e}`")

@Client.on_message(filters.command("⦗ إلغاء حظر مستخدم ⦘", ""))
async def unblock_user_command(client: Client, message: Message):
    user_id = message.from_user.id
    if user_id not in OWNER_ID:
        return await message.reply_text("**↯︰هذا الامر يخص { مطور السورس }**")
    
    if len(message.command) < 2:
        return await message.reply_text("**↯︰يرجى تحديد معرف المستخدم لإلغاء حظره.**")
    
    try:
        target_user_id = int(message.command[1])
        from database.database import del_blocked_user_db
        await del_blocked_user_db(target_user_id)
        await message.reply_text(f"**↯︰تم إلغاء حظر المستخدم `{target_user_id}` بنجاح.**")
    except ValueError:
        await message.reply_text("**↯︰معرف المستخدم غير صالح.**")
    except Exception as e:
        await message.reply_text(f"**↯︰حدث خطأ أثناء إلغاء حظر المستخدم:**\n`{e}`")

@Client.on_message(filters.command("⦗ المطورين ⦘", ""))
async def list_developers_command(client: Client, message: Message):
    user_id = message.from_user.id
    if user_id not in OWNER_ID:
        return await message.reply_text("**↯︰هذا الامر يخص { مطور السورس }**")
    
    dev_list = []
    async for bot_data in Bots.find({}, {"dev": 1, "bot_username": 1}):
        dev_id = bot_data.get("dev")
        bot_username = bot_data.get("bot_username")
        if dev_id:
            try:
                dev_user = await client.get_users(dev_id)
                dev_list.append(f"- {dev_user.mention} (بوت: @{bot_username})")
            except Exception:
                dev_list.append(f"- المطور ID: `{dev_id}` (بوت: @{bot_username})")
    
    if not dev_list:
        return await message.reply_text("**↯︰لا يوجد مطورون مسجلون حالياً.**")
    
    await message.reply_text("**↯︰قائمة المطورين:**\n" + "\n".join(dev_list))

@Client.on_message(filters.command("⦗ تنظيف الملفات ⦘", ""))
async def cleanup_files_command(client: Client, message: Message):
    user_id = message.from_user.id
    if user_id not in OWNER_ID:
        return await message.reply_text("**↯︰هذا الامر يخص { مطور السورس }**")
    
    m = await message.reply_text("**↯︰جاري تنظيف الملفات المؤقتة ومجلدات التحميل...**")
    try:
        # Clean up downloads directory
        downloads_path = "./downloads"
        if os.path.exists(downloads_path):
            shutil.rmtree(downloads_path)
            os.makedirs(downloads_path)
        
        # Clean up generated thumbnails
        for file in os.listdir("."):
            if file.startswith("temp_thumb_") or file.startswith("final_thumb_"):
                os.remove(file)

        await m.edit_text("**↯︰تم تنظيف الملفات بنجاح.**")
    except Exception as e:
        await m.edit_text(f"**↯︰حدث خطأ أثناء التنظيف:**\n`{e}`")
