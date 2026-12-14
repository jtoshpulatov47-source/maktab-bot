import os
import json
import time
import asyncio
from aiohttp import web
from aiogram import Bot, Dispatcher, F, types
from aiogram.filters import CommandStart
from aiogram.types import (
    InlineKeyboardMarkup, InlineKeyboardButton,
    ReplyKeyboardMarkup, KeyboardButton, CallbackQuery
)
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage

BOT_TOKEN = os.getenv("BOT_TOKEN")
ADMIN_ID = os.getenv("ADMIN_ID", "")
CHANNEL_USERNAME = "@uchnuqta_1"
DATA_FILE = "chsb_data.json"
TIME_LIMIT_SECONDS = 3600  # 1 soat = 3600 soniya

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher(storage=MemoryStorage())

# Faol test taymerlarini saqlash
active_timers = {}

# Savol tartib raqamiga ko'ra ballni aniqlash (1-indeksdan boshlab)
def get_question_points(q_num: int) -> float:
    if 1 <= q_num <= 4:
        return 2.0
    elif 5 <= q_num <= 14:
        return 2.6
    elif 15 <= q_num <= 16:
        return 3.0
    return 2.0

# Qolgan vaqtni formatlash
def format_remaining_time(end_time: float) -> str:
    rem = max(0, int(end_time - time.time()))
    mins = rem // 60
    secs = rem % 60
    return f"{mins} daq {secs:02d} son"

# Ma'lumotlar bazasini yuklash va saqlash
def load_data():
    if not os.path.exists(DATA_FILE):
        default_data = {
            "users": {},
            "questions": {
                "5": [
                    {
                        "q": "Namuna (5-sinf): So'z turkumlari nechta?",
                        "options": ["A) 10 ta", "B) 12 ta", "C) 8 ta", "D) 6 ta"],
                        "answer": "B"
                    }
                ],
                "6": [
                    {
                        "q": "Namuna (6-sinf): Fe'l nisbatlari nechta?",
                        "options": ["A) 4 ta", "B) 5 ta", "C) 3 ta", "D) 6 ta"],
                        "answer": "B"
                    }
                ],
                "7": [
                    {
                        "q": "Namuna (7-sinf): Ravish ma'no turlariga ko'ra nechaga bo'linadi?",
                        "options": ["A) 6 ga", "B) 7 ga", "C) 8 ga", "D) 5 ga"],
                        "answer": "A"
                    }
                ]
            },
            "results": []
        }
        save_data(default_data)
        return default_data
    try:
        with open(DATA_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {"users": {}, "questions": {"5": [], "6": [], "7": []}, "results": []}

def save_data(data):
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=4)

db = load_data()

# Holatlar (FSM)
class RegState(StatesGroup):
    waiting_for_name = State()
    waiting_for_grade = State()

class QuizState(StatesGroup):
    solving = State()

class AdminAddQuestion(StatesGroup):
    waiting_for_grade = State()
    waiting_for_text = State()
    waiting_for_opt_a = State()
    waiting_for_opt_b = State()
    waiting_for_opt_c = State()
    waiting_for_opt_d = State()
    waiting_for_correct = State()

# Kanalga obunani tekshirish
async def check_sub(user_id: int) -> bool:
    try:
        member = await bot.get_chat_member(chat_id=CHANNEL_USERNAME, user_id=user_id)
        return member.status in ["creator", "administrator", "member"]
    except Exception:
        return False

def get_sub_kb():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📢 Kanalga obuna bo'lish", url=f"https://t.me/{CHANNEL_USERNAME.replace('@', '')}")],
        [InlineKeyboardButton(text="✅ Obuna bo'ldim", callback_data="check_sub")]
    ])

def get_main_kb(user_id: int):
    kb = [
        [KeyboardButton(text="📝 Test yechish (CHSB)")],
        [KeyboardButton(text="📊 Mening natijalarim"), KeyboardButton(text="👤 Profilim")]
    ]
    if str(user_id) == str(ADMIN_ID):
        kb.append([KeyboardButton(text="👑 Admin Panel")])
    return ReplyKeyboardMarkup(keyboard=kb, resize_keyboard=True)

def cancel_user_timer(user_id: int):
    task = active_timers.pop(user_id, None)
    if task and not task.done():
        task.cancel()

