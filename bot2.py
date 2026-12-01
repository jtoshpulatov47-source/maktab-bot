import os
import asyncio
import io
import json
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
DATA_FILE = "votes.json"

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher(storage=MemoryStorage())

INITIAL_VOTES = {
    1001: {"name": "Tiklanuvchi Ovoz 1", "birth_year": "1990", "username": "-", "candidate": "Boltayeva Gulruh"},
    **{1002 + i: {"name": f"Tiklanuvchi Ovoz {2+i}", "birth_year": "1990", "username": "-", "candidate": "Radjabova Dinora"} for i in range(11)},
    **{1013 + i: {"name": f"Tiklanuvchi Ovoz {13+i}", "birth_year": "1990", "username": "-", "candidate": "Istamova Sitora"} for i in range(11)},
    **{1024 + i: {"name": f"Tiklanuvchi Ovoz {24+i}", "birth_year": "1990", "username": "-", "candidate": "Javohir Toshpoʻlatov"} for i in range(11)},
    **{1035 + i: {"name": f"Tiklanuvchi Ovoz {35+i}", "birth_year": "1990", "username": "-", "candidate": "Fazliddinova Nazokat"} for i in range(2)},
    1037: {"name": "Tiklanuvchi Ovoz 37", "birth_year": "1990", "username": "-", "candidate": "Shodiyev Azizbek"},
    **{1038 + i: {"name": f"Tiklanuvchi Ovoz {38+i}", "birth_year": "1990", "username": "-", "candidate": "Rasulov Hamro"} for i in range(4)},
    **{1042 + i: {"name": f"Tiklanuvchi Ovoz {42+i}", "birth_year": "1990", "username": "-", "candidate": "Olimova Ruxshona"} for i in range(2)},
    1044: {"name": "Tiklanuvchi Ovoz 44", "birth_year": "1990", "username": "-", "candidate": "Saidov Jamol"},
    1045: {"name": "Tiklanuvchi Ovoz 45", "birth_year": "1990", "username": "-", "candidate": "Qudratova Nigora"},
    **{1046 + i: {"name": f"Tiklanuvchi Ovoz {46+i}", "birth_year": "1990", "username": "-", "candidate": "Jalilova Mashhura"} for i in range(2)},
    1048: {"name": "Tiklanuvchi Ovoz 48", "birth_year": "1990", "username": "-", "candidate": "Moʻminova Dilnoza"},
    1049: {"name": "Tiklanuvchi Ovoz 49", "birth_year": "1990", "username": "-", "candidate": "Saʼdullayeva Sabina"},
}

def load_votes():
    if not os.path.exists(DATA_FILE):
        save_votes(INITIAL_VOTES)
        return INITIAL_VOTES
    try:
        with open(DATA_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            return {int(k) if str(k).isdigit() else k: v for k, v in data.items()}
    except Exception:
        return INITIAL_VOTES

def save_votes(data):
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=4)

votes_db = load_votes()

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
        [InlineKeyboardButton(text="📥 To'liq Excelni Yuklash", callback_data="admin_download_excel")],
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
        await message.answer("⚠️ Hozirda ovoz berish jarayoni to'xtatilgan.", reply_markup=get_main_keyboard(message.from_user.id))
        return
        
    user_id = message.from_user.id
    if user_id in votes_db:
        cand = votes_db[user_id]["candidate"]
        await message.answer(f"⚠️ Siz allaqachon <b>{cand}</b> uchun ovoz bergansiz!", parse_mode="HTML", reply_markup=get_main_keyboard(message.from_user.id))
        return

    is_subscribed = await check_channel_sub(user_id)
    if not is_subscribed:
        await message.answer(
            f"⚠️ Ovoz berishdan oldin <b>{CHANNEL_USERNAME}</b> kanalimizga obuna bo'lishingiz kerak!",
            reply_markup=get_sub_keyboard(),
            parse_mode="HTML"
        )
        return

    await state.set_state(VoteState.waiting_for_fullname)
    await message.answer("Iltimos, <b>Ism va Familiyangizni</b> kiriting:\n<i>(Masalan: Javohir Toshpo'latov)</i>", parse_mode="HTML")

@dp.callback_query(F.data == "check_subscription")
async def check_sub_callback(callback: CallbackQuery, state: FSMContext):
    user_id = callback.from_user.id
    is_subscribed = await check_channel_sub(user_id)
    
    if is_subscribed:
        await callback.answer("✅ Obuna tasdiqlandi!", show_alert=True)
        await callback.message.delete()
        await state.set_state(VoteState.waiting_for_fullname)
        await callback.message.answer("Iltimos, <b>Ism va Familiyangizni</b> kiriting:\n<i>(Masalan: Javohir Toshpo'latov)</i>", parse_mode="HTML")
    else:
        await callback.answer("❌ Siz hali kanalga obuna bo'lmadingiz! Avval kanalga a'zo bo'ling.", show_alert=True)

