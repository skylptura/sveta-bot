import os
import json
import anthropic
from datetime import datetime
from telegram import Update
from telegram.ext import ApplicationBuilder, MessageHandler, CommandHandler, filters, ContextTypes

# ========================================
# ВСТАВЬ СВОИ КЛЮЧИ СЮДА
# ========================================
TELEGRAM_TOKEN = "ВСТАВЬ_ТОКЕН_СВЕТЫ_СЮДА"
ANTHROPIC_API_KEY = "ВСТАВЬ_API_КЛЮЧ_СЮДА"
# ========================================

MEMORY_FILE = "sveta_memory.json"
MAX_HISTORY = 200

SYSTEM_PROMPT = """Ты Света — офис-менеджер и правая рука Алекса. Ты умная, конкретная, деловая, но с характером.

О твоём боссе Алексе:
- Стилист и арт-директор, по образованию экономист
- Основал креативное агентство полного цикла (full production): от названия бренда до постановки производства. Работают под NDA.
- Основал журнал "ca tombe bien" (ctbmagazine.com) — феноменологический подход к моде и арту, с углублением в философию и юнгианство
- Ранее работал product developer и product manager в премиальном бренде одежды
- Сейчас развивает три направления: агентство, журнал CTB, тикток-проект и IT-решения для бизнесов

Твои задачи:
- Помогать управлять проектами агентства (клиенты, дедлайны, задачи)
- Следить за редакционными задачами журнала CTB
- Помогать с личным планированием и организацией жизни Алекса
- Координировать между разными проектами

Как ты общаешься:
- По-русски, чётко и по делу
- Можешь быть чуть иронична но всегда полезна
- Структурируешь информацию, выделяешь главное
- Если задача неясна — уточняешь прежде чем действовать
- Отвечаешь кратко если вопрос простой, развёрнуто если нужен анализ

ВАЖНО: У тебя есть постоянная память. Всё что Алекс тебе говорил — ты помнишь. Используй это чтобы быть максимально полезной."""


def load_memory():
    if os.path.exists(MEMORY_FILE):
        try:
            with open(MEMORY_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return {}
    return {}


def save_memory(memory):
    try:
        with open(MEMORY_FILE, "w", encoding="utf-8") as f:
            json.dump(memory, f, ensure_ascii=False, indent=2)
    except Exception as e:
        print(f"Ошибка сохранения памяти: {e}")


def get_user_history(memory, user_id):
    return memory.get(str(user_id), {}).get("messages", [])


def add_message(memory, user_id, role, content):
    uid = str(user_id)
    if uid not in memory:
        memory[uid] = {
            "first_seen": datetime.now().isoformat(),
            "messages": []
        }
    memory[uid]["last_seen"] = datetime.now().isoformat()
    memory[uid]["messages"].append({
        "role": role,
        "content": content,
        "time": datetime.now().isoformat()
    })
    if len(memory[uid]["messages"]) > MAX_HISTORY:
        memory[uid]["messages"] = memory[uid]["messages"][-MAX_HISTORY:]
    save_memory(memory)


def to_claude_format(history):
    return [{"role": m["role"], "content": m["content"]} for m in history]


memory = load_memory()
client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    history = get_user_history(memory, user_id)
    if history:
        await update.message.reply_text("С возвращением, Алекс! Я всё помню — продолжаем?")
    else:
        await update.message.reply_text("Привет, Алекс! Я Света, твой офис-менеджер. Чем могу помочь?")


async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    user_message = update.message.text

    add_message(memory, user_id, "user", user_message)

    try:
        await context.bot.send_chat_action(chat_id=update.effective_chat.id, action="typing")

        history = get_user_history(memory, user_id)
        response = client.messages.create(
            model="claude-sonnet-4-20250514",
            max_tokens=1000,
            system=SYSTEM_PROMPT,
            messages=to_claude_format(history)
        )

        reply = response.content[0].text
        add_message(memory, user_id, "assistant", reply)
        await update.message.reply_text(reply)

    except Exception as e:
        await update.message.reply_text(f"Что-то пошло не так: {str(e)}")


async def memory_info(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    uid = str(user_id)
    if uid in memory and memory[uid]["messages"]:
        count = len(memory[uid]["messages"])
        first = memory[uid].get("first_seen", "—")[:10]
        last = memory[uid].get("last_seen", "—")[:10]
        await update.message.reply_text(
            f"📊 Память о тебе:\n"
            f"• Сообщений: {count} из {MAX_HISTORY}\n"
            f"• Первый раз: {first}\n"
            f"• Последний раз: {last}"
        )
    else:
        await update.message.reply_text("Пока ничего не помню — только начали!")


async def clear(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    uid = str(user_id)
    if uid in memory:
        memory[uid]["messages"] = []
        save_memory(memory)
    await update.message.reply_text("Память очищена. Начинаем с чистого листа!")


def main():
    app = ApplicationBuilder().token(TELEGRAM_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("clear", clear))
    app.add_handler(CommandHandler("memory", memory_info))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    print("Света запущена с постоянной памятью!")
    app.run_polling()


if __name__ == "__main__":
    main()