# /start buyrug'i
@dp.message(CommandStart())
async def cmd_start(message: types.Message, state: FSMContext):
    cancel_user_timer(message.from_user.id)
    await state.clear()
    uid = str(message.from_user.id)
    
    if not await check_sub(message.from_user.id):
        await message.answer(
            f"Assalomu alaykum! <b>Ona tili va adabiyot</b> fanidan CHSB testlariga tayyorlovchi botga xush kelibsiz.\n\n"
            f"Botdan foydalanish uchun avval <b>{CHANNEL_USERNAME}</b> kanaliga obuna bo'ling:",
            reply_markup=get_sub_kb(),
            parse_mode="HTML"
        )
        return

    if uid not in db["users"]:
        await state.set_state(RegState.waiting_for_name)
        await message.answer("Ro'yxatdan o'tish uchun <b>Ism va Familiyangizni</b> kiriting:\n<i>(Masalan: Aliyev Vali)</i>", parse_mode="HTML")
    else:
        user = db["users"][uid]
        await message.answer(
            f"Xush kelibsiz, <b>{user['name']}</b> ({user['grade']}-sinf)!\n"
            f"Test yechish uchun quyidagi menyudan foydalaning:",
            reply_markup=get_main_kb(message.from_user.id),
            parse_mode="HTML"
        )

@dp.callback_query(F.data == "check_sub")
async def callback_check_sub(callback: CallbackQuery, state: FSMContext):
    if await check_sub(callback.from_user.id):
        await callback.message.delete()
        uid = str(callback.from_user.id)
        if uid not in db["users"]:
            await state.set_state(RegState.waiting_for_name)
            await callback.message.answer("✅ Obuna tasdiqlandi! Endi <b>Ism va Familiyangizni</b> kiriting:", parse_mode="HTML")
        else:
            await callback.message.answer("✅ Obuna tasdiqlandi!", reply_markup=get_main_kb(callback.from_user.id))
    else:
        await callback.answer("❌ Siz hali kanalga obuna bo'lmadingiz!", show_alert=True)

# Ro'yxatdan o'tish
@dp.message(RegState.waiting_for_name)
async def reg_name(message: types.Message, state: FSMContext):
    await state.update_data(name=message.text.strip())
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="5-sinf", callback_data="reg_grade_5"),
            InlineKeyboardButton(text="6-sinf", callback_data="reg_grade_6"),
            InlineKeyboardButton(text="7-sinf", callback_data="reg_grade_7")
        ]
    ])
    await state.set_state(RegState.waiting_for_grade)
    await message.answer("Sinfingizni tanlang:", reply_markup=kb)

@dp.callback_query(RegState.waiting_for_grade, F.data.startswith("reg_grade_"))
async def reg_grade(callback: CallbackQuery, state: FSMContext):
    grade = callback.data.replace("reg_grade_", "")
    data = await state.get_data()
    uid = str(callback.from_user.id)
    
    db["users"][uid] = {
        "name": data["name"],
        "grade": grade
    }
    save_data(db)
    await state.clear()
    await callback.message.delete()
    await callback.message.answer(
        f"🎉 Tabriklaymiz, <b>{data['name']}</b>! Siz {grade}-sinf o'quvchisi sifatida ro'yxatdan o'tdingiz.",
        reply_markup=get_main_kb(callback.from_user.id),
        parse_mode="HTML"
    )

# Test boshlash
@dp.message(F.text == "📝 Test yechish (CHSB)")
async def choose_test_grade(message: types.Message):
    if not await check_sub(message.from_user.id):
        await message.answer(f"⚠️ Test yechish uchun avval <b>{CHANNEL_USERNAME}</b> kanaliga obuna bo'ling:", reply_markup=get_sub_kb(), parse_mode="HTML")
        return

    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=f"📘 5-sinf ({len(db['questions'].get('5', []))} ta savol)", callback_data="start_quiz_5")],
        [InlineKeyboardButton(text=f"📗 6-sinf ({len(db['questions'].get('6', []))} ta savol)", callback_data="start_quiz_6")],
        [InlineKeyboardButton(text=f"📙 7-sinf ({len(db['questions'].get('7', []))} ta savol)", callback_data="start_quiz_7")]
    ])
    await message.answer(
        "Qaysi sinf bo'yicha <b>Ona tili va adabiyot</b> CHSB testini yechmoqchisiz?\n\n"
        "⏳ <i>Barcha savollar uchun umumiy vaqt reglamenti: <b>1 soat (60 daqiqa)</b>.</i>",
        reply_markup=kb,
        parse_mode="HTML"
    )

