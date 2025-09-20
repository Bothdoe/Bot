
import random
import aiosqlite
import nest_asyncio
import asyncio
from telegram import Update
from telegram.ext import (
    ApplicationBuilder, CommandHandler, MessageHandler,
    ContextTypes, filters
)

# ====== تنظیمات ======
TOKEN = "7712050401:AAGrm1NjD-Vh1l54ghRqFwNtREMobIPYang"  # ⚠️ توکن مستقیم داخل کد
WEBHOOK_URL = "https://your-bot.onrender.com/"  # اینو بعد از دیپلوی تو Render تغییر بده
PORT = 8443
DB_FILE = "replies.db"

auto_reply_enabled = True
BOT_ADMINS = [1232259973]  # آیدی شما

# ====== حل مشکل event loop ======
nest_asyncio.apply()

# ====== دیتابیس ======
async def init_db():
    async with aiosqlite.connect(DB_FILE) as db:
        await db.execute("""
            CREATE TABLE IF NOT EXISTS replies (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                type TEXT NOT NULL,
                content TEXT NOT NULL,
                caption TEXT
            )
        """)
        await db.commit()

# ====== فرمان‌ها ======
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("سلام! ربات آماده پاسخگویی است.")

async def toggle_auto_reply(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id not in BOT_ADMINS:
        await update.message.reply_text("شما اجازه تغییر وضعیت را ندارید.")
        return
    global auto_reply_enabled
    auto_reply_enabled = not auto_reply_enabled
    status = "فعال" if auto_reply_enabled else "غیرفعال"
    await update.message.reply_text(f"پاسخ خودکار اکنون {status} است.")

async def add_reply(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id not in BOT_ADMINS:
        await update.message.reply_text("شما اجازه اضافه کردن پاسخ را ندارید.")
        return
    replied_message = update.message.reply_to_message
    if replied_message and replied_message.video:
        video_file_id = replied_message.video.file_id
        caption = replied_message.caption if replied_message.caption else ""
        async with aiosqlite.connect(DB_FILE) as db:
            await db.execute(
                "INSERT INTO replies (type, content, caption) VALUES (?, ?, ?)",
                ("video", video_file_id, caption)
            )
            await db.commit()
        await update.message.reply_text("ویدئو و کپشن ثبت شد.")
        return
    if len(context.args) >= 2 and context.args[0].lower() == "text":
        content = " ".join(context.args[1:])
        async with aiosqlite.connect(DB_FILE) as db:
            await db.execute("INSERT INTO replies (type, content) VALUES (?, ?)", ("text", content))
            await db.commit()
        await update.message.reply_text("متن ثبت شد.")
        return
    await update.message.reply_text("روش استفاده:\n- ریپلای روی ویدئو + /add1\n- یا: /add1 text متن")

async def remove_reply(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id not in BOT_ADMINS:
        await update.message.reply_text("اجازه حذف ندارید.")
        return
    if len(context.args) == 0:
        await update.message.reply_text("مثال: /remove 1")
        return
    try:
        index = int(context.args[0])
        async with aiosqlite.connect(DB_FILE) as db:
            cursor = await db.execute("SELECT id FROM replies ORDER BY id")
            rows = await cursor.fetchall()
            if 1 <= index <= len(rows):
                reply_id = rows[index-1][0]
                await db.execute("DELETE FROM replies WHERE id=?", (reply_id,))
                await db.commit()
                await update.message.reply_text(f"پاسخ شماره {index} حذف شد.")
            else:
                await update.message.reply_text("شماره نامعتبر.")
    except ValueError:
        await update.message.reply_text("یک عدد وارد کنید.")

async def list_replies(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id not in BOT_ADMINS:
        await update.message.reply_text("اجازه دیدن لیست ندارید.")
        return
    async with aiosqlite.connect(DB_FILE) as db:
        cursor = await db.execute("SELECT type, content FROM replies ORDER BY id")
        rows = await cursor.fetchall()
    if not rows:
        await update.message.reply_text("لیست خالیه.")
        return
    message = "لیست پاسخ‌ها:\n"
    for i, (type_, content) in enumerate(rows, start=1):
        preview = content[:50] + "..." if len(content) > 50 else content
        message += f"{i}. ({type_}) {preview}\n"
    await update.message.reply_text(message)

async def reply_to_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    global auto_reply_enabled
    if not auto_reply_enabled:
        return
    user_name = update.effective_user.first_name
    async with aiosqlite.connect(DB_FILE) as db:
        cursor = await db.execute("SELECT type, content, caption FROM replies ORDER BY RANDOM() LIMIT 1")
        reply = await cursor.fetchone()
    if not reply:
        return
    type_, content, caption = reply
    if type_ == "text":
        await update.message.reply_text(f"{user_name}، {content}",
                                        reply_to_message_id=update.message.message_id)
    elif type_ == "video":
        await update.message.reply_video(video=content,
                                         caption=f"{user_name}، {caption}" if caption else user_name,
                                         reply_to_message_id=update.message.message_id)

# ====== اجرای ربات با Webhook ======
async def main():
    await init_db()
    app = ApplicationBuilder().token(TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("toggle_reply", toggle_auto_reply))
    app.add_handler(CommandHandler("add1", add_reply))
    app.add_handler(CommandHandler("remove", remove_reply))
    app.add_handler(CommandHandler("list", list_replies))
    app.add_handler(MessageHandler(filters.ALL & (~filters.COMMAND), reply_to_message))

    # تنظیم webhook
    await app.bot.set_webhook(url=WEBHOOK_URL)
    print("Webhook set on:", WEBHOOK_URL)

    # اجرای وب‌سرور
    await app.run_webhook(
        listen="0.0.0.0",
        port=PORT,
        url_path="",
        webhook_url=WEBHOOK_URL,
    )

if __name__ == "__main__":
    asyncio.run(main())