@dp.message(VoteState.waiting_for_fullname)
async def process_fullname(message: types.Message, state: FSMContext):
    await state.update_data(fullname=message.text)
    await state.set_state(VoteState.waiting_for_birthyear)
    await message.answer("Rahmat! Endi <b>tug'ilgan yilingizni</b> kiriting:\n<i>(Masalan: 1999)</i>", parse_mode="HTML")

@dp.message(VoteState.waiting_for_birthyear)
async def process_birthyear(message: types.Message, state: FSMContext):
    if not message.text.isdigit() or len(message.text) != 4:
        await message.answer("⚠️ Iltimos, tug'ilgan yilingizni 4 ta raqamda kiriting (masalan: 1999):")
        return
        
    await state.update_data(birthyear=message.text)
    await state.set_state(VoteState.waiting_for_candidate)
    await message.answer("Ma'lumotlar qabul qilindi. Endi quyidagi nomzodlardan biriga ovoz bering:", reply_markup=get_poll_inline_keyboard())

@dp.callback_query(VoteState.waiting_for_candidate, F.data.startswith("vote_"))
async def handle_vote_finish(callback: CallbackQuery, state: FSMContext):
    user_id = callback.from_user.id
    candidate = callback.data.replace("vote_", "")
    user_data = await state.get_data()

    votes_db[user_id] = {
        "name": user_data.get("fullname"),
        "birth_year": user_data.get("birthyear"),
        "username": callback.from_user.username or "Mavjud emas",
        "candidate": candidate
    }
    
    save_votes(votes_db)
    
    await state.clear()
    await callback.answer("✅ Ovozingiz qabul qilindi!", show_alert=False)
    await callback.message.answer(f"✅ Ovozingiz qabul qilindi!\n\n{get_results_text()}", parse_mode="HTML", reply_markup=get_main_keyboard(user_id))

@dp.message(F.text == "📞 Bog'lanish")
async def contact_info(message: types.Message):
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✍️ Bot orqali xabar yozish", callback_data="send_feedback")]
    ])
    await message.answer(
        "📞 <b>Tashkilotchi bilan bog'lanish:</b>\n\n"
        "📱 Telefondagi raqam: <b>+998993449930</b>\n\n"
        "Agar bot orqali xabar yubormoqchi bo'lsangiz, quyidagi tugmani bosing:",
        reply_markup=kb,
        parse_mode="HTML"
    )

@dp.callback_query(F.data == "send_feedback")
async def ask_feedback(callback: CallbackQuery, state: FSMContext):
    await state.set_state(FeedbackState.waiting_for_message)
    await callback.message.answer("✍️ Admin uchun xabaringizni yozib yuboring:")
    await callback.answer()

@dp.message(FeedbackState.waiting_for_message)
async def forward_feedback_to_admin(message: types.Message, state: FSMContext):
    if ADMIN_ID and str(ADMIN_ID).strip():
        sender_info = f"📩 <b>Yangi xabar!</b>\n👤 Kimdan: {message.from_user.full_name} (@{message.from_user.username or 'yoq'})\nID: <code>{message.from_user.id}</code>\n\nMatn:\n{message.text}"
        try:
            await bot.send_message(chat_id=int(ADMIN_ID), text=sender_info, parse_mode="HTML")
            await message.answer("✅ Xabaringiz adminga muvaffaqiyatli yuborildi!", reply_markup=get_main_keyboard(message.from_user.id))
        except Exception as e:
            await message.answer(f"⚠️ Xabar yuborishda xatolik yuz berdi. Iltimos, admin ID to'g'riligini tekshiring.", reply_markup=get_main_keyboard(message.from_user.id))
    else:
        await message.answer("❌ Admin ID belgilanmaganligi sababli xabar yetkazib bo'lmadi.", reply_markup=get_main_keyboard(message.from_user.id))
    await state.clear()

@dp.message(F.text == "📊 Natijalarni ko'rish")
async def show_results_msg(message: types.Message):
    await message.answer(get_results_text(), parse_mode="HTML", reply_markup=get_main_keyboard(message.from_user.id))

@dp.message(F.text == "ℹ️ Qoidalar")
async def show_rules(message: types.Message):
    rules = (
        "ℹ️ <b>So'rovnoma qoidalari va shartlari:</b>\n\n"
        "1. <b>Majburiy obuna:</b> Ovoz berish jarayonida ishtirok etish uchun avval <b>@uchnuqta_1</b> kanaliga obuna bo'lish shart.\n\n"
        "2. <b>Bir martalik ovoz:</b> Har bir foydalanuvchi tizimda faqat bir marotaba ovoz berish huquqiga ega.\n\n"
        "3. <b>To'g'ri ma'lumot:</b> Ro'yxatdan o'tishda Ism-familiya hamda tug'ilgan yil aniq kiritilishi talab etiladi.\n\n"
        "4. <b>Odob-axloq qoidalari:</b> Admin bilan bog'lanish bo'limida haqoratli va nomaqbul so'zlar ishlatish taqiqlanadi.\n\n"
        "5. <b>Shaffoflik:</b> Natijalar va ovoz berganlarning ma'lumotlari xolis hisoblanadi."
    )
    await message.answer(rules, parse_mode="HTML", reply_markup=get_main_keyboard(message.from_user.id))

