from pyrogram import Client, filters
from pyrogram.types import Message, InlineKeyboardMarkup, InlineKeyboardButton
from database.database import music_queue

@Client.on_message(filters.command(["queue", "قائمة", "الانتظار"], ""))
async def queue_command(client: Client, message: Message):
    chat_id = message.chat.id
    current_queue = music_queue.get_queue(chat_id)

    if not current_queue:
        return await message.reply_text("**↯︰قائمة التشغيل فارغة حالياً.**")

    queue_text = "**↯︰قائمة التشغيل الحالية:**\n\n"
    for i, song in enumerate(current_queue):
        queue_text += f"**{i+1}.** {song["title"]} **(بواسطة: {song["requester"]})**\n"
    
    await message.reply_text(queue_text)