# Testni yakunlash va tahlil chiqarish funksiyasi (vaqt tugaganda ham, savollar tugaganda ham ishlaydi)
async def finish_quiz(chat_id: int, user_id: int, state: FSMContext, time_expired: bool = False):
    cancel_user_timer(user_id)
    data = await state.get_data()
    if not data or "grade" not in data:
        await state.clear()
        return

    grade = data["grade"]
    idx = data["q_index"]
    correct_count = data["correct_count"]
    earned_points = data["earned_points"]
    mistakes = data["mistakes"]
    questions = db["questions"][grade]
    total_q = len(questions)

    # Agar vaqt tugagan bo'lsa, javob berilmay qolgan savollarni xatolar ro'yxatiga qo'shish
    if time_expired and idx < total_q:
        for rem_idx in range(idx, total_q):
            q_item = questions[rem_idx]
            q_num = rem_idx + 1
            pts = get_question_points(q_num)
            mistakes.append({
                "num": q_num,
                "pts": f"{pts:g}",
                "q": q_item["q"],
                "chosen": "Belgilanmagan (vaqt tugadi)",
                "correct": q_item["answer"]
            })

    max_points = round(sum(get_question_points(i) for i in range(1, total_q + 1)), 2)
    pct = (earned_points / max_points * 100) if max_points > 0 else 0

    uid = str(user_id)
    user_info = db["users"].get(uid, {"name": "O'quvchi", "grade": grade})

    db["results"].append({
        "user_id": uid,
        "name": user_info["name"],
        "grade": grade,
        "correct_count": correct_count,
        "total_q": total_q,
        "earned_points": earned_points,
        "max_points": max_points,
        "pct": round(pct, 1)
    })
    save_data(db)
    await state.clear()

    header = "⏰ <b>VAQT TUGADI! TEST AVTOMATIK YAKUNLANDI!</b>\n\n" if time_expired else "🏁 <b>CHSB TESTI YAKUNLANDI!</b>\n\n"
    report = (
        f"{header}"
        f"👤 O'quvchi: <b>{user_info['name']}</b>\n"
        f"📚 Sinf: <b>{grade}-sinf (Ona tili va adabiyot)</b>\n"
        f"✅ To'g'ri javoblar: <b>{correct_count} / {total_q} ta</b>\n"
        f"🏅 To'plangan ball: <b>{earned_points:g} / {max_points:g} ball</b> ({pct:.1f}%)\n"
    )

    if mistakes:
        report += "\n🔍 <b>XATOLAR TAHLILI:</b>\n"
        for m in mistakes:
            report += (
                f"\n<b>{m['num']}-savol ({m['pts']} ball):</b> {m['q']}\n"
                f"❌ Sizning javobingiz: <b>{m['chosen']}</b> | ✅ To'g'ri javob: <b>{m['correct']}</b>\n"
            )
    else:
        report += "\n🏆 <b>Barakalla! Maksimal ball to'pladingiz!</b>"

    await bot.send_message(chat_id=chat_id, text=report, reply_markup=get_main_kb(user_id), parse_mode="HTML")

# 1 soatlik taymer fon vazifasi
async def quiz_timer_watcher(chat_id: int, user_id: int, state: FSMContext, end_time: float):
    try:
        delay = max(0, end_time - time.time())
        await asyncio.sleep(delay)
        current_state = await state.get_state()
        if current_state == QuizState.solving.state:
            data = await state.get_data()
            last_msg_id = data.get("last_q_msg_id")
            if last_msg_id:
                try:
                    await bot.delete_message(chat_id=chat_id, message_id=last_msg_id)
                except Exception:
                    pass
            await finish_quiz(chat_id, user_id, state, time_expired=True)
    except asyncio.CancelledError:
        pass

