
import os
import asyncio
import tempfile
import logging
import requests
import edge_tts

from flask import Flask
from threading import Thread
from telegram import Update
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    ContextTypes,
    filters
)

# ---------------- CONFIGURATION ----------------

BOT_TOKEN = os.getenv("BOT_TOKEN")
GROQ_API_KEY = os.getenv("GROQ_API_KEY")

CHAT_MODEL = "openai/gpt-oss-20b"
VOICE_MODEL = "whisper-large-v3-turbo"
TTS_VOICE = "en-US-AriaNeural"

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO
)

logger = logging.getLogger(__name__)

# ---------------- WEB SERVER ----------------

web = Flask(__name__)

@web.route("/")
def home():
    return "Nova AI Assistant is Online!"

def run_web():
    web.run(
        host="0.0.0.0",
        port=int(os.environ.get("PORT", 10000)),
        use_reloader=False
    )

Thread(target=run_web, daemon=True).start()

# ---------------- NOVA AI BRAIN ----------------

def ask_nova(question):
    if not GROQ_API_KEY:
        return "Nova AI is not configured yet. Please check the API key."

    try:
        response = requests.post(
            "https://api.groq.com/openai/v1/chat/completions",
            headers={
                "Authorization": f"Bearer {GROQ_API_KEY}",
                "Content-Type": "application/json"
            },
            json={
                "model": CHAT_MODEL,
                "messages": [
                    {
                        "role": "system",
                        "content": (
                            "You are Nova AI Assistant. "
                            "Be helpful, friendly, accurate and clear. "
                            "Answer in the same language as the user. "
                            "If you are unsure, say so honestly."
                        )
                    },
                    {
                        "role": "user",
                        "content": question
                    }
                ],
                "max_completion_tokens": 1500
            },
            timeout=60
        )

        response.raise_for_status()
        data = response.json()

        return data["choices"][0]["message"]["content"] or (
            "Sorry, I could not create an answer."
        )

    except requests.exceptions.Timeout:
        return "Nova is taking too long. Please try again."

    except requests.exceptions.RequestException as e:
        logger.error("Groq API error: %s", e)
        return "Sorry, Nova AI is temporarily unavailable."

    except (KeyError, IndexError, ValueError) as e:
        logger.error("AI response error: %s", e)
        return "Sorry, I could not process that answer."

# ---------------- START COMMAND ----------------

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "Hello! I am Nova AI Assistant 🤖\n\n"
        "You can:\n"
        "💬 Ask me anything\n"
        "🎤 Send me a voice message\n"
        "🎨 Create images using /image\n"
        "ℹ️ Type /help to see commands"
    )

# ---------------- HELP COMMAND ----------------

async def help_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "🤖 NOVA AI COMMANDS\n\n"
        "/start - Start Nova\n"
        "/help - Show help\n"
        "/image your prompt - Generate an image\n\n"
        "You can also send normal text or voice messages."
    )

# ---------------- TEXT CHAT ----------------

async def chat(update: Update, context: ContextTypes.DEFAULT_TYPE):
    question = update.message.text

    if not question:
        return

    waiting = await update.message.reply_text("Nova is thinking... 🤖")

    try:
        answer = await asyncio.to_thread(ask_nova, question)

        await waiting.delete()

        for i in range(0, len(answer), 4000):
            await update.message.reply_text(answer[i:i + 4000])

    except Exception as e:
        logger.exception("Chat error: %s", e)
        await waiting.edit_text(
            "Sorry, something went wrong. Please try again."
        )

# ---------------- IMAGE GENERATION ----------------

async def image_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    prompt = " ".join(context.args).strip()

    if not prompt:
        await update.message.reply_text(
            "Please tell me what image you want.\n"
            "Example: /image a beautiful mountain landscape"
        )
        return

    waiting = await update.message.reply_text(
        "🎨 Nova is creating your image. Please wait..."
    )

    try:
        encoded_prompt = requests.utils.quote(prompt, safe="")

        url = (
            "https://image.pollinations.ai/prompt/"
            f"{encoded_prompt}?width=1024&height=1024"
        )

        response = await asyncio.to_thread(
            requests.get,
            url,
            timeout=120
        )

        response.raise_for_status()

        if not response.headers.get(
            "Content-Type", ""
        ).startswith("image/"):
            raise ValueError("Image service did not return an image.")

        await waiting.delete()

        await update.message.reply_photo(
            photo=response.content,
            caption=prompt[:1024]
        )

    except Exception as e:
        logger.exception("Image error: %s", e)

        await waiting.edit_text(
            "Sorry, image generation failed. Please try again later."
        )

# ---------------- VOICE MESSAGE HANDLER ----------------

async def voice_handler(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):
    if not GROQ_API_KEY:
        await update.message.reply_text(
            "Voice service is not configured. Please check the API key."
        )
        return

    waiting = await update.message.reply_text(
        "🎤 Nova is listening to your voice..."
    )

    audio_path = None
    output_path = None

    try:
        voice_file = await context.bot.get_file(
            update.message.voice.file_id
        )

        with tempfile.NamedTemporaryFile(
            suffix=".ogg",
            delete=False
        ) as f:
            audio_path = f.name

        await voice_file.download_to_drive(audio_path)

        # Convert voice to text
        def transcribe():
            with open(audio_path, "rb") as audio:
                response = requests.post(
                    "https://api.groq.com/openai/v1/audio/transcriptions",
                    headers={
                        "Authorization": f"Bearer {GROQ_API_KEY}"
                    },
                    files={
                        "file": ("voice.ogg", audio, "audio/ogg")
                    },
                    data={
                        "model": VOICE_MODEL
                    },
                    timeout=120
                )

            response.raise_for_status()
            return response.json()["text"]

        question = await asyncio.to_thread(transcribe)

        # Get Nova's answer
        answer = await asyncio.to_thread(
            ask_nova,
            question
        )

        await waiting.edit_text(
            f"🎤 You said:\n{question}\n\n"
            f"🤖 Nova:\n{answer[:3000]}"
        )

        # Convert answer to speech
        with tempfile.NamedTemporaryFile(
            suffix=".mp3",
            delete=False
        ) as f:
            output_path = f.name

        await edge_tts.Communicate(
            answer[:4000],
            voice=TTS_VOICE
        ).save(output_path)

        with open(output_path, "rb") as audio:
            await update.message.reply_voice(
                voice=audio,
                caption="🔊 Nova's voice reply"
            )

    except Exception as e:
        logger.exception("Voice error: %s", e)

        await waiting.edit_text(
            "Sorry, Nova could not process that voice message. "
            "Please try again."
        )

    finally:
        for path in (audio_path, output_path):
            if path and os.path.exists(path):
                os.remove(path)

# ---------------- MAIN ----------------

def main():
    if not BOT_TOKEN:
        raise ValueError("BOT_TOKEN is missing in Render Environment!")

    if not GROQ_API_KEY:
        logger.warning("GROQ_API_KEY is missing!")

    app = Application.builder().token(BOT_TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_cmd))
    app.add_handler(CommandHandler("image", image_cmd))

    # Voice handler must be registered
    app.add_handler(
        MessageHandler(filters.VOICE, voice_handler)
    )

    # Normal text handler
    app.add_handler(
        MessageHandler(filters.TEXT & ~filters.COMMAND, chat)
    )

    logger.info("Nova AI Assistant is starting...")
    app.run_polling()

if __name__ == "__main__":
    main()

