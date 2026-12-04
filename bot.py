
import os
import edge_tts
import tempfile
import requests
import asyncio
from flask import Flask
from threading import Thread
from telegram import Update
from telegram.ext import Application, CommandHandler, MessageHandler, ContextTypes, filters

web = Flask(__name__)

@web.route("/")
def home():
    return "Nova AI Assistant is Online!"

def run_web():
    web.run(host="0.0.0.0", port=int(os.environ.get("PORT", 10000)))

Thread(target=run_web, daemon=True).start()

BOT_TOKEN = os.getenv("BOT_TOKEN")
GROQ_API_KEY = os.getenv("GROQ_API_KEY")

def ask_nova(question):
    if not GROQ_API_KEY:
        return "AI key is missing. Please check Render Environment."

    try:
        response = requests.post(
            "https://api.groq.com/openai/v1/chat/completions",
            headers={
                "Authorization": f"Bearer {GROQ_API_KEY}",
                "Content-Type": "application/json"
            },
            json={
                "model": "openai/gpt-oss-20b",
                "messages": [
                    {
                        "role": "system",
                        "content": "You are Nova AI Assistant. Answer any user question helpfully, accurately, and in the language the user uses."
                    },
                    {"role": "user", "content": question}
                ],
                "max_completion_tokens": 1500
            },
            timeout=45
        )
        response.raise_for_status()
        return response.json()["choices"][0]["message"]["content"]

    except requests.exceptions.RequestException:
        return "Sorry, AI is temporarily unavailable. Please try again."

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "Hello! I am Nova AI Assistant. Ask me anything! 🤖"
    )

async def chat(update: Update, context: ContextTypes.DEFAULT_TYPE):
    question = update.message.text
    waiting = await update.message.reply_text("Thinking... 🤖")

    answer = await __import__("asyncio").to_thread(ask_nova, question)

    await waiting.delete()

    for i in range(0, len(answer), 4000):
        await update.message.reply_text(answer[i:i+4000])
async def image_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    prompt = " ".join(context.args).strip()

    if not prompt:
        await update.message.reply_text(
            "Please tell me what image you want. Example: /image a cute cat"
        )
        return

    waiting = await update.message.reply_text(
        "🎨 Nova is creating your image. Please wait..."
    )

    try:
        encoded_prompt = requests.utils.quote(prompt, safe="")
        url = f"https://image.pollinations.ai/prompt/{encoded_prompt}?width=1024&height=1024"

        response = await asyncio.to_thread(
            requests.get, url, timeout=120
        )
        response.raise_for_status()

        if not response.headers.get("Content-Type", "").startswith("image/"):
            raise ValueError("The image service did not return an image.")

        await waiting.delete()

        await update.message.reply_photo(
            photo=response.content,
            caption=prompt[:1024]
        )

    except Exception as e:
        await waiting.edit_text(
            f"Sorry, image generation failed. Please try again. ({str(e)[:200]})"
        )
async def voice_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.message.voice:
        return

    waiting = await update.message.reply_text("🎤 Nova is listening...")

    audio_path = None
    output_path = None

    try:
        voice_file = await context.bot.get_file(update.message.voice.file_id)

        with tempfile.NamedTemporaryFile(suffix=".ogg", delete=False) as f:
            audio_path = f.name

        await voice_file.download_to_drive(audio_path)

        def transcribe():
            with open(audio_path, "rb") as audio:
                response = requests.post(
                    "https://api.groq.com/openai/v1/audio/transcriptions",
                    headers={"Authorization": f"Bearer {GROQ_API_KEY}"},
                    files={"file": audio},
                    data={"model": "whisper-large-v3-turbo"},
                    timeout=120
                )
            response.raise_for_status()
            return response.json()["text"]

        question = await asyncio.to_thread(transcribe)
        answer = await asyncio.to_thread(ask_nova, question)

        await waiting.edit_text(f"🎤 You said: {question}\n\n🤖 Nova: {answer}")

        with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as f:
            output_path = f.name

        await edge_tts.Communicate(
            answer,
            voice="en-US-AriaNeural"
        ).save(output_path)

        with open(output_path, "rb") as audio:
            await update.message.reply_voice(voice=audio)

    except Exception as e:
        await waiting.edit_text(f"Voice error: {str(e)[:200]}")

    finally:
        for path in (audio_path, output_path):
            if path and os.path.exists(path):
                os.remove(path)        
def main():
    if not BOT_TOKEN:
        raise ValueError("BOT_TOKEN missing!")

    app = Application.builder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("image", image_cmd))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, chat))

    print("Nova AI is running!")
    app.run_polling()

if __name__ == "__main__":
    main()
