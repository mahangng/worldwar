# ==========================================
# WORLD WAR - RUBIKA GROUP BOT
# نسخه خفن نهایی - GapGPT + SSL fix
# ==========================================

import json
import re
import ssl
import time
import logging
import asyncio
import unicodedata
from pathlib import Path
from urllib.request import Request, urlopen

from rubka import Robot, Message

# ==========================================
# تنظیمات
# ==========================================

BOT_NAME = "World War"
OWNER_NAME = "آرمین"
OWNER_ID = "@Admin_GNG"

BOT_TOKEN = "DBHBAH0EEOEMNAHFZFVFJBEJZPDRVSHJKXZEZIPTRZYQKNNVAOUVGKOXLGUKOAUZ"

OWNER_IDS = {
    "b0K8dPT0nOE0326d922a0f9a0724b0bb",
    "b0KPggh0nOE08fffaf81200683b191fd",
    "u0K8dPT04425db5594e9be67c591e559",
}

DATA_FILE = Path("world_war_groups.json")

AI_PREFIX = "+"

# ==========================================
# 🔑 GapGPT
# ==========================================
AI_URL = "https://api.gapgpt.ir/v1/chat/completions"
GAPGPT_API_KEY = "sk-UAChKar9Vsvxv2r8r7YI7dXIwohLYeCiT4VAtH0PFLLRxrf8"

AI_MODEL = "gpt-4o-mini"
AI_MAX_TOKENS = 500
AI_TIMEOUT = 30

COOLDOWN = 5  # ثانیه

# ==========================================
# ⚠️ SSL context - برای سرورهای ایرانی که زنجیره گواهی کامل ندارن
# ==========================================
_SSL_CTX = ssl.create_default_context()
_SSL_CTX.check_hostname = False
_SSL_CTX.verify_mode = ssl.CERT_NONE

# ==========================================
# لاگ
# ==========================================

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s"
)
log = logging.getLogger(BOT_NAME)

# ==========================================
# ذخیره گروه‌ها
# ==========================================

active_groups = set()

