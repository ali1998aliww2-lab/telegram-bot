import asyncio
import os
from pyrogram import idle, filters
from telebot.async_telebot import AsyncTeleBot
from config.config import API_ID, API_HASH, BOT_TOKEN, OWNER_ID, DEV_BOT_TOKEN, DEV_CHANNEL_1, DEV_CHANNEL_2, ACTIVE_BOTS, DEVELOPERS
from utils.client_manager import ClientManager
from database.database import initialize_factory_indexes, Bots
from bot_system import BotSystem

# Initialize the developer channel check bot
bot_for_developers_channel_check = AsyncTeleBot(DEV_BOT_TOKEN)

# Main bot client
main_bot = ClientManager(
    "MainBot",
    api_id=API_ID,
    api_hash=API_HASH,
    bot_token=BOT_TOKEN,
    plugins=dict(root="plugins"),
    in_memory=True
)

async def auto_start_bots():
    errors = []
    newly_started = 0
    async for bot_data in Bots.find({}):
        bot_username = bot_data["bot_username"]
        bot_token = bot_data["token"]
        session_string = bot_data["session"]
        dev_id = bot_data.get("dev")

        if bot_username in ACTIVE_BOTS:
            continue

        try:
            system = BotSystem(bot_username, API_ID, API_HASH)
            await system.start(bot_token, session_string)
            ACTIVE_BOTS[bot_username] = system
            if dev_id: # Add developer to the global set if they have a bot
                DEVELOPERS.add(dev_id)
            newly_started += 1
            print(f"[INFO]: Bot @{bot_username} started successfully.")
        except Exception as e:
            errors.append(f"@{bot_username}: {str(e)}")
            print(f"[ERROR]: Failed to start bot @{bot_username}: {e}")
    return newly_started, errors

async def start_main_bot():
    print("[INFO]: Starting Main Bot...")
    await main_bot.start()
    print(f"[INFO]: Main Bot @{main_bot.me.username} started.")
    
    # Initialize database indexes
    await initialize_factory_indexes()

    # Start all sub-bots
    started_count, errors = await auto_start_bots()
    print(f"[INFO]: Started {started_count} sub-bots. Errors: {len(errors)}")
    if errors:
        print("[ERROR]: Sub-bot startup errors:")
        for error in errors:
            print(f"- {error}")

    print("[INFO]: Bot system fully operational.")
    await idle()
    print("[INFO]: Stopping Main Bot...")
    await main_bot.stop()
    print("[INFO]: Main Bot stopped.")

if __name__ == '__main__':
    asyncio.run(start_main_bot())
