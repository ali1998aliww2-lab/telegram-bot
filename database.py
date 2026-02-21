from motor.motor_asyncio import AsyncIOMotorClient
from config.config import MONGO_DB_URL

# Initialize MongoDB client
yo = AsyncIOMotorClient(MONGO_DB_URL)

# Main database for bot factory management
yoo = yo["bot_factory_db"]
Bots = yoo.bots  # Stores information about each created bot

# Database for individual bot data (dynamic per bot_username)
def get_bot_data_db(bot_username: str):
    bot_db = yo[f"bot_data_{bot_username}"]
    bot_db.general_replies = bot_db["general_replies"]
    return bot_db

# Global collections for various settings
play_control_col = yoo.play_control
bot_name_col = yoo.bot_names
channel_col = yoo.channels
group_col = yoo.groups
join_text_col = yoo.join_texts
infophoto_text_col = yoo.infophoto_texts
must_join_col = yoo.must_join_settings
block_user_col = yoo.blocked_users

async def clean_and_index(collection, field):
    try:
        # Convert string IDs to integers if necessary
        if field in ["user_id", "chat_id"]:
            async for doc in collection.find({field: {"$type": "string"}}):
                try:
                    val_as_int = int(doc[field])
                    await collection.update_one(
                        {"_id": doc["_id"]}, 
                        {"$set": {field: val_as_int}}
                    )
                except:
                    continue 
        
        # Remove duplicate entries based on the field
        pipeline = [
            {"$group": {"_id": f"${field}", "count": {"$sum": 1}, "ids": {"$push": "$_id"}}},
            {"$match": {"count": {"$gt": 1}}}
        ]
        async for duplicate in collection.aggregate(pipeline):
            ids_to_delete = duplicate["ids"][1:] 
            await collection.delete_many({"_id": {"$in": ids_to_delete}})
        
        # Create a unique index on the field
        await collection.create_index(field, unique=True)
        
    except Exception as e:
        print(f"[ERROR]: Failed to clean and index collection {collection.name} (field: {field}): {e}")

async def initialize_factory_indexes():
    print("[INFO]: Initializing database indexes...")
    try:
        await clean_and_index(Bots, "bot_username")
        await clean_and_index(bot_name_col, "bot_username")
        await clean_and_index(channel_col, "bot_username")
        await clean_and_index(group_col, "bot_username")
        await clean_and_index(must_join_col, "bot_username")
        await clean_and_index(join_text_col, "bot_username")
        await clean_and_index(infophoto_text_col, "bot_username")
        await clean_and_index(block_user_col, "user_id")

        # Initialize indexes for each sub-bot's user and chat collections
        async for bot in Bots.find({}, {"bot_username": 1}):
            bot_username = bot["bot_username"]
            bot_db = get_bot_data_db(bot_username)
            await clean_and_index(bot_db.users, "user_id")
            await clean_and_index(bot_db.chats, "chat_id")
            await clean_and_index(bot_db.general_replies, "keyword")
            
    except Exception as e:
        print(f"[ERROR]: General error during index initialization: {e}")
    print("[INFO]: Database indexes initialized.")

# --- Helper functions for common database operations ---

async def get_bot_setting(collection, bot_username: str, field: str, default_value):
    data = await collection.find_one({"bot_username": bot_username})
    if data:
        return data.get(field, default_value)
    return default_value

async def set_bot_setting(collection, bot_username: str, field: str, value):
    await collection.update_one(
        {"bot_username": bot_username}, 
        {"$set": {field: value}}, 
        upsert=True
    )

async def get_user_setting(bot_username: str, collection_name: str, user_id: int, field: str, default_value):
    bot_db = get_bot_data_db(bot_username)
    collection = bot_db[collection_name]
    data = await collection.find_one({"user_id": user_id})
    if data:
        return data.get(field, default_value)
    return default_value

async def set_user_setting(bot_username: str, collection_name: str, user_id: int, field: str, value):
    bot_db = get_bot_data_db(bot_username)
    collection = bot_db[collection_name]
    await collection.update_one(
        {"user_id": user_id}, 
        {"$set": {field: value}}, 
        upsert=True
    )

async def get_chat_setting(bot_username: str, collection_name: str, chat_id: int, field: str, default_value):
    bot_db = get_bot_data_db(bot_username)
    collection = bot_db[collection_name]
    data = await collection.find_one({"chat_id": chat_id})
    if data:
        return data.get(field, default_value)
    return default_value

async def set_chat_setting(bot_username: str, collection_name: str, chat_id: int, field: str, value):
    bot_db = get_bot_data_db(bot_username)
    collection = bot_db[collection_name]
    await collection.update_one(
        {"chat_id": chat_id}, 
        {"$set": {field: value}}, 
        upsert=True
    )

# Specific helper functions
async def is_play_enabled_db(bot_username: str) -> bool:
    return await get_bot_setting(play_control_col, bot_username, "enabled", True)

async def enable_play_db(bot_username: str):
    await set_bot_setting(play_control_col, bot_username, "enabled", True)

async def disable_play_db(bot_username: str):
    await set_bot_setting(play_control_col, bot_username, "enabled", False)

async def get_bot_name_db(bot_username: str) -> str:
    return await get_bot_setting(bot_name_col, bot_username, "bot_name", "Music Bot")

async def set_bot_name_db(bot_username: str, name: str):
    await set_bot_setting(bot_name_col, bot_username, "bot_name", name)

