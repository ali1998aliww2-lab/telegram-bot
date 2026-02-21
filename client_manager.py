import asyncio
from pyrogram import Client, filters
from pyrogram.handlers import MessageHandler

class ClientManager(Client):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.waiting_responses = {}

    async def ask(self, chat_id, text, timeout=120, *args, **kwargs):
        if chat_id in self.waiting_responses:
            try:
                old_future = self.waiting_responses.pop(chat_id)
                if not old_future.done():
                    old_future.cancel()
            except:
                pass

        sent_message = await self.send_message(chat_id, text, *args, **kwargs)
        loop = asyncio.get_running_loop()
        future = loop.create_future()
        self.waiting_responses[chat_id] = future
        
        try:
            response = await asyncio.wait_for(future, timeout=timeout)
            try:
                await sent_message.delete()
            except:
                pass
            return response

        except asyncio.TimeoutError:
            try:
                await self.send_message(chat_id, "انتهى وقت الرد، تم إلغاء العملية.")
                await sent_message.delete()
            except:
                pass
            return None
            
        finally:
            self.waiting_responses.pop(chat_id, None)

async def handle_responses(client: ClientManager, message):
    if not message.chat:
        return
    chat_id = message.chat.id
    if chat_id in client.waiting_responses:
        future = client.waiting_responses[chat_id]
        if not future.done():
            future.set_result(message)
            message.stop_propagation()
