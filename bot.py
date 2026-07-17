import sqlite3
import os
import schedule
import time
import threading
from dotenv import load_dotenv
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import (
    ApplicationBuilder,
    CommandHandler,
    CallbackQueryHandler,
    ContextTypes,
)
from data import daily_scriptures

load_dotenv()
TOKEN = os.getenv("BOT_TOKEN")
# DB setup
conn = sqlite3.connect("users.db", check_same_thread=False)
cursor = conn.cursor()
cursor.execute("CREATE TABLE IF NOT EXISTS users (chat_id INTEGER PRIMARY KEY, day INTEGER)")
conn.commit()

# --- UI ---
def get_menu():
    keyboard = [
        [InlineKeyboardButton("📖 Next", callback_data='next')],
        [InlineKeyboardButton("📊 Progress", callback_data='progress')],
        [InlineKeyboardButton("🔄 Restart", callback_data='restart')]
    ]
    return InlineKeyboardMarkup(keyboard)

# --- Start ---
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id

    cursor.execute("INSERT OR IGNORE INTO users (chat_id, day) VALUES (?, ?)", (chat_id, 1))
    conn.commit()

    await update.message.reply_text(
        "👑 Welcome to the King Scripture System\n\nTap below to begin.",
        reply_markup=get_menu()
    )

# --- Send Day ---
async def send_day(chat_id, day, context):
    if day > len(daily_scriptures):
        await context.bot.send_message(chat_id, "🎉 You completed the journey.")
        return

    data = daily_scriptures[day - 1]

    message = f"""
👑 Day {data['day']} — {data['title']}

📖 Scripture: {data['scripture']}

🧠 {data['focus']}

🔥 {data['action']}
"""

    await context.bot.send_message(chat_id, message, reply_markup=get_menu())

# --- Button Handler ---
async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    chat_id = query.message.chat_id

    cursor.execute("SELECT day FROM users WHERE chat_id=?", (chat_id,))
    result = cursor.fetchone()

    if not result:
        return

    day = result[0]

    if query.data == "next":
        await send_day(chat_id, day, context)
        cursor.execute("UPDATE users SET day=? WHERE chat_id=?", (day + 1, chat_id))

    elif query.data == "progress":
        total = len(daily_scriptures)
        await query.message.reply_text(f"📊 Progress: Day {day-1}/{total}")

    elif query.data == "restart":
        cursor.execute("UPDATE users SET day=1 WHERE chat_id=?", (chat_id,))
        await query.message.reply_text("🔄 Restarted.")
        await send_day(chat_id, 1, context)

    conn.commit()

# --- AUTO DAILY ---
def auto_send(app):
    cursor.execute("SELECT chat_id, day FROM users")
    users = cursor.fetchall()

    for chat_id, day in users:
        if day <= len(daily_scriptures):
            data = daily_scriptures[day - 1]

            message = f"👑 Day {data['day']}\n📖 {data['scripture']}\n🔥 {data['action']}"

            app.bot.send_message(chat_id=chat_id, text=message)

            cursor.execute("UPDATE users SET day=? WHERE chat_id=?", (day + 1, chat_id))
            conn.commit()

def scheduler(app):
    schedule.every().day.at("08:00").do(lambda: auto_send(app))
    while True:
        schedule.run_pending()
        time.sleep(60)

# --- MAIN ---
def main():
    app = (    ApplicationBuilder()    .token(TOKEN)    .connect_timeout(30)    .read_timeout(30)    .build())

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CallbackQueryHandler(button_handler))

    threading.Thread(target=scheduler, args=(app,), daemon=True).start()

    print("✅ Bot running...")
    app.run_polling()

if __name__ == "__main__":
    main()