async def get_channel_db(bot_username: str, default_channel: str) -> str:
    return await get_bot_setting(channel_col, bot_username, "channel", default_channel)

async def set_channel_db(bot_username: str, channel: str):
    await set_bot_setting(channel_col, bot_username, "channel", channel)

async def get_group_db(bot_username: str, default_group: str) -> str:
    return await get_bot_setting(group_col, bot_username, "group", default_group)

async def set_group_db(bot_username: str, group: str):
    await set_bot_setting(group_col, bot_username, "group", group)

async def get_join_text_db(bot_username: str) -> str:
    return await get_bot_setting(join_text_col, bot_username, "join_text", "**👋 مرحباً بك في بوت {bot_name} الموسيقي! 🎶\n\nاكتب `تشغيل` متبوعاً باسم الأغنية أو رابط اليوتيوب لبدء الاستماع.**")

async def set_join_text_db(bot_username: str, text: str):
    await set_bot_setting(join_text_col, bot_username, "join_text", text)

async def get_infophoto_text_db(bot_username: str) -> str:
    return await get_bot_setting(infophoto_text_col, bot_username, "infophoto_text", "Music Bot Playing")

async def set_infophoto_text_db(bot_username: str, text: str):
    await set_bot_setting(infophoto_text_col, bot_username, "infophoto_text", text)

async def get_must_join_status_db(bot_username: str) -> str:
    return await get_bot_setting(must_join_col, bot_username, "status", "مفعل")

async def set_must_join_status_db(bot_username: str, status: str):
    await set_bot_setting(must_join_col, bot_username, "status", status)

async def is_served_chat_db(bot_username: str, chat_id: int) -> bool:
    bot_db = get_bot_data_db(bot_username)
    chat = await bot_db.chats.find_one({"chat_id": chat_id})
    return bool(chat)

async def add_served_chat_db(bot_username: str, chat_id: int):
    bot_db = get_bot_data_db(bot_username)
    await bot_db.chats.update_one(
        {"chat_id": chat_id}, 
        {"$set": {"chat_id": chat_id}}, 
        upsert=True
    )

async def del_served_chat_db(bot_username: str, chat_id: int):
    bot_db = get_bot_data_db(bot_username)
    await bot_db.chats.delete_one({"chat_id": chat_id})

async def is_served_user_db(bot_username: str, user_id: int) -> bool:
    bot_db = get_bot_data_db(bot_username)
    user = await bot_db.users.find_one({"user_id": user_id})
    return bool(user)

async def add_served_user_db(bot_username: str, user_id: int):
    bot_db = get_bot_data_db(bot_username)
    await bot_db.users.update_one(
        {"user_id": user_id}, 
        {"$set": {"user_id": user_id}}, 
        upsert=True
    )

async def get_served_users_count_db(bot_username: str) -> int:
    bot_db = get_bot_data_db(bot_username)
    return await bot_db.users.estimated_document_count()

async def get_served_chats_count_db(bot_username: str) -> int:
    bot_db = get_bot_data_db(bot_username)
    return await bot_db.chats.estimated_document_count()

async def is_blocked_user_db(user_id: int) -> bool:
    user = await block_user_col.find_one({"user_id": user_id})
    return bool(user)

async def add_blocked_user_db(user_id: int):
    await block_user_col.update_one(
        {"user_id": user_id}, 
        {"$set": {"user_id": user_id}}, 
        upsert=True
    )

async def del_blocked_user_db(user_id: int):
    await block_user_col.delete_one({"user_id": user_id})

async def get_blocked_users_count_db() -> int:
    return await block_user_col.estimated_document_count()

# Queue management for voice calls
class MusicQueue:
    def __init__(self):
        self.queues = {}

    def add_song(self, chat_id: int, song_data: dict):
        if chat_id not in self.queues:
            self.queues[chat_id] = []
        self.queues[chat_id].append(song_data)

    def get_queue(self, chat_id: int) -> list:
        return self.queues.get(chat_id, [])

    def next_song(self, chat_id: int) -> dict or None:
        if chat_id in self.queues and len(self.queues[chat_id]) > 0:
            return self.queues[chat_id].pop(0)
        return None

    def clear_queue(self, chat_id: int):
        if chat_id in self.queues:
            del self.queues[chat_id]

    def is_empty(self, chat_id: int) -> bool:
        return chat_id not in self.queues or len(self.queues[chat_id]) == 0

music_queue = MusicQueue()

# Active voice calls management
class ActiveCalls:
    def __init__(self):
        self.active_calls = {}

    def add_call(self, bot_username: str, chat_id: int):
        if bot_username not in self.active_calls:
            self.active_calls[bot_username] = set()
        self.active_calls[bot_username].add(chat_id)

    def remove_call(self, bot_username: str, chat_id: int):
        if bot_username in self.active_calls and chat_id in self.active_calls[bot_username]:
            self.active_calls[bot_username].remove(chat_id)
            if not self.active_calls[bot_username]:
                del self.active_calls[bot_username]

    def get_active_calls_for_bot(self, bot_username: str) -> set:
        return self.active_calls.get(bot_username, set())

    def is_chat_active(self, bot_username: str, chat_id: int) -> bool:
        return bot_username in self.active_calls and chat_id in self.active_calls[bot_username]

    def get_total_active_calls(self) -> int:
        return sum(len(chats) for chats in self.active_calls.values())

active_calls_manager = ActiveCalls()
