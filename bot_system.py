from pyrogram import Client, filters
from pyrogram.handlers import MessageHandler
from pyrogram.types import BotCommand, InlineKeyboardMarkup, InlineKeyboardButton
from pytgcalls import PyTgCalls, filters as pytgfl
from pytgcalls.types import ChatUpdate, StreamEnded, Update
from utils.client_manager import ClientManager, handle_responses
from database.database import active_calls_manager, music_queue
from config.config import API_ID, API_HASH, DEFAULT_PHOTO
import asyncio
import os

# Import play stream function and thumbnail generator from plugins
from plugins.play import perform_play_stream, generate_thumbnail # Import directly

async def set_bot_menu(bot_client: Client):
    try:
        await bot_client.set_bot_commands([
            BotCommand("start", "بدء تشغيل البوت ⚡"),
            BotCommand("help", "قائمة المساعدة"),
            BotCommand("ping", "فحص السرعة "),
            BotCommand("play", "تشغيل صوتي"),
            BotCommand("vplay", "تشغيل فيديو "),
        ])
    except Exception as e:
        print(f"[ERROR]: Error setting menu for {bot_client.me.username}: {e}")

class BotSystem:
    def __init__(self, bot_username: str, api_id: int, api_hash: str):
        self.username = bot_username
        self.api_id = api_id
        self.api_hash = api_hash
        self.bot: ClientManager = None
        self.assistant: Client = None
        self.call: PyTgCalls = None

    async def start(self, bot_token: str, session_string: str):
        # Initialize bot client
        self.bot = ClientManager(
            name=f"Bot_{self.username}",
            api_id=self.api_id,
            api_hash=self.api_hash,
            bot_token=bot_token,
            plugins=dict(root="plugins"),
            in_memory=True
        )
        self.bot.add_handler(MessageHandler(handle_responses, filters.all), group=-100)
        await self.bot.start()
        self.bot.me = await self.bot.get_me()
        await set_bot_menu(self.bot)

        # Initialize assistant client
        self.assistant = Client(
            name=f"User_{self.username}",
            api_id=self.api_id,
            api_hash=self.api_hash,
            session_string=session_string,
            in_memory=True
        )
        await self.assistant.start()
        self.assistant.me = await self.assistant.get_me()

        # Initialize PyTgCalls
        self.call = PyTgCalls(self.assistant, cache_duration=100)
        self._setup_call_handlers()
        await self.call.start()

        print(f"[INFO]: System Started for: @{self.username}")

    def _setup_call_handlers(self):
        @self.call.on_update(
            pytgfl.stream_end() |
            pytgfl.chat_update(ChatUpdate.Status.CLOSED_VOICE_CHAT) |
            pytgfl.chat_update(ChatUpdate.Status.KICKED) |
            pytgfl.chat_update(ChatUpdate.Status.LEFT_GROUP) |
            pytgfl.chat_update(ChatUpdate.Status.DISCARDED_CALL)
        )
        async def main_call_handler(client: PyTgCalls, update: Update):
            if not hasattr(update, "chat_id") or update.chat_id is None:
                return
            chat_id = int(update.chat_id)
            
            if isinstance(update, StreamEnded):
                print(f"[INFO]: Stream ended in chat {chat_id} for bot {self.username}")
                await self.change_stream(chat_id)
            elif isinstance(update, ChatUpdate):
                print(f"[INFO]: Chat update {update.chat_id} - {update.status} for bot {self.username}")
                await self.perform_leave_call(chat_id)

    async def change_stream(self, chat_id: int):
        print(f"[INFO]: Attempting to change stream in chat {chat_id} for bot {self.username}")
        next_song = music_queue.next_song(chat_id)
        if next_song:
            print(f"[INFO]: Playing next song: {next_song['title']} in chat {chat_id}")
            played = await perform_play_stream(self.username, chat_id, next_song["file_path"], next_song["query_type"])
            if played is True:
                img = await generate_thumbnail(
                    next_song["videoid"], next_song["title"], next_song["duration"], 
                    next_song["views"], next_song["channel"], next_song["thumb_url"], 
                    self.username, self.bot
                )
                buttons = InlineKeyboardMarkup([[
                    InlineKeyboardButton("⦗ إيقاف مؤقت ⦘", callback_data=f"pause_{chat_id}"),
                    InlineKeyboardButton("⦗ تخطي ⦘", callback_data=f"skip_{chat_id}"),
                    InlineKeyboardButton("⦗ إيقاف ⦘", callback_data=f"stop_{chat_id}")
                ]])
                await self.bot.send_photo(
                    chat_id, photo=img or DEFAULT_PHOTO,
                    caption=f"**⦿ جاري التشغيل الآن \n\n◕ اسم الأغنية : {next_song['title'][:20]}..\n◕ المدة : {next_song['duration']}\n◕ بواسطة : {next_song['requester']}**", 
                    reply_markup=buttons
                )
                if img and img != DEFAULT_PHOTO:
                    os.remove(img) # Clean up generated thumbnail
            else:
                print(f"[ERROR]: Failed to play next song {next_song['title']} in chat {chat_id}. Error: {played}")
                await self.bot.send_message(chat_id, f"**↯︰فشل تشغيل الأغنية التالية: {next_song['title']}**")
                await self.change_stream(chat_id) # Try next song in queue
        else:
            print(f"[INFO]: No more songs in queue for chat {chat_id}. Leaving call.")
            await self.perform_leave_call(chat_id)

    async def perform_leave_call(self, chat_id: int):
        if active_calls_manager.is_chat_active(self.username, chat_id):
            try:
                await self.call.leave_call(chat_id)
                active_calls_manager.remove_call(self.username, chat_id)
                music_queue.clear_queue(chat_id)
                print(f"[INFO]: Left call in chat {chat_id} for bot {self.username}")
            except Exception as e:
                print(f"[ERROR]: Error leaving call in chat {chat_id} for bot {self.username}: {e}")

    async def stop(self):
        print(f"[INFO]: Stopping system for: @{self.username}")
        # Leave all active calls for this bot
        for chat_id in list(active_calls_manager.get_active_calls_for_bot(self.username)):
            await self.perform_leave_call(chat_id)

        # Stop PyTgCalls
        if self.call:
            try:
                await self.call.stop()
            except Exception as e:
                print(f"[ERROR]: Error stopping PyTgCalls for {self.username}: {e}")

        # Stop assistant client
        if self.assistant:
            try:
                await self.assistant.stop()
            except Exception as e:
                print(f"[ERROR]: Error stopping assistant for {self.username}: {e}")

        # Stop bot client
        if self.bot:
            try:
                await self.bot.stop()
            except Exception as e:
                print(f"[ERROR]: Error stopping bot {self.username}: {e}")

        print(f"[INFO]: --- System fully stopped for: @{self.username} ---")