@dp.callback_query(F.data.startswith("start_quiz_"))
async def start_quiz(callback: CallbackQuery, state: FSMContext):
    grade = callback.data.replace("start_quiz_", "")
    questions = db["questions"].get(grade, [])
    
    if not questions:
        await callback.answer("⚠️ Bu sinf uchun hali savollar kiritilmagan!", show_alert=True)
        return

    user_id = callback.from_user.id
    chat_id = callback.message.chat.id
    cancel_user_timer(user_id)

    end_time = time.time() + TIME_LIMIT_SECONDS
    await state.set_state(QuizState.solving)
    await state.update_data(
        grade=grade,
        q_index=0,
        correct_count=0,
        earned_points=0.0,
        mistakes=[],
        end_time=end_time,
        last_q_msg_id=None
    )

    active_timers[user_id] = asyncio.create_task(
        quiz_timer_watcher(chat_id, user_id, state, end_time)
    )

    await callback.message.delete()
    await send_question(chat_id, state)

async def send_question(chat_id: int, state: FSMContext):
    data = await state.get_data()
    grade = data["grade"]
    idx = data["q_index"]
    end_time = data["end_time"]
    questions = db["questions"][grade]
    
    q_num = idx + 1
    pts = get_question_points(q_num)
    pts_str = f"{pts:g}"
    rem_str = format_remaining_time(end_time)
    
    q_item = questions[idx]
    options_text = "\n".join(q_item["options"])
    
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="A", callback_data="ans_A"),
            InlineKeyboardButton(text="B", callback_data="ans_B"),
            InlineKeyboardButton(text="C", callback_data="ans_C"),
            InlineKeyboardButton(text="D", callback_data="ans_D")
        ]
    ])
    
    text = (
        f"⏳ <b>Qolgan vaqt:</b> {rem_str}\n"
        f"❓ <b>Savol {q_num}/{len(questions)}</b> ({grade}-sinf | <b>{pts_str} ball</b>)\n\n"
        f"{q_item['q']}\n\n"
        f"{options_text}"
    )
    sent_msg = await bot.send_message(chat_id=chat_id, text=text, reply_markup=kb, parse_mode="HTML")
    await state.update_data(last_q_msg_id=sent_msg.message_id)

@dp.callback_query(QuizState.solving, F.data.startswith("ans_"))
async def process_answer(callback: CallbackQuery, state: FSMContext):
    data = await state.get_data()
    end_time = data.get("end_time", 0)
    user_id = callback.from_user.id
    chat_id = callback.message.chat.id

    # Vaqt tugagan-tugamaganini tekshirish
    if time.time() >= end_time:
        await callback.answer("⏰ Vaqt tugadi!", show_alert=True)
        try:
            await callback.message.delete()
        except Exception:
            pass
        await finish_quiz(chat_id, user_id, state, time_expired=True)
        return

    chosen = callback.data.replace("ans_", "")
    grade = data["grade"]
    idx = data["q_index"]
    correct_count = data["correct_count"]
    earned_points = data["earned_points"]
    mistakes = data["mistakes"]
    
    questions = db["questions"][grade]
    q_item = questions[idx]
    correct = q_item["answer"]
    q_num = idx + 1
    pts = get_question_points(q_num)
    pts_str = f"{pts:g}"
    
    if chosen == correct:
        correct_count += 1
        earned_points = round(earned_points + pts, 2)
        await callback.answer(f"✅ To'g'ri! (+{pts_str} ball)")
    else:
        await callback.answer(f"❌ Xato! To'g'ri javob: {correct}")
        mistakes.append({
            "num": q_num,
            "pts": pts_str,
            "q": q_item["q"],
            "chosen": chosen,
            "correct": correct
        })
        
    try:
        await callback.message.delete()
    except Exception:
        pass

    idx += 1
    await state.update_data(
        q_index=idx,
        correct_count=correct_count,
        earned_points=earned_points,
        mistakes=mistakes,
        last_q_msg_id=None
    )
    
    if idx < len(questions):
        await send_question(chat_id, state)
    else:
        await finish_quiz(chat_id, user_id, state, time_expired=False)

# Profil va natijalar
@dp.message(F.text == "👤 Profilim")
async def my_profile(message: types.Message):
    uid = str(message.from_user.id)
    if uid in db["users"]:
        u = db["users"][uid]
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="✏️ Ma'lumotlarni qayta kiritish", callback_data="re_register")]
        ])
        await message.answer(
            f"👤 <b>Sizning profilingiz:</b>\n\n"
            f"Ism-familiya: <b>{u['name']}</b>\n"
            f"Sinf: <b>{u['grade']}-sinf</b>",
            reply_markup=kb,
            parse_mode="HTML"
        )
    else:
        await message.answer("Siz hali ro'yxatdan o'tmagansiz. /start ni bosing.")

