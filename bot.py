
import os
import requests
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

def main():
    if not BOT_TOKEN:
        raise ValueError("BOT_TOKEN missing!")

    app = Application.builder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, chat))

    print("Nova AI is running!")
    app.run_polling()

if __name__ == "__main__":
    main()
