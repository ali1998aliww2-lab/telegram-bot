import asyncio
from pyrogram import Client, filters
from pyrogram.types import InlineKeyboardMarkup, InlineKeyboardButton, Message, ChatMemberUpdated, ChatJoinRequest, LinkPreviewOptions
from pyrogram.enums import ChatMemberStatus, ChatType
from config.config import OWNER_ID, DEFAULT_PHOTO, DEV_CHANNEL_1, DEV_CHANNEL_2, DEV_BOT_TOKEN
from database.database import Bots

async def get_dev_id_for_bot(bot_username: str) -> int or None:
    bot_data = await Bots.find_one({"bot_username": bot_username}, {"dev": 1})
    return bot_data.get("dev") if bot_data else None
from database.database import (
    get_bot_name_db, get_group_db, get_channel_db, get_join_text_db,
    is_served_chat_db, add_served_chat_db, del_served_chat_db,
    is_served_user_db, add_served_user_db, get_served_users_count_db, get_served_chats_count_db,
    get_must_join_status_db
)
from utils.client_manager import ClientManager
from telebot.async_telebot import AsyncTeleBot

# Initialize the developer channel check bot (if not already initialized in main.py)
try:
    from main import bot_for_developers_channel_check
except ImportError:
    bot_for_developers_channel_check = AsyncTeleBot(DEV_BOT_TOKEN)

async def check_developer_channels(user_id: int, client: Client) -> bool:
    if not DEV_CHANNEL_1 or not DEV_CHANNEL_2:
        return False
    
    try:
        user_data_1 = await bot_for_developers_channel_check.get_chat_member(DEV_CHANNEL_1, user_id)
        user_status_1 = user_data_1.status                
        user_data_2 = await bot_for_developers_channel_check.get_chat_member(DEV_CHANNEL_2, user_id)
        user_status_2 = user_data_2.status
        
        if user_status_1 in ['restricted', 'left', 'kicked'] or user_status_2 in ['restricted', 'left', 'kicked']:
            chat_invite_link_1 = f"https://t.me/{DEV_CHANNEL_1.replace('@','')}"
            chat_invite_link_2 = f"https://t.me/{DEV_CHANNEL_2.replace('@','')}"
            await client.send_message(
                user_id,
                "**يجب أن تشترك في القنوات التالية**\n\n"
                "**قنوات التحديثات لسورس، وهذا الاشتراك مخصص لك فقط عزيزي المطور**",
                reply_markup=InlineKeyboardMarkup(
                    [
                        [InlineKeyboardButton("سورس اكس : Source X", url=chat_invite_link_1)],
                        [InlineKeyboardButton("Exp Source : تحديثات السورس", url=chat_invite_link_2)]
                    ]
                )
            )
            return True
    except Exception as e:
        print(f"[ERROR]: Error in developer channel check for user {user_id}: {e}")
        # If check fails, allow developers to continue instead of blocking them
        pass
    return False

async def check_must_join_channel(client: Client, message: Message) -> bool:
    bot_username = client.me.username
    must_join_status = await get_must_join_status_db(bot_username)
    if must_join_status == "معطل":
        return False
        
    channel_url = await get_channel_db(bot_username, "")
    if not channel_url or channel_url == "معطل":
        return False
        
    channel_username = channel_url.replace("https://t.me/", "").replace("http://t.me/", "").replace("@", "").strip("/")
    if not channel_username:
        return False

    try:
        await client.get_chat_member(channel_username, message.from_user.id)
    except UserNotParticipant:
        try:
            await message.reply(
                f"**↯︰عذࢪاً عمࢪي انت غير مشترك بقناة البوت**",
                link_preview_options=LinkPreviewOptions(is_disabled=True),
                reply_markup=InlineKeyboardMarkup(
                    [
                        [
                            InlineKeyboardButton("اضـغط هنا للأشتـراك القنـاة", url=f"{channel_url}"),
                        ],
                    ]
                )
            )
            return True
        except Exception as e:
            print(f"[ERROR]: Error sending must join message: {e}")
    except Exception as e:
        print(f"[ERROR]: Error checking must join channel: {e}")
    return False

@Client.on_message(filters.command("start") & filters.private)
async def start_private_handler(client: ClientManager, message: Message):
    bot_username = client.me.username
    user_id = message.from_user.id

    if user_id in OWNER_ID:
        if await check_developer_channels(user_id, client):
            return

    if await check_must_join_channel(client, message):
        return

    if not await is_served_user_db(bot_username, user_id):
        await add_served_user_db(bot_username, user_id)

    bot_name = await get_bot_name_db(bot_username)
    welcome_text = await get_join_text_db(bot_username)
    welcome_text = welcome_text.replace("{bot_name}", bot_name)

    if user_id in OWNER_ID or user_id == (await get_dev_id_for_bot(bot_username)):
        from plugins.commands import bot_developer_panel_command
        await bot_developer_panel_command(client, message)
    else:
        buttons = [
            [InlineKeyboardButton("➕ أضف البوت لمجموعتك ➕", url=f"https://t.me/{bot_username}?startgroup=True")]
        ]
        await message.reply_text(welcome_text, reply_markup=InlineKeyboardMarkup(buttons))