@dp.callback_query(F.data == "re_register")
async def re_register(callback: CallbackQuery, state: FSMContext):
    await callback.message.delete()
    await state.set_state(RegState.waiting_for_name)
    await callback.message.answer("Yangi <b>Ism va Familiyangizni</b> kiriting:", parse_mode="HTML")

@dp.message(F.text == "📊 Mening natijalarim")
async def my_results(message: types.Message):
    uid = str(message.from_user.id)
    user_res = [r for r in db["results"] if r["user_id"] == uid]
    if not user_res:
        await message.answer("Siz hali birorta ham test yechmagansiz.")
        return
    
    text = "📊 <b>Oxirgi natijalaringiz:</b>\n\n"
    for i, r in enumerate(user_res[-10:], 1):
        ep = r.get('earned_points', r.get('score', 0))
        mp = r.get('max_points', r.get('total', 40))
        text += f"{i}. {r['grade']}-sinf: <b>{ep:g}/{mp:g} ball</b> ({r['pct']}%)\n"
    await message.answer(text, parse_mode="HTML")

# ================= ADMIN PANEL =================
@dp.message(F.text == "👑 Admin Panel")
async def admin_panel(message: types.Message):
    if str(message.from_user.id) != str(ADMIN_ID):
        return
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="➕ Yangi savol qo'shish", callback_data="adm_add_q")],
        [InlineKeyboardButton(text="🗑 Sinf savollarini tozalash", callback_data="adm_clear_q")],
        [InlineKeyboardButton(text="📋 O'quvchilar natijalari", callback_data="adm_view_res")]
    ])
    total_q = sum(len(v) for v in db["questions"].values())
    await message.answer(
        f"⚙️ <b>Admin Boshqaruv Paneli</b>\n\n"
        f"👥 Ro'yxatdan o'tgan o'quvchilar: <b>{len(db['users'])} ta</b>\n"
        f"❓ Bazadagi jami savollar: <b>{total_q} ta</b>",
        reply_markup=kb,
        parse_mode="HTML"
    )

@dp.callback_query(F.data == "adm_add_q")
async def adm_add_start(callback: CallbackQuery, state: FSMContext):
    if str(callback.from_user.id) != str(ADMIN_ID):
        return
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="5-sinf", callback_data="adm_g_5"),
            InlineKeyboardButton(text="6-sinf", callback_data="adm_g_6"),
            InlineKeyboardButton(text="7-sinf", callback_data="adm_g_7")
        ]
    ])
    await state.set_state(AdminAddQuestion.waiting_for_grade)
    await callback.message.answer("Qaysi sinfga savol qo'shmoqchisiz?", reply_markup=kb)
    await callback.answer()

@dp.callback_query(AdminAddQuestion.waiting_for_grade, F.data.startswith("adm_g_"))
async def adm_get_grade(callback: CallbackQuery, state: FSMContext):
    grade = callback.data.replace("adm_g_", "")
    next_num = len(db["questions"].get(grade, [])) + 1
    pts = get_question_points(next_num)
    await state.update_data(grade=grade)
    await state.set_state(AdminAddQuestion.waiting_for_text)
    await callback.message.answer(
        f"<b>{grade}-sinf</b> uchun <b>{next_num}-savol</b> matnini yozing <i>({pts:g} ballik savol)</i>:",
        parse_mode="HTML"
    )
    await callback.answer()

@dp.message(AdminAddQuestion.waiting_for_text)
async def adm_get_text(message: types.Message, state: FSMContext):
    await state.update_data(q=message.text)
    await state.set_state(AdminAddQuestion.waiting_for_opt_a)
    await message.answer("<b>A</b> variant javobini yozing:", parse_mode="HTML")

@dp.message(AdminAddQuestion.waiting_for_opt_a)
async def adm_get_a(message: types.Message, state: FSMContext):
    await state.update_data(opt_a=f"A) {message.text}")
    await state.set_state(AdminAddQuestion.waiting_for_opt_b)
    await message.answer("<b>B</b> variant javobini yozing:", parse_mode="HTML")