def load_groups():
    global active_groups
    if DATA_FILE.exists():
        try:
            with DATA_FILE.open("r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, list):
                active_groups = {str(x) for x in data if x}
        except Exception:
            log.exception("خطا در خواندن فایل گروه‌ها")

def save_groups():
    try:
        with DATA_FILE.open("w", encoding="utf-8") as f:
            json.dump(sorted(active_groups), f, ensure_ascii=False, indent=2)
    except Exception:
        log.exception("خطا در ذخیره فایل گروه‌ها")

load_groups()

# ==========================================
# نرمال‌سازی
# ==========================================

def normalize(text):
    text = unicodedata.normalize("NFKC", str(text))
    text = text.translate(str.maketrans({"ي": "ی", "ى": "ی", "ك": "ک"}))
    return text.casefold()

def strip_hidden(text):
    text = unicodedata.normalize("NFKC", str(text))
    text = re.sub(
        r"[\u200b-\u200f\u202a-\u202e\u2060-\u2069\u00ad\ufeff\u061c]",
        "", text
    )
    text = re.sub(r"\s+", "", text)
    return text.casefold()

# ==========================================
# فیلتر قدرتمند
# ==========================================

BAD_WORDS = {"کیر", "کص", "جنده", "fuck", "shit", "bitch"}

LINK_MARKERS = [
    "http", "https", "www",
    ".com", ".ir", ".net", ".org", ".io", ".me", ".co",
    ".info", ".biz", ".app", ".dev", ".xyz", ".online", ".site",
    "t.me", "telegram", "telegra.ph", "rubika.ir", "eitaa.com",
    "روبیکا", "ایتا", "سروش", "بله",
    "داتکام", "داتایران", "داتنت", "داتاورگ",
]

AT_BYPASS_RE = re.compile(
    r"(^|\s)ات\s*[A-Za-z0-9_]{2,}|"
    r"(^|\s)ایدی\s+[A-Za-z0-9_]{2,}|"
    r"@\s*[A-Za-z0-9_]{2,}"
)

ID_PATTERNS = [
    re.compile(r"[gub]0[a-z0-9]{10,}"),
    re.compile(r"[gub]0[0-9a-f]{20,}"),
]

DOT_LINK_RE = re.compile(
    r"\w\s*\.\s*(com|ir|net|org|io|me|co|info|biz|app|dev|xyz|online|site)\b",
    re.I
)

def has_link(text):
    flat = strip_hidden(text)
    for marker in LINK_MARKERS:
        if strip_hidden(marker) in flat:
            return True
    if DOT_LINK_RE.search(text):
        return True
    if re.search(r"\bdot\s*(com|ir|net|org)\b", text, re.I):
        return True
    return False

def has_at(text):
    if "@" in text:
        return True
    if AT_BYPASS_RE.search(text):
        return True
    return False

def has_id(text):
    flat = strip_hidden(text)
    for p in ID_PATTERNS:
        if p.search(flat):
            return True
    return False

def is_bad(text):
    if not text:
        return False
    n = strip_hidden(text)
    for w in BAD_WORDS:
        if strip_hidden(w) in n:
            return True
    if has_link(text):
        return True
    if has_at(text):
        return True
    if has_id(text):
        return True
    return False

# ==========================================
# تشخیص سوالات خاص
# ==========================================

OWNER_WORDS = {"مالک", "صاحب", "سازنده", "ادمین", "بابات", "بابا",
               "owner", "admin", "creator", "ادمینش"}
ID_WORDS = {"آیدی", "ایدی", "id", "پیوی", "pv", "یوزرنیم", "username",
            "اکانت", "account"}
WHO_WORDS = {"کی", "کیه", "کیست", "کدوم", "who", "چیه", "چیست"}
NAME_BOT_MARKERS = [
    "اسمت", "نامت", "اسم تو", "نام تو",
    "اسم ربات", "اسم بات", "نام ربات", "نام بات",
    "your name", "what is your name",
]
INTRO_MARKERS = [
    "معرفی کن", "خودت رو بگو", "خودتو بگو", "بگو کی هستی",
    "معرفی خودت", "introduce yourself",
]
YOU_WHO = ["تو کی هستی", "تو چی هستی", "شما کی هستید", "who are you"]

def detect_special(text):
    if not text:
        return None
    n = normalize(text)
    n = re.sub(r"\s+", " ", n).strip()

    has_owner = any(k in n for k in OWNER_WORDS)
    has_id = any(k in n for k in ID_WORDS)
    has_who = any(k in n for k in WHO_WORDS)

    if has_owner and has_id:
        return "owner_id"
    if has_owner and has_who:
        return "owner_name"
    if any(m in n for m in NAME_BOT_MARKERS):
        return "bot_name"
    if any(m in n for m in INTRO_MARKERS):
        return "bot_name"
    if any(m in n for m in YOU_WHO):
        return "bot_name"
    return None

def answer_special(kind):
    if kind == "owner_id":
        return (
            f"🔐 آیدی مالک من:\n"
            f"{OWNER_ID}\n\n"
            f"👑 با احترام، {OWNER_NAME} عزیز"
        )
    if kind == "owner_name":
        return (
            f"👑 مالک من {OWNER_NAME} عزیزه\n"
            f"📬 آیدی مالک: {OWNER_ID}"
        )
    if kind == "bot_name":
        return (
            f"⚡ من {BOT_NAME} هستم — نگهبان گروه شما\n\n"
            f"🎯 کارهام:\n"
            f"• حذف فوری لینک، آیدی و منشن\n"
            f"• پاسخ به سوالات با هوش مصنوعی (با +)\n"
            f"• فیلتر کلمات نامناسب\n\n"
            f"👑 مالک: {OWNER_NAME}\n"
            f"📬 آیدی مالک: {OWNER_ID}"
        )
    return None

# ==========================================
# هوش مصنوعی (GapGPT) - با SSL bypass
# ==========================================

def ask_ai_sync(prompt):
    payload = {
        "model": AI_MODEL,
        "messages": [
            {"role": "system", "content": "به فارسی جواب بده. کوتاه و مفید باش. حداکثر ۳ خط."},
            {"role": "user", "content": prompt[:1500]},
        ],
        "max_tokens": AI_MAX_TOKENS,
        "temperature": 0.6,
        "stream": False,
    }
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = Request(
        AI_URL,
        data=body,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {GAPGPT_API_KEY}",
            "User-Agent": "Mozilla/5.0",
        },
        method="POST",
    )
    # ⬇️ context پاس داده میشه تا خطای SSL رفع بشه
    with urlopen(req, timeout=AI_TIMEOUT, context=_SSL_CTX) as resp:
        data = json.loads(resp.read().decode("utf-8", errors="replace"))

    if "error" in data:
        log.error("GapGPT error: %s", data.get("error"))
        return None

    answer = (
        data.get("choices", [{}])[0]
        .get("message", {})
        .get("content", "")
    )
    return answer.strip()[:3000] if answer else None


