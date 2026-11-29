import os
import asyncio
import io
import pandas as pd
from aiohttp import web
from aiogram import Bot, Dispatcher, F, types
from aiogram.filters import CommandStart
from aiogram.types import (
    InlineKeyboardMarkup, InlineKeyboardButton, 
    ReplyKeyboardMarkup, KeyboardButton, CallbackQuery, BufferedInputFile
)
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage

BOT_TOKEN = os.getenv("BOT_TOKEN")
ADMIN_ID = os.getenv("ADMIN_ID", "") 
CHANNEL_USERNAME = "@uchnuqta_1"

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher(storage=MemoryStorage())

votes_db = {} 

candidates = [
    "Boltayeva Gulruh", "Radjabova Dinora", "Istamova Sitora", 
    "Javohir Toshpoʻlatov", "Fazliddinova Nazokat", "Shodiyev Azizbek", "Rasulov Hamro", 
    "Olimova Ruxshona", "Saidov Jamol", "Moʻminova Dildora", 
    "Poʻlatova Maftuna", "Temirova Gulhayo", "Toʻxtamurodov Lazizbek", 
    "Qudratov Najmiddin", "Abdullayeva Nargiza", "Aliyeva Mohinabonu", 
    "Hikmatova Feruza", "Nizomova Mehriniso", "Kamolov Asliddin", 
    "Qudratova Nigora", "Jalilova Mashhura", "Moʻminova Dilnoza", 
    "Nurmatov Azizbek", "Saʼdullayeva Sabina", "Tosheva Nilufar", 
    "Neʼmatova Surayyo", "Zohirova Nigina", "Shodiyeva Orzigul"
]

poll_active = True
all_users = set()

class VoteState(StatesGroup):
    waiting_for_fullname = State()
    waiting_for_birthyear = State()
    waiting_for_candidate = State()

class FeedbackState(StatesGroup):
    waiting_for_message = State()

class BroadcastState(StatesGroup):
    waiting_for_message = State()

async def check_channel_sub(user_id: int) -> bool:
    try:
        member = await bot.get_chat_member(chat_id=CHANNEL_USERNAME, user_id=user_id)
        if member.status in ["creator", "administrator", "member"]:
            return True
        return False
    except Exception:
        return False

def get_sub_keyboard():
    buttons = [
        [InlineKeyboardButton(text="📢 Kanalga obuna bo'lish", url=f"https://t.me/{CHANNEL_USERNAME.replace('@', '')}")],
        [InlineKeyboardButton(text="✅ A'zo bo'ldim (Tekshirish)", callback_data="check_subscription")]
    ]
    return InlineKeyboardMarkup(inline_keyboard=buttons)

def get_main_keyboard(user_id: int):
    keyboard = [
        [KeyboardButton(text="🗳 Ovoz berish"), KeyboardButton(text="📊 Natijalarni ko'rish")],
        [KeyboardButton(text="ℹ️ Qoidalar"), KeyboardButton(text="👤 Mening ovozim")],
        [KeyboardButton(text="📞 Bog'lanish")]
    ]
    if str(user_id) == str(ADMIN_ID):
        keyboard.append([KeyboardButton(text="👑 Admin Panel")])
    return ReplyKeyboardMarkup(keyboard=keyboard, resize_keyboard=True)

def get_poll_inline_keyboard():
    buttons = []
    counts = {c: 0 for c in candidates}
    for item in votes_db.values():
        cand = item.get("candidate")
        if cand in counts:
            counts[cand] += 1

    for cand in candidates:
        cnt = counts[cand]
        buttons.append([InlineKeyboardButton(text=f"🗳 {cand} ({cnt} ovoz)", callback_data=f"vote_{cand}")])
    
    buttons.append([InlineKeyboardButton(text="📊 Natijalarni ko'rish", callback_data="show_results")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)

def get_admin_inline_keyboard():
    status_text = "🔴 So'rovnomani yopish" if poll_active else "🟢 So'rovnomani ochish"
    buttons = [
        [InlineKeyboardButton(text="📥 Excel faylda yuklash", callback_data="admin_download_excel")],
        [InlineKeyboardButton(text=status_text, callback_data="admin_toggle_poll")],
        [InlineKeyboardButton(text="📢 Hammaga e'lon yuborish", callback_data="admin_broadcast")]
    ]
    return InlineKeyboardMarkup(inline_keyboard=buttons)

def get_results_text():
    total_votes = len(votes_db)
    text = "Sizningcha, eng mahoratli va talabchan o'qituvchi kim?\n\n📊 <b>Joriy ovoz berish natijalari:</b>\n\n"
    counts = {c: 0 for c in candidates}
    for item in votes_db.values():
        cand = item.get("candidate")
        if cand in counts:
            counts[cand] += 1
            
    for cand in candidates:
        cnt = counts[cand]
        pct = (cnt / total_votes * 100) if total_votes > 0 else 0
        text += f"🔹 <b>{cand}</b>: {cnt} ta ovoz ({pct:.1f}%)\n"
        
    text += f"\n👥 <b>Jami ovoz berganlar:</b> {total_votes} kishi"
    return text

@dp.message(CommandStart())
async def start_handler(message: types.Message, state: FSMContext):
    await state.clear()
    all_users.add(message.from_user.id)
    await message.answer(
        "Sizningcha, eng mahoratli va talabchan o'qituvchi kim?\n\n"
        "Ovoz berish uchun quyidagi menyudan <b>🗳 Ovoz berish</b> tugmasini bosing:",
        reply_markup=get_main_keyboard(message.from_user.id),
        parse_mode="HTML"
    )

@dp.message(F.text == "🗳 Ovoz berish")
async def start_voting(message: types.Message, state: FSMContext):
    if not poll_active:
        await message.answer("⚠️ Hozirda ovoz berish jarayoni to