@dp.message(AdminAddQuestion.waiting_for_opt_b)
async def adm_get_b(message: types.Message, state: FSMContext):
    await state.update_data(opt_b=f"B) {message.text}")
    await state.set_state(AdminAddQuestion.waiting_for_opt_c)
    await message.answer("<b>C</b> variant javobini yozing:", parse_mode="HTML")

@dp.message(AdminAddQuestion.waiting_for_opt_c)
async def adm_get_c(message: types.Message, state: FSMContext):
    await state.update_data(opt_c=f"C) {message.text}")
    await state.set_state(AdminAddQuestion.waiting_for_opt_d)
    await message.answer("<b>D</b> variant javobini yozing:", parse_mode="HTML")

@dp.message(AdminAddQuestion.waiting_for_opt_d)
async def adm_get_d(message: types.Message, state: FSMContext):
    await state.update_data(opt_d=f"D) {message.text}")
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="A", callback_data="corr_A"),
            InlineKeyboardButton(text="B", callback_data="corr_B"),
            InlineKeyboardButton(text="C", callback_data="corr_C"),
            InlineKeyboardButton(text="D", callback_data="corr_D")
        ]
    ])
    await state.set_state(AdminAddQuestion.waiting_for_correct)
    await message.answer("To'g'ri javob qaysi variant?", reply_markup=kb)

@dp.callback_query(AdminAddQuestion.waiting_for_correct, F.data.startswith("corr_"))
async def adm_save_question(callback: CallbackQuery, state: FSMContext):
    correct = callback.data.replace("corr_", "")
    data = await state.get_data()
    grade = data["grade"]
    
    new_q = {
        "q": data["q"],
        "options": [data["opt_a"], data["opt_b"], data["opt_c"], data["opt_d"]],
        "answer": correct
    }
    
    db["questions"].setdefault(grade, []).append(new_q)
    save_data(db)
    await state.clear()
    await callback.message.delete()
    await callback.message.answer(
        f"✅ Savol <b>{grade}-sinf</b> bazasiga muvaffaqiyatli qo'shildi!\n"
        f"Jami {grade}-sinf savollari: <b>{len(db['questions'][grade])} ta</b>.",
        reply_markup=get_main_kb(callback.from_user.id),
        parse_mode="HTML"
    )

@dp.callback_query(F.data == "adm_clear_q")
async def adm_clear_menu(callback: CallbackQuery):
    if str(callback.from_user.id) != str(ADMIN_ID):
        return
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="🗑 5-sinfni tozalash", callback_data="del_q_5"),
            InlineKeyboardButton(text="🗑 6-sinfni tozalash", callback_data="del_q_6"),
            InlineKeyboardButton(text="🗑 7-sinfni tozalash", callback_data="del_q_7")
        ]
    ])
    await callback.message.answer("⚠️ Qaysi sinfning barcha savollarini o'chirib tashlamoqchisiz?", reply_markup=kb)
    await callback.answer()

@dp.callback_query(F.data.startswith("del_q_"))
async def adm_delete_grade_q(callback: CallbackQuery):
    if str(callback.from_user.id) != str(ADMIN_ID):
        return
    grade = callback.data.replace("del_q_", "")
    db["questions"][grade] = []
    save_data(db)
    await callback.message.delete()
    await callback.message.answer(f"✅ <b>{grade}-sinf</b> savollari tozalandi! Endi yangi savollar qo'shishingiz mumkin.", parse_mode="HTML")

@dp.callback_query(F.data == "adm_view_res")
async def adm_view_results(callback: CallbackQuery):
    if str(callback.from_user.id) != str(ADMIN_ID):
        return
    if not db["results"]:
        await callback.answer("Hali hech kim test yechmadi.", show_alert=True)
        return
    
    text = "📋 <b>Oxirgi 20 ta natija:</b>\n\n"
    for r in db["results"][-20:]:
        ep = r.get('earned_points', r.get('score', 0))
        mp = r.get('max_points', r.get('total', 40))
        text += f"• <b>{r['name']}</b> ({r['grade']}-sinf) — <b>{ep:g}/{mp:g} ball</b> ({r['pct']}%)\n"
    await callback.message.answer(text, parse_mode="HTML")
    await callback.answer()

# Render uchun web server
async def handle_ping(request):
    return web.Response(text="CHSB Bot is active!")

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