@Client.on_message(filters.command("start") & filters.group)
async def start_group_handler(client: ClientManager, message: Message):
    bot_username = client.me.username
    chat_id = message.chat.id
    user_id = message.from_user.id

    if not await is_served_chat_db(bot_username, chat_id):
        await add_served_chat_db(bot_username, chat_id)
        
    bot_name = await get_bot_name_db(bot_username)
    welcome_text = (
        f"**👋 مرحباً بكم في {bot_name}!**\n"
        f"**⚡️ أنا بوت موسيقى متقدم، يمكنني تشغيل الموسيقى في المكالمات الصوتية للمجموعات والقنوات.**\n"
        f"**💡 لكي أعمل بشكل صحيح، يرجى ترقيتي إلى مشرف في المجموعة مع صلاحيات إدارة المكالمات الصوتية.**\n"
        f"**🎶 بعد الترقية، يمكنك استخدام أمر `/play` متبوعاً باسم الأغنية أو رابط اليوتيوب لبدء التشغيل.**"
    )
    await message.reply_text(welcome_text)

@Client.on_chat_join_request()
async def chat_join_request_handler(client: ClientManager, chat_join_request: ChatJoinRequest):
    bot_username = client.me.username
    user_id = chat_join_request.from_user.id
    bot_name = await get_bot_name_db(bot_username)
    raw_text = await get_join_text_db(bot_username)
    final_text = raw_text.replace("{bot_name}", bot_name)
    try:
        await client.send_message(
            chat_id=user_id,
            text=final_text
        )
    except Exception as e:
        print(f"[ERROR]: Join Request Error for user {user_id}: {e}")

@Client.on_chat_member_updated()
async def welcome_new_members(client: ClientManager, member_update: ChatMemberUpdated):
    if not member_update.new_chat_member:
        return

    user = member_update.new_chat_member.user
    chat_id = member_update.chat.id
    bot_username = client.me.username

    # Handle bot being added to a group
    if user.id == client.me.id and member_update.new_chat_member.status in [ChatMemberStatus.MEMBER, ChatMemberStatus.ADMINISTRATOR]:
        if not await is_served_chat_db(bot_username, chat_id):
            await add_served_chat_db(bot_username, chat_id)
        
        chats_count = await get_served_chats_count_db(bot_username)
        bot_name = await get_bot_name_db(bot_username)
        channel_url = await get_channel_db(bot_username, "")
        group_url = await get_group_db(bot_username, "")

        buttons = []
        if channel_url:
            buttons.append(InlineKeyboardButton("⦗ القناة الرسمية ⦘", url=channel_url))
        if group_url:
            buttons.append(InlineKeyboardButton("⦗ مجموعة الدعم ⦘", url=group_url))
        buttons_markup = InlineKeyboardMarkup([buttons]) if buttons else None

        welcome_text = (
            f"**↯︰شكراً لإضافة {bot_name} لمجموعتكم!**\n"
            f"**↯︰لضمان عملي بشكل صحيح، يرجى ترقيتي إلى مشرف مع صلاحيات إدارة المكالمات الصوتية.**\n"
            f"**↯︰بعد الترقية، سأكون جاهزاً لتشغيل الموسيقى لكم.**"
        )
        await client.send_photo(chat_id, photo=DEFAULT_PHOTO, caption=welcome_text, reply_markup=buttons_markup)

        # Notify owner about new group
        owner_id = OWNER_ID[0] if OWNER_ID else None
        if owner_id:
            report = (
                f"**↯︰تم تفعيل مجموعة جديدة تلقائياً**\n\n"
                f"**↯︰الاسم: {member_update.chat.title}**\n"
                f"**↯︰المعرف: @{member_update.chat.username or 'خاصة'}**\n"
                f"**↯︰بواسطة: {member_update.from_user.mention if member_update.from_user else 'غير معروف'}**\n"
                f"**↯︰إجمالي المجموعات الآن: {chats_count}**"
            )
            try:
                await client.send_message(owner_id, report, link_preview_options=LinkPreviewOptions(is_disabled=True))
            except Exception as e:
                print(f"[ERROR]: Failed to send new group report to owner: {e}")

    # Handle bot being kicked from a group
    elif member_update.old_chat_member and member_update.old_chat_member.user.id == client.me.id and member_update.new_chat_member.status == ChatMemberStatus.BANNED:
        await del_served_chat_db(bot_username, chat_id)
        owner_id = OWNER_ID[0] if OWNER_ID else None
        if owner_id:
            report = (
                f"**↯︰تم طرد البوت من مجموعة **\n"
                f"**↯︰الاسم : {member_update.chat.title}**\n"
                f"**↯︰الأيدي : `{chat_id}`**\n"
                f"**↯︰بواسطة : {member_update.from_user.mention if member_update.from_user else 'غير معروف'}**"
            )
            try:
                await client.send_message(owner_id, report)
            except Exception as e:
                print(f"[ERROR]: Failed to send bot kicked report to owner: {e}")