@dp.message(F.text == "👤 Mening ovozim")
async def show_my_vote(message: types.Message):
    user_id = message.from_user.id
    if user_id in votes_db:
        cand = votes_db[user_id]["candidate"]
        info = votes_db[user_id]
        await message.answer(f"✅ Siz <b>{cand}</b> uchun ovoz bergansiz.\n👤 Kiritilgan ism: {info['name']}\n📅 Tug'ilgan yil: {info['birth_year']}", parse_mode="HTML", reply_markup=get_main_keyboard(user_id))
    else:
        await message.answer("❌ Siz hali ovoz bermagansiz.", reply_markup=get_main_keyboard(user_id))

@dp.message(F.text == "👑 Admin Panel")
async def admin_panel(message: types.Message):
    if str(message.from_user.id) != str(ADMIN_ID):
        await message.answer("⚠️ Boshqaruv paneli faqat admin uchun.")
        return
    await message.answer("⚙️ <b>Admin Boshqaruv Paneli:</b>", reply_markup=get_admin_inline_keyboard(), parse_mode="HTML")

@dp.callback_query(F.data == "admin_download_excel")
async def download_excel(callback: CallbackQuery):
    if str(callback.from_user.id) != str(ADMIN_ID):
        await callback.answer("⚠️ Bu funksiya faqat admin uchun!", show_alert=True)
        return
    if not votes_db:
        await callback.answer("⚠️ Hali hech kim ovoz bermadi!", show_alert=True)
        return

    detailed_data = []
    counts = {c: 0 for c in candidates}
    
    for uid, info in votes_db.items():
        cand = info.get("candidate")
        detailed_data.append({
            "User ID": uid,
            "Ism Familiya": info.get("name"),
            "Tug'ilgan yili": info.get("birth_year"),
            "Username": info.get("username"),
            "Tanlagan nomzodi": cand
        })
        if cand in counts:
            counts[cand] += 1
            
    summary_data = []
    total_votes = len(votes_db)
    for cand in candidates:
        cnt = counts[cand]
        pct = (cnt / total_votes * 100) if total_votes > 0 else 0
        summary_data.append({
            "Nomzod": cand,
            "Ovozlar Soni": cnt,
            "Foiz Ko'rsatkichi (%)": f"{pct:.1f}%"
        })
        
    df_details = pd.DataFrame(detailed_data)
    df_summary = pd.DataFrame(summary_data)
    
    output = io.BytesIO()
    with pd.ExcelWriter(output, engine='openpyxl') as writer:
        df_summary.to_excel(writer, index=False, sheet_name='Umumiy Natijalar')
        df_details.to_excel(writer, index=False, sheet_name='Barcha Ovozlar Tafsiloti')
        
    output.seek(0)
    
    file = BufferedInputFile(output.read(), filename="ovozlar_mukammal_xisoboti.xlsx")
    await callback.message.answer_document(file, caption="📊 Barcha nomzodlar kesimidagi yakuniy natijalar va ovoz berganlar ro'yxati.")
    await callback.answer()

@dp.callback_query(F.data == "admin_toggle_poll")
async def toggle_poll(callback: CallbackQuery):
    global poll_active
    if str(callback.from_user.id) != str(ADMIN_ID):
        return
    poll_active = not poll_active
    status = "ochildi 🟢" if poll_active else "yopildi 🔴"
    await callback.answer(f"So'rovnoma {status}")
    await callback.message.edit_reply_markup(reply_markup=get_admin_inline_keyboard())

@dp.callback_query(F.data == "admin_broadcast")
async def start_broadcast(callback: CallbackQuery, state: FSMContext):
    if str(callback.from_user.id) != str(ADMIN_ID):
        return
    await state.set_state(BroadcastState.waiting_for_message)
    await callback.message.answer("📢 Hammaga yubormoqchi bo'lgan xabaringizni yozib yuboring:")
    await callback.answer()

@dp.message(BroadcastState.waiting_for_message)
async def process_broadcast(message: types.Message, state: FSMContext):
    count = 0
    for uid in all_users:
        try:
            await bot.send_message(uid, message.text)
            count += 1
        except Exception:
            pass
    await message.answer(f"✅ Xabar {count} ta foydalanuvchiga muvaffaqiyatli yuborildi.", reply_markup=get_main_keyboard(message.from_user.id))
    await state.clear()

@dp.callback_query(F.data == "show_results")
async def handle_show_results(callback: CallbackQuery):
    await callback.answer()
    await callback.message.answer(get_results_text(), parse_mode="HTML")

async def handle_ping(request):
    return web.Response(text="Bot runs perfectly!")

async def start_web_server():
    app = web.Application()
    app.router.add_get("/", handle_ping)
    runner = web.AppRunner(app)
    await runner.setup()
    port = int(os.getenv("PORT", 8080))
    site = web.TCPSite(runner, "0.0.0.0", port)
    await site.start()

async def main():
    await start_web_server()
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
