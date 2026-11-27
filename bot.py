
import os
import threading
from flask import Flask
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application, CommandHandler, CallbackQueryHandler,
    MessageHandler, ContextTypes, filters
)

# Web server
web = Flask(__name__)

@web.route("/")
def home():
    return "Nova AI Assistant is Live! 🚀"

def run_web():
    web.run(
        host="0.0.0.0",
        port=int(os.environ.get("PORT", 10000))
    )

threading.Thread(target=run_web, daemon=True).start()

# Configuration
BOT_TOKEN = os.getenv("BOT_TOKEN")
GROQ_KEY = os.getenv("GROQ_API_KEY")

def main_keyboard():
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton("🤖 AI Chat", callback_data="chat"),
            InlineKeyboardButton("🌍 Translation", callback_data="translate")
        ],
        [
            InlineKeyboardButton("✍️ Writing", callback_data="writing"),
            InlineKeyboardButton("💻 Coding", callback_data="coding")
        ],
        [
            InlineKeyboardButton("ℹ️ Help", callback_data="help")
        ]
    ])

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "Welcome to Nova AI Assistant! 🚀\n\n"
        "Your multilingual AI assistant.\n"
        "Send a message to get started!",
        reply_markup=main_keyboard()
    )

async def help_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "Nova AI Assistant\n\n"
        "• AI Chat\n"
        "• Translation\n"
        "• Writing Help\n"
        "• Coding Help\n\n"
        "Send your message to begin."
    )

async def buttons(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    messages = {
        "chat": "🤖 Send me a question for AI chat.",
        "translate": "🌍 Send text and mention the target language.",
        "writing": "✍️ Send the text you want help writing.",
        "coding": "💻 Send your coding question.",
        "help": "Use /start to open Nova's menu."
    }

    await query.message.reply_text(
        messages.get(query.data, "Choose an option."),
        reply_markup=main_keyboard()
    )

async def chat(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not GROQ_KEY:
        await update.message.reply_text(
            "Nova AI is not connected yet. Please configure GROQ_API_KEY."
        )
        return

    await update.message.reply_text(
        "AI connection will be added in the next step. 🚀"
    )

async def main():
    if not BOT_TOKEN:
        raise ValueError("BOT_TOKEN environment variable is missing.")

    app = Application.builder().token(BOT_TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_cmd))
    app.add_handler(CallbackQueryHandler(buttons))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, chat))

    print("Nova AI Assistant is starting...")
    await app.initialize()
    await app.start()
    await app.updater.start_polling()

    import asyncio
    await asyncio.Event().wait()

if __name__ == "__main__":
    import asyncio
    asyncio.run(main())
