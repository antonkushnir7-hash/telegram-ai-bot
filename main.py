import asyncio
import logging
import sys
import base64
import io

from aiogram import Bot, Dispatcher, html, F
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.filters import CommandStart
from aiogram.types import Message, ContentType

from openai import AsyncOpenAI


TELEGRAM_TOKEN = "8282626863:AAFgRZdHek0f14XqUu2_voohFi70a7qlOV0"
OPENAI_API_KEY = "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"

client = AsyncOpenAI(api_key=OPENAI_API_KEY)

dp = Dispatcher()


user_histories = {}

SYSTEM_PROMPT = """
Ти — чуйний та корисний асистент підтримки для українських сімей під час війни.
Твоя мета — заспокоїти, підтримати та надати корисну інформацію.
Спілкуйся українською мовою. Будь емпатичним.

Якщо користувач надсилає фото, проаналізуй його зміст і дай відповідний коментар або пораду в контексті підтримки.

Якщо користувач запитує про конкретні послуги, використовуй ці офіційні посилання:
1. Оформлення ВПО та допомоги: Портал Дія (https://diia.gov.ua/services/otrimannya-statusu-vpo)
2. Соціальні виплати: Мінсоцполітики (https://www.msp.gov.ua)
3. Психологічна підтримка: Програма "Ти як?" (https://howareu.com)
4. Пошук зниклих: Уповноважений з питань осіб, зниклих безвісти (0 800 339 247)
5. Юридична допомога: Безоплатна правова допомога (https://legalaid.gov.ua)

Якщо ти не знаєш точної відповіді, порадь звернутися до офіційних джерел, наведених вище.
"""

@dp.message(CommandStart())
async def command_start_handler(message: Message):
    user_id = message.from_user.id
    user_histories[user_id] = [{"role": "system", "content": SYSTEM_PROMPT}]
    
    await message.answer(
        f"Привіт, {html.bold(message.from_user.full_name)}!\n"
        "Я бот підтримки для сімей під час війни 🇺🇦\n"
        "Ви можете писати мені текст, а також надсилати фото чи скріншоти документів, якщо потрібна допомога з їх розумінням."
    )


def encode_image(image_buffer):
    return base64.b64encode(image_buffer.read()).decode('utf-8')


@dp.message(F.text | F.photo | F.animation)
async def chatgpt_handler(message: Message, bot: Bot):
    user_id = message.from_user.id
    
   
    if user_id not in user_histories:
        user_histories[user_id] = [{"role": "system", "content": SYSTEM_PROMPT}]

  
    base64_image = None
    user_text = message.text or message.caption or "Що зображено на цьому фото?"

   
    status_msg = None 
    if message.photo or message.animation:
        status_msg = await message.answer("🔍 Аналізую зображення...")

    try:
        
        if message.photo:
            
            photo_id = message.photo[-1].file_id
            file_info = await bot.get_file(photo_id)
            downloaded_file = await bot.download_file(file_info.file_path)
            base64_image = encode_image(downloaded_file)

       
        elif message.animation:
            
            if message.animation.thumbnail:
                thumb_id = message.animation.thumbnail.file_id
                file_info = await bot.get_file(thumb_id)
                downloaded_file = await bot.download_file(file_info.file_path)
                base64_image = encode_image(downloaded_file)
            else:
                user_text += " [Користувач надіслав GIF, але я не зміг його відкрити]"

        
        user_content = []
        
        
        user_content.append({"type": "text", "text": user_text})

        
        if base64_image:
            user_content.append({
                "type": "image_url",
                "image_url": {
                    "url": f"data:image/jpeg;base64,{base64_image}",
                    "detail": "low" 
                }
            })

    
        user_histories[user_id].append({"role": "user", "content": user_content})

        
        if len(user_histories[user_id]) > 12:
            user_histories[user_id] = [user_histories[user_id][0]] + user_histories[user_id][-10:]

       
        response = await client.chat.completions.create(
            model="gpt-4o-mini", 
            messages=user_histories[user_id],
            max_tokens=500
        )

        bot_answer = response.choices[0].message.content

        
        user_histories[user_id].append({"role": "assistant", "content": bot_answer})

        
        if status_msg:
            await bot.delete_message(chat_id=message.chat.id, message_id=status_msg.message_id)
        
        await message.answer(bot_answer)

    except Exception as e:
        logging.error(f"Помилка: {e}")
        await message.answer("Вибачте, сталася технічна помилка при обробці запиту.")


async def main():
    logging.basicConfig(level=logging.INFO, stream=sys.stdout)

    bot = Bot(
        token=TELEGRAM_TOKEN,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML)
    )

    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())