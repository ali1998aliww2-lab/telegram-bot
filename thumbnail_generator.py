import time
import textwrap
import string
import random
import os
import aiofiles
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageEnhance
from config.config import DEFAULT_PHOTO
from database.database import get_infophoto_text_db

# Global session for aiohttp (if needed, otherwise remove)
# from aiohttp import ClientSession
# _session = None
# async def get_session():
#     global _session
#     if _session is None:
#         _session = ClientSession()
#     return _session

def changeImageSize(maxWidth, maxHeight, image):
    image.thumbnail((maxWidth, maxHeight), Image.Resampling.LANCZOS)
    return image

async def generate_thumbnail(videoid, title, duration, views, channel, thumb_url, bot_username, client):
    random_suffix = ''.join(random.choices(string.ascii_lowercase + string.digits, k=5))
    timestamp = int(time.time())
    thumb_path = f"temp_thumb_{videoid}_{timestamp}_{random_suffix}.png"
    output_name = f"final_thumb_{videoid}_{timestamp}_{random_suffix}.png"
    
    try:
        # Download YouTube thumbnail
        async with aiofiles.open(thumb_path, mode="wb") as f:
            async with client.get(thumb_url) as resp:
                if resp.status == 200:
                    await f.write(await resp.read())
                else:
                    print(f"[ERROR]: Failed to download YouTube thumbnail, status: {resp.status}")
                    return DEFAULT_PHOTO

        youtube_thumb = Image.open(thumb_path).convert("RGBA")
        
        # Create background with blur and brightness adjustment
        background = Image.new("RGBA", (1280, 720), (0, 0, 0, 255))
        video_thumb_resized = youtube_thumb.resize((1280, 720), Image.LANCZOS)
        background.paste(video_thumb_resized, (0, 0))
        background = background.filter(filter=ImageFilter.BoxBlur(5))
        background = ImageEnhance.Brightness(background).enhance(0.6)

        # Load fonts (assuming fonts are in assets folder)
        font_path_regular = "assets/font.ttf"
        font_path_bold = "assets/font2.ttf"
        try:
            f_title = ImageFont.truetype(font_path_bold, 70)
            f_info = ImageFont.truetype(font_path_bold, 40)
            f_small = ImageFont.truetype(font_path_regular, 30)
        except Exception as e:
            print(f"[WARNING]: Could not load custom fonts: {e}. Using default.")
            f_title = f_info = f_small = ImageFont.load_default()

        draw = ImageDraw.Draw(background)

        # Get info photo text from database
        info_text = await get_infophoto_text_db(bot_username)
        draw.text((630, 150), info_text, fill="white", font=f_title)

        # Wrap and draw title
        title_str = str(title)
        lines = textwrap.wrap(title_str, width=25)
        y_text = 280
        for line in lines[:2]:
            draw.text((630, y_text), line, fill="white", font=f_info)
            y_text += 60

        # Draw other info
        draw.text((630, 450), f"Views : {views}", fill="white", font=f_small)
        draw.text((630, 500), f"Duration : {duration} Mins", fill="white", font=f_small)
        draw.text((630, 550), f"Channel : {channel}", fill="white", font=f_small)
        
        background.save(output_name)
        return output_name

    except Exception as e:
        print(f"[ERROR]: General error in generate_thumbnail: {e}")
        return DEFAULT_PHOTO
    finally:
        # Clean up temporary files
        if os.path.exists(thumb_path):
            os.remove(thumb_path)
        # if dev_photo and os.path.exists(dev_photo):
        #     os.remove(dev_photo) # Assuming dev_photo is handled externally if needed