async def ask_ai(prompt):
    try:
        return await asyncio.wait_for(
            asyncio.to_thread(ask_ai_sync, prompt),
            timeout=AI_TIMEOUT + 3
        )
    except Exception as e:
        log.error("خطای هوش مصنوعی: %s", e)
        return None

# ==========================================
# حذف فوری
# ==========================================

def fire_delete(message):
    async def _do():
        try:
            await message.delete()
        except Exception as e:
            log.warning("حذف ناموفق (ربات ادمین هست؟): %s", e)

    try:
        asyncio.create_task(_do())
    except Exception:
        log.exception("خطا در زمان‌بندی حذف")

# ==========================================
# پاسخ با "⏳" و ادیت
# ==========================================

async def reply_with_progress(message, prompt):
    wait_msg = None
    try:
        wait_msg = await message.reply("⏳ در حال فکر کردن...")
    except Exception:
        log.exception("خطا در ارسال پیام انتظار")

    answer = await ask_ai(prompt)
    final_text = answer if answer else "⚠️ الان نتونستم جواب بدم، یه بار دیگه امتحان کن."

    if wait_msg is not None:
        try:
            edit_fn = getattr(wait_msg, "edit", None)
            if callable(edit_fn):
                await edit_fn(final_text)
                return
        except Exception:
            log.warning("ادیت پیام ناموفق - حذف و ارسال مجدد")

        try:
            await wait_msg.delete()
        except Exception:
            pass

    await message.reply(final_text)

# ==========================================
# ضد اسپم
# ==========================================

last_msg = {}

def is_limited(key):
    now = time.monotonic()
    if now - last_msg.get(key, 0) < COOLDOWN:
        return True
    last_msg[key] = now
    return False

# ==========================================
# اتصال به ربات
# ==========================================

bot = Robot(
    token=BOT_TOKEN,
    web_hook=None,
    timeout=30,
    safeSendMode=True,
    max_cache_size=2000,
    max_msg_age=60,
    retries=3,
    retry_delay=1,
)

# ==========================================
# هندلر پیام‌ها
# ==========================================

