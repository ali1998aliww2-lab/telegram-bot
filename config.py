import os

# Telegram API credentials
API_ID = int(os.environ.get("API_ID", "34302226"))
API_HASH = os.environ.get("API_HASH", "2d462611c8dcb61d1b42c851acf6d673")
BOT_TOKEN = os.environ.get("BOT_TOKEN", "8190303741:AAE7bscc0KZnepem-7UFeLNKc5jblt-s5NA")

# Owner details
OWNER_ID = list(map(int, os.environ.get("OWNER_ID", "6094238403").split()))
OWNER_USERNAME = os.environ.get("OWNER_USERNAME", "vip_Aws")
OWNER_NAME = os.environ.get("OWNER_NAME", "𓏺 َ𝗬𝗼𝘂𝘀𝗲𝗳 .")

# MongoDB connection string
MONGO_DB_URL = os.environ.get("MONGO_DB_URL", "mongodb+srv://kloolplpl1:Huseenslah96@yuseef996gg.mkfmfd3.mongodb.net/?appName=yuseef996GG")

# Support channels and groups
SUPPORT_CHANNEL = os.environ.get("SUPPORT_CHANNEL", "https://t.me/Y_F_O")
SUPPORT_GROUP = os.environ.get("SUPPORT_GROUP", "https://t.me/SourceXchat")

# Default photo for messages (can be a direct link or file_id)
DEFAULT_PHOTO = os.environ.get("DEFAULT_PHOTO", "https://t.me/MusicxXxYousef/233")

# Developer channel check (for mandatory join)
DEV_CHANNEL_1 = os.environ.get("DEV_CHANNEL_1", "@Y_F_O")
DEV_CHANNEL_2 = os.environ.get("DEV_CHANNEL_2", "@ExpSource")
DEV_BOT_TOKEN = os.environ.get("DEV_BOT_TOKEN", "7456691015:AAFL9jPKzgEeev7TGkKlZ8AlrFttrWLbKtM")

# Other configurations
RAPIDAPI_KEY = os.environ.get("RAPIDAPI_KEY", "d011f4fae3mshf19f4d17200f35bp12f522jsn11d0c6782267")

# In-memory caches for performance
ACTIVE_BOTS = {}
ACTIVE_CALLS = {}
BOT_NAMES = {}
DEV_IDS = {}
DEV_NAMES = {}
CHANNELS = {}
GROUPS = {}
JOIN_TEXTS = {}
INFOPHOTO_TEXTS = {}
OFF_PV = []
DEVELOPERS = set()