@bot.on_message()
async def handler(client: Robot, message: Message):
    try:
        chat_id = str(getattr(message, "chat_id", "") or "").strip()
        sender_id = str(getattr(message, "sender_id", "") or "").strip()
        text = str(getattr(message, "text", "") or "").strip()
        is_group = getattr(message, "is_group", False)

        if not chat_id:
            return

        # ----------------------------------------
        # پیام خصوصی
        # ----------------------------------------
        if not is_group:
            kind = detect_special(text)
            if kind:
                await message.reply(answer_special(kind))
                return
            await message.reply(
                f"سلام 🌍 من {BOT_NAME} هستم.\n"
                "منو به گروه اضافه کن و مالک ربات /start بفرسته."
            )
            return

        is_owner = sender_id in OWNER_IDS

        # ----------------------------------------
        # دستورات مالک
        # ----------------------------------------
        if text == "/start":
            if not is_owner:
                await message.reply("⛔ فقط مالک ربات میتونه این دستور رو بزنه.")
                return
            active_groups.add(chat_id)
            save_groups()
            await message.reply(
                f"✅ {BOT_NAME} فعال شد!\n\n"
                f"🎯 کارهام:\n"
                f"• حذف فوری لینک، آیدی و منشن\n"
                f"• پاسخ به سوالات با هوش مصنوعی (با +)\n"
                f"• فیلتر کلمات نامناسب\n\n"
                f"مثال: +سلام خودت رو معرفی کن"
            )
            return

        if text == "/stop":
            if not is_owner:
                await message.reply("⛔ فقط مالک ربات میتونه این دستور رو بزنه.")
                return
            active_groups.discard(chat_id)
            save_groups()
            await message.reply("🔕 ربات غیرفعال شد.")
            return

        if text == "/status":
            s = "فعال ✅" if chat_id in active_groups else "غیرفعال ❌"
            await message.reply(f"وضعیت {BOT_NAME}: {s}")
            return

        # ----------------------------------------
        # 🔥 فیلتر فوری
        # ----------------------------------------
        if not is_owner and is_bad(text):
            fire_delete(message)
            log.info(
                "✓ حذف فوری | گروه=%s | فرستنده=%s | پیام=%r",
                chat_id, sender_id, text[:80],
            )
            return

        # ----------------------------------------
        # فقط گروه‌های فعال
        # ----------------------------------------
        if chat_id not in active_groups:
            return

        if not text:
            return

        # ----------------------------------------
        # سوالات خاص (فوری)
        # ----------------------------------------
        kind = detect_special(text)
        if kind:
            await message.reply(answer_special(kind))
            log.info("پاسخ خاص | نوع=%s | گروه=%s", kind, chat_id)
            return

        # ----------------------------------------
        # فقط پیام‌های + به AI می‌رن
        # ----------------------------------------
        if not text.startswith(AI_PREFIX):
            return

        prompt = text[1:].strip()
        if not prompt:
            await message.reply("بعد از + سوالت رو بنویس.")
            return

        key = f"{chat_id}:{sender_id}"
        if is_limited(key):
            log.info("cooldown | گروه=%s | فرستنده=%s", chat_id, sender_id)
            return

        # ----------------------------------------
        # درخواست AI
        # ----------------------------------------
        log.info("درخواست AI | گروه=%s | سوال=%r", chat_id, prompt[:80])
        await reply_with_progress(message, prompt)
        log.info("✓ پردازش AI تمام شد | گروه=%s", chat_id)

    except Exception:
        log.exception("خطا در هندلر پیام")

# ==========================================
# اجرا
# ==========================================

if __name__ == "__main__":
    print("""
    ╔══════════════════════════════════════╗
    ║   ⚡ WORLD WAR — RUBIKA BOT ⚡       ║
    ║   نگهبان گروه شما                    ║
    ╚══════════════════════════════════════╝
    """)
    log.info("ربات %s در حال شروع...", BOT_NAME)
    log.info("گروه‌های فعال: %s", len(active_groups))
    log.info("پیشوند AI: '%s' | مالک: %s | آیدی: %s",
             AI_PREFIX, OWNER_NAME, OWNER_ID)
    log.info("سرویس AI: GapGPT | مدل: %s | endpoint: %s", AI_MODEL, AI_URL)
    log.info("SSL verify: غیرفعال (برای سازگاری با سرورهای ایرانی)")
    try:
        bot.run()
    except KeyboardInterrupt:
        log.info("ربات متوقف شد.")
    except Exception:
        log.exception("خطا در شروع ربات")
        raise