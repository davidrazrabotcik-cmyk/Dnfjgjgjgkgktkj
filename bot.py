#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Telegram Bot - Video Continuation System v8.0
With Mirror System, Custom Buttons, Welcome Messages, Transitions, Telegram Stars
"""

import asyncio
import aiosqlite
import os
import logging
import json
import aiohttp
import random
import string
from datetime import datetime, timedelta
from typing import Optional, List, Dict, Set
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton, ReplyKeyboardMarkup, KeyboardButton, LabeledPrice
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.memory import MemoryStorage

# ==================== CONFIG ====================
BOT_TOKEN = "8642026317:AAGMYhwtSN0Dj3hw4NXXFzZxSz5Fd8LqqDw"
ADMIN_ID = 7694543415
CHANNEL_LINK = "https://t.me/DexterLogovo"
CHAT_LINK = "https://t.me/LogovoDexter"

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(SCRIPT_DIR, "data")
os.makedirs(DATA_DIR, exist_ok=True)

# CryptoBot & xRocket
CRYPTOBOT_TOKEN = "542623:AAf95ocgC2wO4v3FjMrxe87tSlMyv3aHwXo"
XROCKET_TOKEN = "122260706d62cd4a923ce215f"

# Main bot info
MAIN_BOT_USERNAME = "DexterProdaBot"
MAIN_BOT_LINK = f"https://t.me/{MAIN_BOT_USERNAME}"

# Limits
DEFAULT_MIRROR_LIMIT = 5
REFERRALS_FOR_BONUS = 100
BONUS_MIRRARS = 10

# Database paths
USERS_DB = os.path.join(DATA_DIR, "users.db")
VIDEOS_DB = os.path.join(DATA_DIR, "videos.db")
SUPPORT_DB = os.path.join(DATA_DIR, "support.db")
DONATIONS_DB = os.path.join(DATA_DIR, "donations.db")
MIRRORS_DB = os.path.join(DATA_DIR, "mirrors.db")
REFERRALS_DB = os.path.join(DATA_DIR, "referrals.db")

CURRENCY_RATES = {"USDT": 1.0, "USDC": 1.0, "TON": 3.5, "TONCOIN": 3.5, "BTC": 95000, "ETH": 2500, "BNB": 600, "TRX": 0.25, "SOL": 150, "LTC": 90}
RUB_RATE = 95
DONATION_CURRENCIES = {"USDT": "💎 USDT", "USDC": "💵 USDC", "TON": "🚀 TON", "BTC": "₿ BTC", "ETH": "Ξ ETH", "BNB": "💎 BNB", "TRX": "⚡ TRX", "SOL": "☀️ SOL", "LTC": "🪙 LTC"}

# Logging
LOG_FILE = os.path.join(DATA_DIR, "bot.log")
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[logging.FileHandler(LOG_FILE, encoding='utf-8'), logging.StreamHandler()])
logger = logging.getLogger(__name__)

# Running mirror bots storage
running_mirrors: Dict[str, Dispatcher] = {}
mirror_bots: Dict[str, Bot] = {}  # Store bot instances for broadcasting

# Main bot instance for mirrors to communicate
main_bot_instance: Bot = None

# Mirror number counter
mirror_counter = 0

# ==================== DATABASE ====================
async def init_databases():
    os.makedirs(DATA_DIR, exist_ok=True)
    
    async with aiosqlite.connect(USERS_DB) as db:
        await db.execute('''CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT, telegram_id INTEGER UNIQUE NOT NULL,
            username TEXT, first_name TEXT, last_name TEXT, is_subscribed BOOLEAN DEFAULT 0,
            referred_by INTEGER, captcha_verified BOOLEAN DEFAULT 0, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)''')
        await db.commit()
    
    async with aiosqlite.connect(VIDEOS_DB) as db:
        await db.execute('''CREATE TABLE IF NOT EXISTS videos (
            id INTEGER PRIMARY KEY AUTOINCREMENT, file_id TEXT NOT NULL, file_unique_id TEXT,
            title TEXT, views INTEGER DEFAULT 0, likes INTEGER DEFAULT 0, dislikes INTEGER DEFAULT 0,
            published_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)''')
        await db.execute('''CREATE TABLE IF NOT EXISTS reactions (
            id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, video_id INTEGER, reaction TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP, UNIQUE(user_id, video_id))''')
        await db.commit()
    
    async with aiosqlite.connect(SUPPORT_DB) as db:
        await db.execute('''CREATE TABLE IF NOT EXISTS tickets (
            id INTEGER PRIMARY KEY AUTOINCREMENT, telegram_id INTEGER, username TEXT, message TEXT,
            status TEXT DEFAULT 'open', mirror_bot_username TEXT, admin_msg_id INTEGER, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)''')
        await db.execute('''CREATE TABLE IF NOT EXISTS replies (
            id INTEGER PRIMARY KEY AUTOINCREMENT, ticket_id INTEGER, from_admin BOOLEAN DEFAULT 0,
            message TEXT, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)''')
        await db.commit()
    
    async with aiosqlite.connect(DONATIONS_DB) as db:
        await db.execute('''CREATE TABLE IF NOT EXISTS donations (
            id INTEGER PRIMARY KEY AUTOINCREMENT, telegram_id INTEGER NOT NULL, username TEXT,
            first_name TEXT, amount REAL NOT NULL, currency TEXT NOT NULL, amount_usd REAL DEFAULT 0,
            amount_rub REAL DEFAULT 0, payment_method TEXT NOT NULL, invoice_id TEXT NOT NULL,
            status TEXT DEFAULT 'pending', created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            paid_at TIMESTAMP, expires_at TIMESTAMP, warned BOOLEAN DEFAULT 0)''')
        await db.commit()
    
    async with aiosqlite.connect(MIRRORS_DB) as db:
        await db.execute('''CREATE TABLE IF NOT EXISTS mirrors (
            id INTEGER PRIMARY KEY AUTOINCREMENT, mirror_number INTEGER, owner_id INTEGER NOT NULL, owner_username TEXT,
            bot_token TEXT NOT NULL, bot_username TEXT, bot_name TEXT, parent_mirror_id INTEGER,
            is_active BOOLEAN DEFAULT 1, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            welcome_text TEXT, custom_buttons TEXT)''')
        await db.commit()
    
    async with aiosqlite.connect(REFERRALS_DB) as db:
        await db.execute('''CREATE TABLE IF NOT EXISTS referrals (
            id INTEGER PRIMARY KEY AUTOINCREMENT, referrer_id INTEGER NOT NULL, referral_id INTEGER NOT NULL,
            captcha_completed BOOLEAN DEFAULT 0, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(referral_id))''')
        await db.execute('''CREATE TABLE IF NOT EXISTS captcha (
            id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL, code TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)''')
        await db.commit()
    
    # Get highest mirror number
    global mirror_counter
    async with aiosqlite.connect(MIRRORS_DB) as db:
        async with db.execute('SELECT MAX(mirror_number) FROM mirrors') as cursor:
            row = await cursor.fetchone()
            mirror_counter = row[0] if row[0] else 0
    
    logger.info("✅ Базы данных инициализированы")

# ==================== DB FUNCTIONS ====================
async def add_user(telegram_id: int, username: str = None, first_name: str = None, last_name: str = None, referred_by: int = None):
    async with aiosqlite.connect(USERS_DB) as db:
        await db.execute('''INSERT INTO users (telegram_id, username, first_name, last_name, referred_by)
            VALUES (?, ?, ?, ?, ?) ON CONFLICT(telegram_id) DO UPDATE SET username=excluded.username, first_name=excluded.first_name''',
            (telegram_id, username, first_name, last_name, referred_by))
        await db.commit()

async def get_user(telegram_id: int) -> Optional[dict]:
    async with aiosqlite.connect(USERS_DB) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute('SELECT * FROM users WHERE telegram_id = ?', (telegram_id,)) as cursor:
            row = await cursor.fetchone()
            return dict(row) if row else None

async def get_subscribed_users() -> List[int]:
    async with aiosqlite.connect(USERS_DB) as db:
        async with db.execute('SELECT telegram_id FROM users WHERE is_subscribed = 1') as cursor:
            return [row[0] for row in await cursor.fetchall()]

async def set_subscribed(telegram_id: int, status: bool):
    async with aiosqlite.connect(USERS_DB) as db:
        await db.execute('UPDATE users SET is_subscribed = ? WHERE telegram_id = ?', (status, telegram_id))
        await db.commit()

async def verify_captcha(user_id: int):
    async with aiosqlite.connect(USERS_DB) as db:
        await db.execute('UPDATE users SET captcha_verified = 1 WHERE telegram_id = ?', (user_id,))
        await db.commit()

# Videos
async def add_video(file_id: str, file_unique_id: str, title: str = None) -> int:
    async with aiosqlite.connect(VIDEOS_DB) as db:
        cursor = await db.execute('INSERT INTO videos (file_id, file_unique_id, title) VALUES (?, ?, ?)', (file_id, file_unique_id, title))
        await db.commit()
        return cursor.lastrowid

async def get_videos() -> List[dict]:
    async with aiosqlite.connect(VIDEOS_DB) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute('SELECT * FROM videos ORDER BY published_at DESC') as cursor:
            return [dict(row) for row in await cursor.fetchall()]

async def get_video(video_id: int) -> Optional[dict]:
    async with aiosqlite.connect(VIDEOS_DB) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute('SELECT * FROM videos WHERE id = ?', (video_id,)) as cursor:
            row = await cursor.fetchone()
            return dict(row) if row else None

async def increment_views(video_id: int):
    async with aiosqlite.connect(VIDEOS_DB) as db:
        await db.execute('UPDATE videos SET views = views + 1 WHERE id = ?', (video_id,))
        await db.commit()

async def add_reaction(user_id: int, video_id: int, reaction: str):
    async with aiosqlite.connect(VIDEOS_DB) as db:
        async with db.execute('SELECT reaction FROM reactions WHERE user_id = ? AND video_id = ?', (user_id, video_id)) as cursor:
            existing = await cursor.fetchone()
        if existing:
            if existing[0] == reaction:
                await db.execute('DELETE FROM reactions WHERE user_id = ? AND video_id = ?', (user_id, video_id))
                await db.execute(f'UPDATE videos SET {reaction}s = {reaction}s - 1 WHERE id = ?', (video_id,))
            else:
                old = existing[0]
                await db.execute('UPDATE reactions SET reaction = ? WHERE user_id = ? AND video_id = ?', (reaction, user_id, video_id))
                await db.execute(f'UPDATE videos SET {old}s = {old}s - 1, {reaction}s = {reaction}s + 1 WHERE id = ?', (video_id,))
        else:
            await db.execute('INSERT INTO reactions (user_id, video_id, reaction) VALUES (?, ?, ?)', (user_id, video_id, reaction))
            await db.execute(f'UPDATE videos SET {reaction}s = {reaction}s + 1 WHERE id = ?', (video_id,))
        await db.commit()

async def get_user_reaction(user_id: int, video_id: int) -> Optional[str]:
    async with aiosqlite.connect(VIDEOS_DB) as db:
        async with db.execute('SELECT reaction FROM reactions WHERE user_id = ? AND video_id = ?', (user_id, video_id)) as cursor:
            r = await cursor.fetchone()
            return r[0] if r else None

async def update_video_stats(video_id: int, field: str, amount: int):
    async with aiosqlite.connect(VIDEOS_DB) as db:
        await db.execute(f'UPDATE videos SET {field} = {field} + ? WHERE id = ?', (amount, video_id))
        await db.commit()

async def delete_video(video_id: int) -> bool:
    async with aiosqlite.connect(VIDEOS_DB) as db:
        await db.execute('DELETE FROM reactions WHERE video_id = ?', (video_id,))
        result = await db.execute('DELETE FROM videos WHERE id = ?', (video_id,))
        await db.commit()
        return result.rowcount > 0

# Support
async def create_ticket(telegram_id: int, username: str, message: str, mirror_bot_username: str = None) -> int:
    async with aiosqlite.connect(SUPPORT_DB) as db:
        cursor = await db.execute('INSERT INTO tickets (telegram_id, username, message, mirror_bot_username) VALUES (?, ?, ?, ?)', 
            (telegram_id, username, message, mirror_bot_username))
        await db.commit()
        return cursor.lastrowid

async def get_open_tickets() -> List[dict]:
    async with aiosqlite.connect(SUPPORT_DB) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT * FROM tickets WHERE status = 'open' ORDER BY created_at DESC") as cursor:
            return [dict(row) for row in await cursor.fetchall()]

async def get_ticket(ticket_id: int) -> Optional[dict]:
    async with aiosqlite.connect(SUPPORT_DB) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute('SELECT * FROM tickets WHERE id = ?', (ticket_id,)) as cursor:
            row = await cursor.fetchone()
            return dict(row) if row else None

async def add_ticket_reply(ticket_id: int, message: str, from_admin: bool = True):
    async with aiosqlite.connect(SUPPORT_DB) as db:
        await db.execute('INSERT INTO replies (ticket_id, message, from_admin) VALUES (?, ?, ?)', (ticket_id, message, from_admin))
        if from_admin:
            await db.execute("UPDATE tickets SET status = 'answered' WHERE id = ?", (ticket_id,))
        await db.commit()

async def close_ticket_db(ticket_id: int):
    async with aiosqlite.connect(SUPPORT_DB) as db:
        await db.execute("UPDATE tickets SET status = 'closed' WHERE id = ?", (ticket_id,))
        await db.commit()

# Donations
async def create_donation(telegram_id: int, username: str, first_name: str, amount: float, currency: str, payment_method: str, invoice_id: str) -> int:
    amount_usd = amount * CURRENCY_RATES.get(currency, 1)
    amount_rub = amount_usd * RUB_RATE
    expires = (datetime.now() + timedelta(hours=1)).isoformat()
    async with aiosqlite.connect(DONATIONS_DB) as db:
        cursor = await db.execute('''INSERT INTO donations (telegram_id, username, first_name, amount, currency, amount_usd, amount_rub, payment_method, invoice_id, expires_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)''', (telegram_id, username, first_name, amount, currency, amount_usd, amount_rub, payment_method, invoice_id, expires))
        await db.commit()
        return cursor.lastrowid

async def create_stars_donation(telegram_id: int, username: str, first_name: str, amount: int) -> int:
    """Create donation record for Telegram Stars"""
    async with aiosqlite.connect(DONATIONS_DB) as db:
        cursor = await db.execute('''INSERT INTO donations (telegram_id, username, first_name, amount, currency, amount_usd, amount_rub, payment_method, invoice_id, status)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)''', (telegram_id, username, first_name, amount, 'XTR', amount, amount, 'stars', f'stars_{telegram_id}_{datetime.now().timestamp()}', 'pending'))
        await db.commit()
        return cursor.lastrowid

async def update_donation_status(invoice_id: str, status: str):
    async with aiosqlite.connect(DONATIONS_DB) as db:
        if status == 'paid':
            await db.execute('UPDATE donations SET status = ?, paid_at = CURRENT_TIMESTAMP WHERE invoice_id = ?', (status, invoice_id))
        else:
            await db.execute('UPDATE donations SET status = ? WHERE invoice_id = ?', (status, invoice_id))
        await db.commit()

async def get_donation_by_invoice(invoice_id: str) -> Optional[dict]:
    async with aiosqlite.connect(DONATIONS_DB) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute('SELECT * FROM donations WHERE invoice_id = ?', (invoice_id,)) as cursor:
            row = await cursor.fetchone()
            return dict(row) if row else None

async def get_pending_donations() -> List[dict]:
    async with aiosqlite.connect(DONATIONS_DB) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT * FROM donations WHERE status = 'pending'") as cursor:
            return [dict(row) for row in await cursor.fetchall()]

async def get_top_donors(days: int = 7, limit: int = 10) -> List[dict]:
    async with aiosqlite.connect(DONATIONS_DB) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute('''SELECT telegram_id, username, first_name, COALESCE(SUM(amount_usd),0) as total_usd, COALESCE(SUM(amount_rub),0) as total_rub
            FROM donations WHERE status = 'paid' AND telegram_id != ? AND paid_at >= datetime('now', ?)
            GROUP BY telegram_id ORDER BY total_usd DESC LIMIT ?''', (ADMIN_ID, f'-{days} days', limit)) as cursor:
            return [dict(row) for row in await cursor.fetchall()]

async def get_donation_stats() -> dict:
    async with aiosqlite.connect(DONATIONS_DB) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT COUNT(*) as count, COALESCE(SUM(amount_usd),0) as total_usd FROM donations WHERE status = 'paid'") as cursor:
            row = await cursor.fetchone()
            return {"count": row['count'] or 0, "total_usd": row['total_usd'] or 0.0}

# Mirrors
async def add_mirror(owner_id: int, owner_username: str, bot_token: str, bot_username: str = None, bot_name: str = None, parent_id: int = None, mirror_number: int = 0) -> int:
    async with aiosqlite.connect(MIRRORS_DB) as db:
        try:
            cursor = await db.execute('INSERT INTO mirrors (mirror_number, owner_id, owner_username, bot_token, bot_username, bot_name, parent_mirror_id) VALUES (?, ?, ?, ?, ?, ?, ?)',
                (mirror_number, owner_id, owner_username, bot_token, bot_username, bot_name, parent_id))
            await db.commit()
            return cursor.lastrowid
        except aiosqlite.IntegrityError:
            return -1

async def update_mirror_settings(mirror_id: int, welcome_text: str = None, custom_buttons: str = None):
    async with aiosqlite.connect(MIRRORS_DB) as db:
        if welcome_text is not None:
            await db.execute('UPDATE mirrors SET welcome_text = ? WHERE id = ?', (welcome_text, mirror_id))
        if custom_buttons is not None:
            await db.execute('UPDATE mirrors SET custom_buttons = ? WHERE id = ?', (custom_buttons, mirror_id))
        await db.commit()

async def get_mirrors_by_owner(owner_id: int) -> List[dict]:
    async with aiosqlite.connect(MIRRORS_DB) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute('SELECT * FROM mirrors WHERE owner_id = ? ORDER BY created_at DESC', (owner_id,)) as cursor:
            return [dict(row) for row in await cursor.fetchall()]

async def get_mirror(mirror_id: int) -> Optional[dict]:
    async with aiosqlite.connect(MIRRORS_DB) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute('SELECT * FROM mirrors WHERE id = ?', (mirror_id,)) as cursor:
            row = await cursor.fetchone()
            return dict(row) if row else None

async def get_mirror_by_token(token: str) -> Optional[dict]:
    async with aiosqlite.connect(MIRRORS_DB) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute('SELECT * FROM mirrors WHERE bot_token = ?', (token,)) as cursor:
            row = await cursor.fetchone()
            return dict(row) if row else None

async def get_all_mirrors() -> List[dict]:
    async with aiosqlite.connect(MIRRORS_DB) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute('SELECT * FROM mirrors ORDER BY created_at DESC') as cursor:
            return [dict(row) for row in await cursor.fetchall()]

async def get_active_mirrors() -> List[dict]:
    async with aiosqlite.connect(MIRRORS_DB) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute('SELECT * FROM mirrors WHERE is_active = 1') as cursor:
            return [dict(row) for row in await cursor.fetchall()]

async def toggle_mirror(mirror_id: int, active: bool):
    async with aiosqlite.connect(MIRRORS_DB) as db:
        await db.execute('UPDATE mirrors SET is_active = ? WHERE id = ?', (active, mirror_id))
        await db.commit()

async def delete_mirror(mirror_id: int) -> bool:
    async with aiosqlite.connect(MIRRORS_DB) as db:
        result = await db.execute('DELETE FROM mirrors WHERE id = ?', (mirror_id,))
        await db.commit()
        return result.rowcount > 0

async def count_mirrors(owner_id: int) -> int:
    async with aiosqlite.connect(MIRRORS_DB) as db:
        async with db.execute('SELECT COUNT(*) FROM mirrors WHERE owner_id = ?', (owner_id,)) as cursor:
            return (await cursor.fetchone())[0]

async def get_random_active_mirror() -> Optional[dict]:
    """Get a random active mirror for transition"""
    mirrors = await get_active_mirrors()
    if mirrors:
        return random.choice(mirrors)
    return None

# Referrals
async def add_referral(referrer_id: int, referral_id: int) -> bool:
    async with aiosqlite.connect(REFERRALS_DB) as db:
        try:
            await db.execute('INSERT INTO referrals (referrer_id, referral_id) VALUES (?, ?)', (referrer_id, referral_id))
            await db.commit()
            return True
        except:
            return False

async def count_referrals(referrer_id: int) -> int:
    async with aiosqlite.connect(REFERRALS_DB) as db:
        async with db.execute('SELECT COUNT(*) FROM referrals WHERE referrer_id = ? AND captcha_completed = 1', (referrer_id,)) as cursor:
            return (await cursor.fetchone())[0]

async def complete_captcha_referral(referral_id: int):
    async with aiosqlite.connect(REFERRALS_DB) as db:
        await db.execute('UPDATE referrals SET captcha_completed = 1 WHERE referral_id = ?', (referral_id,))
        await db.commit()

async def get_referrer(referral_id: int) -> Optional[int]:
    async with aiosqlite.connect(REFERRALS_DB) as db:
        async with db.execute('SELECT referrer_id FROM referrals WHERE referral_id = ?', (referral_id,)) as cursor:
            row = await cursor.fetchone()
            return row[0] if row else None

async def create_captcha(user_id: int, code: str):
    async with aiosqlite.connect(REFERRALS_DB) as db:
        await db.execute('INSERT INTO captcha (user_id, code) VALUES (?, ?)', (user_id, code))
        await db.commit()

async def get_captcha(user_id: int) -> Optional[str]:
    async with aiosqlite.connect(REFERRALS_DB) as db:
        async with db.execute("SELECT code FROM captcha WHERE user_id = ? AND created_at > datetime('now', '-5 minutes')", (user_id,)) as cursor:
            row = await cursor.fetchone()
            return row[0] if row else None

async def delete_captcha(user_id: int):
    async with aiosqlite.connect(REFERRALS_DB) as db:
        await db.execute('DELETE FROM captcha WHERE user_id = ?', (user_id,))
        await db.commit()

async def get_mirror_limit(user_id: int) -> int:
    base_limit = DEFAULT_MIRROR_LIMIT
    ref_count = await count_referrals(user_id)
    bonus_slots = (ref_count // REFERRALS_FOR_BONUS) * BONUS_MIRRARS
    return base_limit + bonus_slots

# Payment APIs
async def create_cryptobot_invoice(amount: float, asset: str, desc: str) -> Optional[dict]:
    try:
        async with aiohttp.ClientSession() as session:
            async with session.post('https://pay.crypt.bot/api/createInvoice',
                headers={'Crypto-Pay-API-Token': CRYPTOBOT_TOKEN},
                json={'asset': asset, 'amount': str(amount), 'description': desc, 'allow_comments': False, 'allow_anonymous': True}) as r:
                if r.status == 200:
                    result = await r.json()
                    if result.get('ok'): return result['result']
    except Exception as e: logger.error(f"CryptoBot error: {e}")
    return None

async def check_cryptobot_invoice(invoice_id: int) -> Optional[dict]:
    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(f'https://pay.crypt.bot/api/getInvoices?invoice_ids={invoice_id}',
                headers={'Crypto-Pay-API-Token': CRYPTOBOT_TOKEN}) as r:
                if r.status == 200:
                    result = await r.json()
                    if result.get('ok') and result['result']['items']: return result['result']['items'][0]
    except: pass
    return None

async def create_xrocket_invoice(amount: float, currency: str, desc: str) -> Optional[dict]:
    try:
        async with aiohttp.ClientSession() as session:
            async with session.post('https://pay.xrocket.tg/tg-invoices',
                headers={'Rocket-Pay-Key': XROCKET_TOKEN, 'Content-Type': 'application/json'},
                json={'currency': 'TONCOIN' if currency == 'TON' else currency, 'amount': amount, 'description': desc}) as r:
                if r.status in [200, 201]:
                    result = await r.json()
                    if result.get('success'): return result['data']
    except Exception as e: logger.error(f"xRocket error: {e}")
    return None

async def check_xrocket_invoice(invoice_id: str) -> Optional[dict]:
    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(f'https://pay.xrocket.tg/tg-invoices/{invoice_id}',
                headers={'Rocket-Pay-Key': XROCKET_TOKEN}) as r:
                if r.status == 200:
                    result = await r.json()
                    if result.get('success'): return result['data']
    except: pass
    return None

async def verify_bot_token(token: str) -> Optional[dict]:
    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(f'https://api.telegram.org/bot{token}/getMe') as r:
                if r.status == 200:
                    result = await r.json()
                    if result.get('ok'):
                        bot = result['result']
                        return {'id': bot['id'], 'username': bot.get('username'), 'first_name': bot.get('first_name')}
    except: pass
    return None

async def set_bot_description(token: str, description: str):
    """Set bot description via API"""
    try:
        async with aiohttp.ClientSession() as session:
            async with session.post(f'https://api.telegram.org/bot{token}/setMyDescription',
                json={'description': description}) as r:
                return r.status == 200
    except:
        return False

# Invoice tracking
async def track_invoices(main_bot: Bot):
    while True:
        try:
            for donation in await get_pending_donations():
                try:
                    invoice_id = donation['invoice_id']
                    method = donation['payment_method']
                    
                    # Skip stars donations
                    if method == 'stars':
                        continue
                    
                    if donation.get('expires_at'):
                        expires = datetime.fromisoformat(donation['expires_at'])
                        if datetime.now() > expires:
                            await update_donation_status(invoice_id, 'expired')
                            continue
                    
                    invoice = await check_cryptobot_invoice(int(invoice_id)) if method == 'cryptobot' else await check_xrocket_invoice(invoice_id)
                    
                    if invoice and invoice.get('status') == 'paid':
                        await update_donation_status(invoice_id, 'paid')
                        try:
                            await main_bot.send_message(donation['telegram_id'],
                                f"🎉 <b>СПАСИБО ЗА ПОДДЕРЖКУ!</b>\n\n💎 {donation['amount']} {donation['currency']}\n💵 ≈ ${donation['amount_usd']:.2f}\n\n🏆 Ты в топе донаторов!", parse_mode="HTML")
                        except: pass
                except: pass
        except: pass
        await asyncio.sleep(30)

# ==================== STATES ====================
class States(StatesGroup):
    support = State()
    donate_amount = State()
    stars_amount = State()
    mirror_token = State()
    mirror_welcome = State()
    mirror_button_text = State()
    mirror_button_url = State()
    boost_id = State()
    broadcast = State()
    broadcast_photo = State()
    reply = State()
    captcha = State()

# ==================== KEYBOARDS ====================
def main_kb():
    return ReplyKeyboardMarkup(keyboard=[
        [KeyboardButton(text="👤 Профиль")], [KeyboardButton(text="🎬 Продолжения"), KeyboardButton(text="📩 Поддержка")],
        [KeyboardButton(text="📺 Наш канал"), KeyboardButton(text="ℹ️ Информация")],
        [KeyboardButton(text="🔔 Подписаться"), KeyboardButton(text="💎 Поддержать")],
        [KeyboardButton(text="🏆 Топ донаторов"), KeyboardButton(text="🪞 Мои зеркала")],
        [KeyboardButton(text="🔄 Переходник")]
    ], resize_keyboard=True)

def admin_kb():
    return ReplyKeyboardMarkup(keyboard=[
        [KeyboardButton(text="📤 Опубликовать видео")], [KeyboardButton(text="🗑 Удалить видео"), KeyboardButton(text="📋 Видео")],
        [KeyboardButton(text="📈 Накрутка")], [KeyboardButton(text="📢 Рассылка"), KeyboardButton(text="📢 Рассылка с фото")],
        [KeyboardButton(text="📩 Поддержка"), KeyboardButton(text="📊 Статистика")],
        [KeyboardButton(text="🪞 Все зеркала"), KeyboardButton(text="💰 Донаты")],
        [KeyboardButton(text="📥 Скачать БД"), KeyboardButton(text="👥 Пользователи")],
        [KeyboardButton(text="🔙 В меню")]
    ], resize_keyboard=True)

def back_kb(): return ReplyKeyboardMarkup(keyboard=[[KeyboardButton(text="🔙 Назад")]], resize_keyboard=True)

def support_kb(): return ReplyKeyboardMarkup(keyboard=[[KeyboardButton(text="✍️ Написать")], [KeyboardButton(text="🔙 Назад")]], resize_keyboard=True)

def mirrors_kb(mirrors: List[dict], limit: int, current: int):
    buttons = []
    for m in mirrors[:8]:
        status = "✅" if m['is_active'] else "❌"
        name = m.get('bot_username') or f"#{m['id']}"
        num = m.get('mirror_number', '?')
        buttons.append([InlineKeyboardButton(text=f"{status} @{name} (#{num})", callback_data=f"mir_{m['id']}")])
    if current < limit:
        buttons.append([InlineKeyboardButton(text="➕ Создать зеркало", callback_data="mir_add")])
    buttons.append([InlineKeyboardButton(text="👥 Рефералы", callback_data="mir_refs")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)

def mirror_actions_kb(m_id: int, active: bool):
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="❌ Выключить" if active else "✅ Включить", callback_data=f"mtog_{m_id}")],
        [InlineKeyboardButton(text="🗑 Удалить", callback_data=f"mdel_{m_id}")],
        [InlineKeyboardButton(text="⚙️ Настройки", callback_data=f"mset_{m_id}")],
        [InlineKeyboardButton(text="🔙 Назад", callback_data="mir_list")]
    ])

def mirror_settings_kb(m_id: int):
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✏️ Приветствие", callback_data=f"mwel_{m_id}")],
        [InlineKeyboardButton(text="🔘 Добавить кнопку", callback_data=f"mbtn_{m_id}")],
        [InlineKeyboardButton(text="🔙 Назад", callback_data=f"mir_{m_id}")]
    ])

def payment_kb(): return InlineKeyboardMarkup(inline_keyboard=[
    [InlineKeyboardButton(text="⭐ Telegram Stars", callback_data="pay_stars")],
    [InlineKeyboardButton(text="🤖 CryptoBot", callback_data="pay_cryptobot")],
    [InlineKeyboardButton(text="🚀 xRocket", callback_data="pay_xrocket")],
    [InlineKeyboardButton(text="❌ Отмена", callback_data="pay_cancel")]
])

def currency_kb():
    buttons = []
    items = list(DONATION_CURRENCIES.items())
    for i in range(0, len(items), 2):
        buttons.append([InlineKeyboardButton(text=n, callback_data=f"cur_{c}") for c, n in items[i:i+2]])
    buttons.append([InlineKeyboardButton(text="❌ Отмена", callback_data="donate_cancel")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)

def check_pay_kb(inv_id: str, method: str, url: str = ""):
    btns = []
    if url: btns.append([InlineKeyboardButton(text="💳 Оплатить", url=url)])
    btns.append([InlineKeyboardButton(text="✅ Я оплатил", callback_data=f"chk_{method}_{inv_id}")])
    btns.append([InlineKeyboardButton(text="❌ Отмена", callback_data="donate_cancel")])
    return InlineKeyboardMarkup(inline_keyboard=btns)

async def videos_kb():
    buttons = []
    for v in await get_videos():
        buttons.append([InlineKeyboardButton(text=f"🆔{v['id']} | 👁{v['views']} | 👍{v['likes']} 👎{v['dislikes']}", callback_data=f"vid_{v['id']}")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)

def video_actions_kb(vid: int, react: str = None):
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=f"{'👍✅' if react == 'like' else '👍'}", callback_data=f"like_{vid}"),
         InlineKeyboardButton(text=f"{'👎✅' if react == 'dislike' else '👎'}", callback_data=f"dis_{vid}")]
    ])

def boost_kb(vid: int):
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="➕ Просмотры", callback_data=f"bst_views_add_{vid}"),
         InlineKeyboardButton(text="➖ Просмотры", callback_data=f"bst_views_sub_{vid}")],
        [InlineKeyboardButton(text="➕ Лайки", callback_data=f"bst_likes_add_{vid}"),
         InlineKeyboardButton(text="➖ Лайки", callback_data=f"bst_likes_sub_{vid}")]
    ])

# ==================== HANDLERS SETUP ====================
def setup_handlers(dp: Dispatcher, bot_instance: Bot, is_main_bot: bool = True, owner_id: int = None, mirror_info: dict = None):
    """Setup all handlers. For mirrors, mirror_info contains mirror data."""
    
    @dp.message(Command("start"))
    async def cmd_start(message: types.Message, state: FSMContext):
        args = message.text.split()[1] if len(message.text.split()) > 1 else None
        user = message.from_user
        
        # Check for referral
        if args and args.startswith("ref_"):
            try:
                referrer_id = int(args[4:])
                if referrer_id != user.id:
                    if await add_referral(referrer_id, user.id):
                        captcha_code = ''.join(random.choices(string.ascii_uppercase + string.digits, k=5))
                        await create_captcha(user.id, captcha_code)
                        await state.update_data(referrer_id=referrer_id)
                        
                        await message.answer(
                            f"🔐 <b>Проверка безопасности</b>\n\n"
                            f"Ты перешёл по реферальной ссылке!\n"
                            f"Для подтверждения введи код: <code>{captcha_code}</code>\n\n"
                            f"⏰ У тебя 5 минут",
                            parse_mode="HTML"
                        )
                        await state.set_state(States.captcha)
                        return
            except: pass
        
        await add_user(user.id, user.username, user.first_name, user.last_name)
        await state.clear()
        
        # Mirror welcome message
        if not is_main_bot and mirror_info:
            mirror_num = mirror_info.get('mirror_number', '?')
            custom_welcome = mirror_info.get('welcome_text')
            
            if custom_welcome:
                # Replace placeholders
                welcome = custom_welcome.replace('%username%', user.first_name or user.username or 'друг')
                welcome = welcome.replace('%userid%', str(user.id))
                welcome = welcome.replace('%mirrornum%', str(mirror_num))
            else:
                welcome = (f"👋 <b>Привет, {user.first_name or 'друг'}!</b>\n\n"
                          f"🪞 <b>Это зеркало #{mirror_num}</b>\n\n"
                          f"🎬 <b>Бот продолжений видео</b>\n\n"
                          f"📌 Функции:\n"
                          f"• 👤 Профиль\n• 🎬 Видео\n• 📩 Поддержка\n"
                          f"• 💎 Донаты\n\n"
                          f"✨ Выбери действие!")
            
            # Add custom buttons if exists
            custom_buttons_str = mirror_info.get('custom_buttons')
            if custom_buttons_str:
                try:
                    custom_buttons = json.loads(custom_buttons_str)
                    kb_buttons = []
                    for btn in custom_buttons:
                        if btn.get('url'):
                            kb_buttons.append([InlineKeyboardButton(text=btn['text'], url=btn['url'])])
                    kb_buttons.append([InlineKeyboardButton(text=f"🤖 Основной бот @{MAIN_BOT_USERNAME}", url=MAIN_BOT_LINK)])
                    await message.answer(welcome, parse_mode="HTML", 
                        reply_markup=InlineKeyboardMarkup(inline_keyboard=kb_buttons))
                except:
                    await message.answer(welcome, parse_mode="HTML", reply_markup=main_kb())
            else:
                kb = InlineKeyboardMarkup(inline_keyboard=[
                    [InlineKeyboardButton(text=f"🤖 Основной бот @{MAIN_BOT_USERNAME}", url=MAIN_BOT_LINK)]
                ])
                await message.answer(welcome, parse_mode="HTML", reply_markup=kb)
        else:
            text = (f"👋 <b>Привет, {user.first_name or 'друг'}!</b>\n\n"
                    f"🎬 <b>Бот продолжений видео</b>\n\n"
                    f"📌 Функции:\n"
                    f"• 👤 Профиль\n• 🎬 Видео\n• 📩 Поддержка\n"
                    f"• 💎 Донаты\n• 🪞 Создай своё зеркало!\n\n"
                    f"✨ Выбери действие!")
            await message.answer(text, parse_mode="HTML", reply_markup=main_kb())
    
    @dp.message(States.captcha)
    async def process_captcha(message: types.Message, state: FSMContext):
        if message.text == "🔙 Назад":
            await state.clear()
            await message.answer("🏠 Меню", reply_markup=main_kb())
            return
        
        expected = await get_captcha(message.from_user.id)
        if expected and message.text.strip().upper() == expected:
            data = await state.get_data()
            referrer_id = data.get('referrer_id')
            
            await delete_captcha(message.from_user.id)
            await complete_captcha_referral(message.from_user.id)
            await verify_captcha(message.from_user.id)
            await add_user(message.from_user.id, message.from_user.username, message.from_user.first_name, message.from_user.last_name, referred_by=referrer_id)
            
            # Notify referrer
            try:
                count = await count_referrals(referrer_id)
                limit = await get_mirror_limit(referrer_id)
                await main_bot_instance.send_message(referrer_id,
                    f"🎉 <b>Новый реферал!</b>\n\n"
                    f"👤 @{message.from_user.username or message.from_user.id}\n"
                    f"📊 Всего рефералов: {count}\n"
                    f"🪞 Лимит зеркал: {limit}", parse_mode="HTML")
            except: pass
            
            await state.clear()
            await message.answer("✅ <b>Проверка пройдена!</b>\n\nДобро пожаловать!", parse_mode="HTML", reply_markup=main_kb())
        else:
            await message.answer("❌ Неверный код. Попробуй снова:")
    
    @dp.message(Command("admin"))
    async def cmd_admin(message: types.Message):
        # ONLY main admin can use /admin
        if message.from_user.id != ADMIN_ID:
            await message.answer("❌ <b>Доступ запрещён</b>\n\nЭта команда доступна только главному администратору.", parse_mode="HTML")
            return
        await message.answer("🔧 <b>Админ панель</b>\n\n👑 Главный администратор", parse_mode="HTML", reply_markup=admin_kb())
    
    # Mirror owner settings command
    @dp.message(Command("mirror"))
    async def cmd_mirror(message: types.Message):
        if is_main_bot:
            # On main bot, show list of user's mirrors
            await message.answer("🪞 <b>Управление зеркалами</b>", parse_mode="HTML")
            mirrors = await get_mirrors_by_owner(message.from_user.id)
            limit = await get_mirror_limit(message.from_user.id)
            await message.answer(f"🪞 <b>Мои зеркала</b> ({len(mirrors)}/{limit})", parse_mode="HTML", reply_markup=mirrors_kb(mirrors, limit, len(mirrors)))
        else:
            # On mirror, show mirror settings for owner
            if mirror_info and mirror_info['owner_id'] == message.from_user.id:
                await message.answer(f"⚙️ <b>Настройки зеркала #{mirror_info['mirror_number']}</b>", parse_mode="HTML", 
                    reply_markup=mirror_settings_kb(mirror_info['id']))
            else:
                await message.answer("❌ Ты не владелец этого зеркала")
    
    @dp.message(F.text == "👤 Профиль")
    async def show_profile(message: types.Message):
        user = message.from_user
        await add_user(user.id, user.username, user.first_name, user.last_name)
        db_user = await get_user(user.id)
        mirrors = await count_mirrors(user.id)
        limit = await get_mirror_limit(user.id)
        refs = await count_referrals(user.id)
        
        if db_user:
            created = datetime.fromisoformat(db_user['created_at']).strftime('%d.%m.%Y')
            sub = "✅" if db_user.get('is_subscribed') else "❌"
            text = (f"👤 <b>Профиль</b>\n\n"
                    f"🆔 ID: <code>{user.id}</code>\n"
                    f"👤 @{user.username or 'N/A'}\n"
                    f"📛 {user.first_name or 'N/A'}\n"
                    f"🔔 Подписка: {sub}\n"
                    f"🪞 Зеркала: {mirrors}/{limit}\n"
                    f"👥 Рефералов: {refs}\n"
                    f"📅 Регистрация: {created}")
        else:
            text = "❌ Профиль не найден"
        await message.answer(text, parse_mode="HTML")
    
    @dp.message(F.text == "📺 Наш канал")
    async def show_channel(message: types.Message):
        await message.answer("📢 <b>Наш канал</b>", parse_mode="HTML",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="📢 Перейти", url=CHANNEL_LINK)]]))
    
    @dp.message(F.text == "ℹ️ Информация")
    async def show_info(message: types.Message):
        await message.answer(f"ℹ️ <b>Информация</b>\n\n📢 Канал: {CHANNEL_LINK}\n💬 Чат: {CHAT_LINK}", parse_mode="HTML")
    
    @dp.message(F.text == "🔔 Подписаться")
    async def toggle_sub(message: types.Message):
        user = await get_user(message.from_user.id)
        if user and user.get('is_subscribed'):
            await set_subscribed(message.from_user.id, False)
            await message.answer("🔔 Уведомления отключены", parse_mode="HTML")
        else:
            await set_subscribed(message.from_user.id, True)
            await message.answer("🔔 Уведомления включены", parse_mode="HTML")
    
    @dp.message(F.text == "🎬 Продолжения")
    async def show_videos(message: types.Message):
        videos = await get_videos()
        if not videos:
            await message.answer("❌ Нет видео", parse_mode="HTML")
            return
        await message.answer(f"🎬 <b>Видео:</b> {len(videos)}", parse_mode="HTML", reply_markup=await videos_kb())
    
    @dp.callback_query(F.data.startswith("vid_"))
    async def view_video(callback: types.CallbackQuery):
        vid = int(callback.data.split("_")[1])
        video = await get_video(vid)
        if not video:
            await callback.answer("❌ Не найдено", show_alert=True)
            return
        await increment_views(vid)
        react = await get_user_reaction(callback.from_user.id, vid)
        
        # Try to send video by file_id
        try:
            await callback.message.answer_video(video['file_id'],
                caption=f"🎬 <b>#{vid}</b>\n\n👁 {video['views']+1} | 👍 {video['likes']} | 👎 {video['dislikes']}",
                parse_mode="HTML", reply_markup=video_actions_kb(vid, react))
        except Exception as e:
            logger.error(f"Video error: {e}")
            # Video not available on this bot - show message with link to main bot
            bot_info = await bot_instance.get_me()
            if bot_info.username != MAIN_BOT_USERNAME:
                await callback.message.answer(
                    f"⚠️ <b>Видео недоступно в зеркале</b>\n\n"
                    f"📺 Смотри видео в основном боте: @{MAIN_BOT_USERNAME}",
                    parse_mode="HTML")
            else:
                await callback.answer("❌ Ошибка загрузки видео", show_alert=True)
            return
        await callback.answer()
    
    @dp.callback_query(F.data.startswith("like_"))
    async def like_vid(callback: types.CallbackQuery):
        vid = int(callback.data.split("_")[1])
        await add_reaction(callback.from_user.id, vid, "like")
        react = await get_user_reaction(callback.from_user.id, vid)
        await callback.message.edit_reply_markup(reply_markup=video_actions_kb(vid, react))
        await callback.answer("👍 Лайк!")
    
    @dp.callback_query(F.data.startswith("dis_"))
    async def dis_vid(callback: types.CallbackQuery):
        vid = int(callback.data.split("_")[1])
        await add_reaction(callback.from_user.id, vid, "dislike")
        react = await get_user_reaction(callback.from_user.id, vid)
        await callback.message.edit_reply_markup(reply_markup=video_actions_kb(vid, react))
        await callback.answer("👎 Дизлайк!")
    
    @dp.message(F.text == "📩 Поддержка")
    async def support_menu(message: types.Message):
        await message.answer("📩 <b>Поддержка</b>", parse_mode="HTML", reply_markup=support_kb())
    
    @dp.message(F.text == "✍️ Написать")
    async def write_support(message: types.Message, state: FSMContext):
        await message.answer("✍️ Напиши сообщение:", reply_markup=back_kb())
        await state.set_state(States.support)
    
    @dp.message(States.support)
    async def proc_support(message: types.Message, state: FSMContext):
        if message.text == "🔙 Назад":
            await state.clear()
            await message.answer("🏠 Меню", reply_markup=main_kb())
            return
        
        # Get bot username for mirror identification
        bot_info = await bot_instance.get_me()
        mirror_name = bot_info.username if not is_main_bot else None
        
        tid = await create_ticket(message.from_user.id, message.from_user.username, message.text, mirror_name)
        await message.answer(f"✅ Отправлено! Тикет #{tid}", parse_mode="HTML", reply_markup=main_kb())
        
        # Notify main admin via main bot (works from mirrors too)
        try:
            notify_bot = main_bot_instance if main_bot_instance else bot_instance
            mirror_info_text = f"🪞 через @{mirror_name}" if mirror_name else ""
            msg = await notify_bot.send_message(ADMIN_ID, 
                f"🎫 Тикет #{tid}\n👤 @{message.from_user.username or message.from_user.id}\n📝 {message.text}\n{mirror_info_text}", 
                parse_mode="HTML")
            # Store message_id for reply handling
            async with aiosqlite.connect(SUPPORT_DB) as db:
                await db.execute('UPDATE tickets SET admin_msg_id = ? WHERE id = ?', (msg.message_id, tid))
                await db.commit()
        except Exception as e:
            logger.error(f"Failed to notify admin: {e}")
        await state.clear()
    
    # Reply handler for admin to answer tickets
    if is_main_bot:
        @dp.message(F.reply_to_message)
        async def handle_reply(message: types.Message):
            if message.from_user.id != ADMIN_ID:
                return
            
            # Find ticket by admin_msg_id
            replied_msg_id = message.reply_to_message.message_id
            async with aiosqlite.connect(SUPPORT_DB) as db:
                db.row_factory = aiosqlite.Row
                async with db.execute('SELECT * FROM tickets WHERE admin_msg_id = ?', (replied_msg_id,)) as cursor:
                    ticket = await cursor.fetchone()
            
            if ticket:
                ticket = dict(ticket)
                await add_ticket_reply(ticket['id'], message.text, from_admin=True)
                
                # Send reply to user
                try:
                    await bot_instance.send_message(ticket['telegram_id'], 
                        f"📩 <b>Ответ поддержки:</b>\n\n{message.text}", parse_mode="HTML")
                    await message.answer("✅ Ответ отправлен")
                except Exception as e:
                    await message.answer(f"❌ Ошибка: {e}")
    
    @dp.message(F.text == "💎 Поддержать")
    async def donate_menu(message: types.Message):
        await message.answer("💎 <b>Поддержать проект</b>\n\nВыбери способ:", parse_mode="HTML", reply_markup=payment_kb())
    
    @dp.callback_query(F.data == "pay_cancel")
    async def pay_cancel(callback: types.CallbackQuery, state: FSMContext):
        await state.clear()
        await callback.message.edit_text("❌ Отменено", parse_mode="HTML")
        await callback.answer()
    
    @dp.callback_query(F.data == "donate_cancel")
    async def donate_cancel(callback: types.CallbackQuery, state: FSMContext):
        await state.clear()
        await callback.message.delete()
        await callback.answer()
    
    @dp.callback_query(F.data.startswith("pay_"))
    async def sel_pay(callback: types.CallbackQuery, state: FSMContext):
        method = callback.data.split("_")[1]
        if method == "cancel":
            await state.clear()
            await callback.message.edit_text("❌ Отменено", parse_mode="HTML")
            return
        elif method == "stars":
            # Telegram Stars payment
            await callback.message.edit_text("⭐ <b>Telegram Stars</b>\n\nВведи количество звёзд:", parse_mode="HTML")
            await state.set_state(States.stars_amount)
            await callback.answer()
            return
        
        await state.update_data(pay_method=method)
        name = "CryptoBot" if method == "cryptobot" else "xRocket"
        await callback.message.edit_text(f"💳 <b>{name}</b>\n\nВыбери валюту:", parse_mode="HTML", reply_markup=currency_kb())
        await callback.answer()
    
    # Telegram Stars amount handler
    @dp.message(States.stars_amount)
    async def proc_stars_amount(message: types.Message, state: FSMContext):
        if message.text == "🔙 Назад":
            await state.clear()
            await message.answer("🏠 Меню", reply_markup=main_kb())
            return
        try:
            amount = int(message.text)
            if amount < 1:
                await message.answer("❌ Минимум 1 звезда")
                return
        except:
            await message.answer("❌ Введи целое число")
            return
        
        # Create invoice with Telegram Stars
        try:
            await message.answer_invoice(
                title=f"Поддержка проекта - {amount} ⭐",
                description=f"Спасибо за поддержку! Ты отправляешь {amount} звёзд.",
                payload=f"stars_{message.from_user.id}_{datetime.now().timestamp()}",
                currency="XTR",
                prices=[LabeledPrice(label=f"{amount} звёзд", amount=amount)],
                provider_token=""  # Empty for Telegram Stars
            )
            # Save pending donation
            await create_stars_donation(message.from_user.id, message.from_user.username, message.from_user.first_name, amount)
        except Exception as e:
            logger.error(f"Stars invoice error: {e}")
            await message.answer(f"❌ Ошибка создания счёта: {e}")
        await state.clear()
    
    # Successful payment handler for Telegram Stars
    @dp.message(F.successful_payment)
    async def successful_payment(message: types.Message):
        payment = message.successful_payment
        amount = payment.total_amount
        currency = payment.currency
        
        # Update donation status
        await update_donation_status(f'stars_{message.from_user.id}_{datetime.now().timestamp()}', 'paid')
        
        await message.answer(
            f"🎉 <b>СПАСИБО ЗА ПОДДЕРЖКУ!</b>\n\n"
            f"⭐ {amount} звёзд\n\n"
            f"🏆 Ты в топе донаторов!",
            parse_mode="HTML"
        )
        logger.info(f"Stars payment received: {amount} XTR from {message.from_user.id}")
    
    # Pre-checkout handler
    @dp.pre_checkout_query()
    async def pre_checkout(query: types.PreCheckoutQuery):
        await query.answer(ok=True)
    
    @dp.callback_query(F.data.startswith("cur_"))
    async def sel_cur(callback: types.CallbackQuery, state: FSMContext):
        cur = callback.data.split("_")[1]
        await state.update_data(cur=cur)
        await callback.message.edit_text(f"💰 <b>{DONATION_CURRENCIES.get(cur, cur)}</b>\n\nВведи сумму:", parse_mode="HTML")
        await state.set_state(States.donate_amount)
        await callback.answer()
    
    @dp.message(States.donate_amount)
    async def proc_donate(message: types.Message, state: FSMContext):
        if message.text == "🔙 Назад":
            await state.clear()
            await message.answer("🏠 Меню", reply_markup=main_kb())
            return
        try:
            amount = float(message.text.replace(',', '.'))
        except:
            await message.answer("❌ Введи число")
            return
        
        data = await state.get_data()
        cur = data.get('cur')
        method = data.get('pay_method')
        
        inv = await create_cryptobot_invoice(amount, cur, "Donation") if method == 'cryptobot' else await create_xrocket_invoice(amount, cur, "Donation")
        
        if inv:
            inv_id = str(inv.get('invoice_id' if method == 'cryptobot' else 'id'))
            pay_url = inv.get('bot_invoice_url', '') or inv.get('url', '')
            usd = amount * CURRENCY_RATES.get(cur, 1)
            await create_donation(message.from_user.id, message.from_user.username, message.from_user.first_name, amount, cur, method, inv_id)
            await message.answer(f"💎 <b>Счёт создан!</b>\n\n💰 {amount} {cur}\n💵 ≈ ${usd:.2f}\n🆔 <code>{inv_id}</code>", parse_mode="HTML", reply_markup=check_pay_kb(inv_id, method, pay_url))
        else:
            await message.answer("❌ Ошибка создания счёта")
        await state.clear()
    
    @dp.callback_query(F.data.startswith("chk_"))
    async def chk_pay(callback: types.CallbackQuery):
        parts = callback.data.split("_")
        method, inv_id = parts[1], parts[2]
        
        inv = await check_cryptobot_invoice(int(inv_id)) if method == 'cryptobot' else await check_xrocket_invoice(inv_id)
        
        if inv and inv.get('status') == 'paid':
            await update_donation_status(inv_id, 'paid')
            await callback.answer("✅ Оплата подтверждена!", show_alert=True)
            await callback.message.edit_text("✅ Оплачено!", parse_mode="HTML")
        else:
            await callback.answer("⏳ Ожидание оплаты...", show_alert=True)
    
    @dp.message(F.text == "🏆 Топ донаторов")
    async def show_top_donors(message: types.Message):
        donors = await get_top_donors()
        if not donors:
            await message.answer("🏆 <b>Топ донаторов пуст</b>", parse_mode="HTML")
            return
        
        text = "🏆 <b>Топ донаторов (7 дней)</b>\n\n"
        for i, d in enumerate(donors, 1):
            name = d['first_name'] or f"@{d['username']}" or str(d['telegram_id'])
            text += f"{i}. {name} - ${d['total_usd']:.2f}\n"
        await message.answer(text, parse_mode="HTML")
    
    # ==================== TRANSITION FOR ALL USERS ====================
    @dp.message(F.text == "🔄 Переходник")
    async def transition_button(message: types.Message):
        """Random mirror transition for all users"""
        random_mirror = await get_random_active_mirror()
        
        if not random_mirror:
            # No active mirrors, show main bot link
            await message.answer(
                "🔄 <b>Переходник</b>\n\n"
                "Нет активных зеркал.\n"
                f"Основной бот: @{MAIN_BOT_USERNAME}",
                parse_mode="HTML",
                reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                    [InlineKeyboardButton(text=f"🤖 Основной бот", url=MAIN_BOT_LINK)]
                ])
            )
            return
        
        mirror_username = random_mirror.get('bot_username')
        mirror_num = random_mirror.get('mirror_number', '?')
        
        await message.answer(
            f"🔄 <b>Переходник</b>\n\n"
            f"Тебя перенаправляет на зеркало #{mirror_num}\n\n"
            f"Нажми кнопку ниже:",
            parse_mode="HTML",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text=f"🪞 Перейти к @{mirror_username}", url=f"https://t.me/{mirror_username}")]
            ])
        )
    
    # ==================== MIRRORS FOR ALL ====================
    @dp.message(F.text == "🪞 Мои зеркала")
    async def my_mirrors(message: types.Message):
        mirrors = await get_mirrors_by_owner(message.from_user.id)
        limit = await get_mirror_limit(message.from_user.id)
        current = len(mirrors)
        refs = await count_referrals(message.from_user.id)
        
        text = (f"🪞 <b>Мои зеркала</b>\n\n"
                f"📊 Создано: {current}/{limit}\n"
                f"👥 Рефералов: {refs}\n"
                f"🎁 Бонус: {(refs // REFERRALS_FOR_BONUS) * BONUS_MIRRARS} доп. слотов\n\n"
                f"💡 Пригласи {REFERRALS_FOR_BONUS} друзей = +{BONUS_MIRRARS} зеркалов!")
        await message.answer(text, parse_mode="HTML", reply_markup=mirrors_kb(mirrors, limit, current))
    
    @dp.callback_query(F.data == "mir_list")
    async def mir_list(callback: types.CallbackQuery):
        mirrors = await get_mirrors_by_owner(callback.from_user.id)
        limit = await get_mirror_limit(callback.from_user.id)
        await callback.message.edit_text(f"🪞 <b>Мои зеркала</b> ({len(mirrors)}/{limit})", parse_mode="HTML", reply_markup=mirrors_kb(mirrors, limit, len(mirrors)))
        await callback.answer()
    
    @dp.callback_query(F.data.startswith("mir_") & ~F.data.in_(["mir_list", "mir_add", "mir_refs"]))
    async def mir_info(callback: types.CallbackQuery):
        mid = int(callback.data.split("_")[1])
        mirror = await get_mirror(mid)
        if not mirror or mirror['owner_id'] != callback.from_user.id:
            await callback.answer("❌ Не найдено", show_alert=True)
            return
        
        status = "✅ Активен" if mirror['is_active'] else "❌ Остановлен"
        created = datetime.fromisoformat(mirror['created_at']).strftime('%d.%m.%Y')
        num = mirror.get('mirror_number', '?')
        
        await callback.message.edit_text(
            f"🪞 <b>Зеркало #{num}</b>\n\n"
            f"🤖 @{mirror.get('bot_username') or 'N/A'}\n"
            f"📊 {status}\n"
            f"📅 {created}",
            parse_mode="HTML", reply_markup=mirror_actions_kb(mid, mirror['is_active'])
        )
        await callback.answer()
    
    @dp.callback_query(F.data == "mir_add")
    async def mir_add(callback: types.CallbackQuery, state: FSMContext):
        current = await count_mirrors(callback.from_user.id)
        limit = await get_mirror_limit(callback.from_user.id)
        
        if current >= limit:
            refs = await count_referrals(callback.from_user.id)
            needed = REFERRALS_FOR_BONUS - (refs % REFERRALS_FOR_BONUS)
            await callback.answer(f"❌ Лимит зеркалов! Пригласи ещё {needed} друзей для +{BONUS_MIRRARS} слотов", show_alert=True)
            return
        
        await callback.message.edit_text(
            "🪞 <b>Создание зеркала</b>\n\n"
            "📋 <b>Инструкция:</b>\n"
            "1. Открой @BotFather\n"
            "2. /newbot - создай бота\n"
            "3. Скопируй токен\n"
            "4. Отправь токен сюда\n\n"
            f"📊 Осталось слотов: {limit - current}",
            parse_mode="HTML"
        )
        await state.set_state(States.mirror_token)
        await callback.answer()
    
    @dp.message(States.mirror_token)
    async def proc_mirror_token(message: types.Message, state: FSMContext):
        if message.text == "🔙 Назад":
            await state.clear()
            mirrors = await get_mirrors_by_owner(message.from_user.id)
            limit = await get_mirror_limit(message.from_user.id)
            await message.answer("🪞 Мои зеркала", reply_markup=mirrors_kb(mirrors, limit, len(mirrors)))
            return
        
        token = message.text.strip()
        
        # Check limit again
        current = await count_mirrors(message.from_user.id)
        limit = await get_mirror_limit(message.from_user.id)
        if current >= limit:
            await message.answer("❌ Лимит зеркалов!")
            await state.clear()
            return
        
        # Verify token
        bot_info = await verify_bot_token(token)
        if not bot_info:
            await message.answer("❌ Неверный токен!")
            return
        
        # Check if already exists
        existing = await get_mirror_by_token(token)
        if existing:
            await message.answer("❌ Этот токен уже используется!")
            return
        
        # Generate mirror number
        global mirror_counter
        mirror_counter += 1
        mirror_num = mirror_counter
        
        # Add to database
        mid = await add_mirror(message.from_user.id, message.from_user.username, token, bot_info.get('username'), bot_info.get('first_name'), mirror_number=mirror_num)
        
        # Set bot description
        description = f"🪞 Зеркало #{mirror_num}\n\n📢 Канал: {CHANNEL_LINK}"
        await set_bot_description(token, description)
        
        # Start mirror bot
        asyncio.create_task(run_mirror_bot(token, mirror_id=mid))
        
        await message.answer(
            f"✅ Зеркало создано!\n\n"
            f"🤖 @{bot_info.get('username')}\n"
            f"🔢 Номер: #{mirror_num}\n"
            f"📊 Активно",
            parse_mode="HTML"
        )
        await state.clear()
    
    @dp.callback_query(F.data.startswith("mtog_"))
    async def mir_tog(callback: types.CallbackQuery):
        mid = int(callback.data.split("_")[1])
        mirror = await get_mirror(mid)
        if not mirror or mirror['owner_id'] != callback.from_user.id:
            await callback.answer("❌ Нет доступа", show_alert=True)
            return
        
        new_status = not mirror['is_active']
        await toggle_mirror(mid, new_status)
        
        if new_status:
            asyncio.create_task(run_mirror_bot(mirror['bot_token'], mirror_id=mid))
            await callback.answer("✅ Зеркало включено!")
        else:
            await stop_mirror_bot(mirror['bot_token'])
            await callback.answer("⏹ Зеркало выключено!")
        
        mirror = await get_mirror(mid)
        status = "✅ Активен" if mirror['is_active'] else "❌ Остановлен"
        num = mirror.get('mirror_number', '?')
        await callback.message.edit_text(f"🪞 <b>Зеркало #{num}</b>\n\n🤖 @{mirror.get('bot_username')}\n📊 {status}", parse_mode="HTML", reply_markup=mirror_actions_kb(mid, mirror['is_active']))
    
    @dp.callback_query(F.data.startswith("mdel_"))
    async def mir_del(callback: types.CallbackQuery):
        mid = int(callback.data.split("_")[1])
        mirror = await get_mirror(mid)
        if not mirror or mirror['owner_id'] != callback.from_user.id:
            await callback.answer("❌ Нет доступа", show_alert=True)
            return
        
        await stop_mirror_bot(mirror['bot_token'])
        await delete_mirror(mid)
        await callback.answer("🗑 Зеркало удалено!")
        mirrors = await get_mirrors_by_owner(callback.from_user.id)
        limit = await get_mirror_limit(callback.from_user.id)
        await callback.message.edit_text(f"🪞 <b>Мои зеркала</b> ({len(mirrors)}/{limit})", parse_mode="HTML", reply_markup=mirrors_kb(mirrors, limit, len(mirrors)))
    
    # Mirror settings handlers
    @dp.callback_query(F.data.startswith("mset_"))
    async def mir_settings(callback: types.CallbackQuery):
        mid = int(callback.data.split("_")[1])
        mirror = await get_mirror(mid)
        if not mirror or mirror['owner_id'] != callback.from_user.id:
            await callback.answer("❌ Нет доступа", show_alert=True)
            return
        
        num = mirror.get('mirror_number', '?')
        welcome = mirror.get('welcome_text') or "Стандартное приветствие"
        await callback.message.edit_text(
            f"⚙️ <b>Настройки зеркала #{num}</b>\n\n"
            f"✏️ Приветствие: {welcome[:50]}...",
            parse_mode="HTML", reply_markup=mirror_settings_kb(mid)
        )
        await callback.answer()
    
    @dp.callback_query(F.data.startswith("mwel_"))
    async def mir_welcome(callback: types.CallbackQuery, state: FSMContext):
        mid = int(callback.data.split("_")[1])
        await state.update_data(mirror_id=mid)
        await callback.message.edit_text(
            "✏️ <b>Настройка приветствия</b>\n\n"
            "Доступные переменные:\n"
            "• <code>%username%</code> - имя пользователя\n"
            "• <code>%userid%</code> - ID пользователя\n"
            "• <code>%mirrornum%</code> - номер зеркала\n\n"
            "Отправь текст приветствия:",
            parse_mode="HTML"
        )
        await state.set_state(States.mirror_welcome)
        await callback.answer()
    
    @dp.message(States.mirror_welcome)
    async def proc_mirror_welcome(message: types.Message, state: FSMContext):
        if message.text == "🔙 Назад":
            await state.clear()
            await message.answer("🏠 Меню", reply_markup=main_kb())
            return
        
        data = await state.get_data()
        mid = data.get('mirror_id')
        if mid:
            await update_mirror_settings(mid, welcome_text=message.text)
            await message.answer("✅ Приветствие обновлено!")
        await state.clear()
    
    @dp.callback_query(F.data.startswith("mbtn_"))
    async def mir_button(callback: types.CallbackQuery, state: FSMContext):
        mid = int(callback.data.split("_")[1])
        await state.update_data(mirror_id=mid)
        await callback.message.edit_text(
            "🔘 <b>Добавить кнопку</b>\n\n"
            "Отправь текст кнопки:",
            parse_mode="HTML"
        )
        await state.set_state(States.mirror_button_text)
        await callback.answer()
    
    @dp.message(States.mirror_button_text)
    async def proc_button_text(message: types.Message, state: FSMContext):
        if message.text == "🔙 Назад":
            await state.clear()
            await message.answer("🏠 Меню", reply_markup=main_kb())
            return
        
        await state.update_data(button_text=message.text)
        await message.answer("🔗 Отправь ссылку для кнопки:")
        await state.set_state(States.mirror_button_url)
    
    @dp.message(States.mirror_button_url)
    async def proc_button_url(message: types.Message, state: FSMContext):
        if message.text == "🔙 Назад":
            await state.clear()
            await message.answer("🏠 Меню", reply_markup=main_kb())
            return
        
        data = await state.get_data()
        mid = data.get('mirror_id')
        btn_text = data.get('button_text')
        
        if mid and btn_text:
            # Get existing buttons
            mirror = await get_mirror(mid)
            custom_buttons = []
            if mirror and mirror.get('custom_buttons'):
                try:
                    custom_buttons = json.loads(mirror['custom_buttons'])
                except:
                    pass
            
            # Add new button
            custom_buttons.append({'text': btn_text, 'url': message.text})
            await update_mirror_settings(mid, custom_buttons=json.dumps(custom_buttons))
            await message.answer(f"✅ Кнопка \"{btn_text}\" добавлена!")
        
        await state.clear()
    
    @dp.callback_query(F.data == "mir_refs")
    async def mir_refs(callback: types.CallbackQuery):
        refs = await count_referrals(callback.from_user.id)
        limit = await get_mirror_limit(callback.from_user.id)
        bot_username = (await bot_instance.get_me()).username
        
        text = (f"👥 <b>Реферальная система</b>\n\n"
                f"📊 Твои рефералы: {refs}\n"
                f"🪞 Лимит зеркалов: {limit}\n\n"
                f"🎁 За каждые {REFERRALS_FOR_BONUS} рефералов = +{BONUS_MIRRARS} зеркалов!\n\n"
                f"📎 Твоя ссылка:\n"
                f"<code>https://t.me/{bot_username}?start=ref_{callback.from_user.id}</code>\n\n"
                f"💡 Отправь ссылку друзьям!")
        
        await callback.message.edit_text(text, parse_mode="HTML",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🔙 Назад", callback_data="mir_list")]]))
        await callback.answer()
    
    @dp.message(F.text == "🔙 Назад")
    async def go_back(message: types.Message, state: FSMContext):
        await state.clear()
        await message.answer("🏠 Меню", reply_markup=main_kb())
    
    @dp.message(F.text == "🔙 В меню")
    async def go_back_admin(message: types.Message, state: FSMContext):
        await state.clear()
        await message.answer("🏠 Меню", reply_markup=main_kb())
    
    # ==================== ADMIN ONLY (MAIN BOT) ====================
    if is_main_bot:
        @dp.message(F.text == "📊 Статистика")
        async def show_stats(message: types.Message):
            if message.from_user.id != ADMIN_ID: return
            mirrors = await get_all_mirrors()
            users = len(await get_subscribed_users())
            videos = await get_videos()
            stats = await get_donation_stats()
            
            active_mirrors = len([m for m in mirrors if m['is_active']])
            
            text = (f"📊 <b>Статистика</b>\n\n"
                    f"🔔 Подписчиков: {users}\n"
                    f"🎬 Видео: {len(videos)}\n"
                    f"🪞 Зеркал всего: {len(mirrors)}\n"
                    f"🪞 Активных: {active_mirrors}\n"
                    f"💰 Донатов: {stats['count']} (${stats['total_usd']:.2f})")
            await message.answer(text, parse_mode="HTML")
        
        @dp.message(F.text == "📤 Опубликовать видео")
        async def pub_video(message: types.Message, state: FSMContext):
            if message.from_user.id != ADMIN_ID: return
            await message.answer("📤 Отправь видео:", reply_markup=back_kb())
            await state.set_state(States.boost_id)
        
        @dp.message(States.boost_id)
        async def proc_video(message: types.Message, state: FSMContext):
            if message.text == "🔙 Назад":
                await state.clear()
                await message.answer("🔧 Админ", reply_markup=admin_kb())
                return
            if message.video:
                try:
                    file_id = message.video.file_id
                    file_unique_id = message.video.file_unique_id
                    
                    vid = await add_video(file_id, file_unique_id, message.video.file_name)
                    await message.answer(f"✅ Видео #{vid} опубликовано!", parse_mode="HTML")
                except Exception as e:
                    await message.answer(f"❌ Ошибка: {e}")
                await state.clear()
            else:
                await message.answer("❌ Отправь видео")
        
        @dp.message(F.text == "📋 Видео")
        async def list_videos(message: types.Message):
            if message.from_user.id != ADMIN_ID: return
            videos = await get_videos()
            if not videos:
                await message.answer("❌ Нет видео")
                return
            text = f"📋 <b>Видео ({len(videos)}):</b>\n\n"
            for v in videos[:20]:
                text += f"🆔 {v['id']} | 👁{v['views']} 👍{v['likes']}\n"
            await message.answer(text, parse_mode="HTML")
        
        @dp.message(F.text == "🗑 Удалить видео")
        async def del_video_start(message: types.Message, state: FSMContext):
            if message.from_user.id != ADMIN_ID: return
            await message.answer("🗑 Отправь ID видео:", reply_markup=back_kb())
            await state.set_state(States.reply)
        
        @dp.message(States.reply)
        async def proc_del_video(message: types.Message, state: FSMContext):
            if message.text == "🔙 Назад":
                await state.clear()
                await message.answer("🔧 Админ", reply_markup=admin_kb())
                return
            try:
                vid = int(message.text)
                if await delete_video(vid):
                    await message.answer(f"✅ Удалено")
                else:
                    await message.answer("❌ Не найдено")
            except:
                await message.answer("❌ Неверный ID")
            await state.clear()
        
        @dp.message(F.text == "📈 Накрутка")
        async def boost_menu(message: types.Message):
            if message.from_user.id != ADMIN_ID: return
            videos = await get_videos()
            if not videos:
                await message.answer("❌ Нет видео")
                return
            text = "📈 <b>Выбери видео:</b>\n\n"
            for v in videos[:10]:
                text += f"🆔{v['id']} | 👁{v['views']} 👍{v['likes']}\n"
            await message.answer(text, parse_mode="HTML")
        
        @dp.callback_query(F.data.startswith("bst_"))
        async def handle_boost(callback: types.CallbackQuery):
            parts = callback.data.split("_")
            action, field = parts[1], parts[2]
            vid = int(parts[3])
            
            amount = 100 if action == 'add' else -50
            await update_video_stats(vid, field, amount)
            await callback.answer(f"{'➕' if action == 'add' else '➖'} {field}: {abs(amount)}")
        
        @dp.message(F.text == "📢 Рассылка")
        async def broadcast_start(message: types.Message, state: FSMContext):
            if message.from_user.id != ADMIN_ID: return
            await message.answer("📢 Напиши текст рассылки:", reply_markup=back_kb())
            await state.set_state(States.broadcast)
        
        @dp.message(States.broadcast)
        async def do_broadcast(message: types.Message, state: FSMContext):
            if message.text == "🔙 Назад":
                await state.clear()
                await message.answer("🔧 Админ", reply_markup=admin_kb())
                return
            
            # Broadcast to main bot subscribers
            users = await get_subscribed_users()
            success = 0
            for uid in users:
                try:
                    await main_bot_instance.send_message(uid, message.text, parse_mode="HTML")
                    success += 1
                    await asyncio.sleep(0.05)
                except: pass
            
            # Broadcast to all mirrors
            mirrors = await get_active_mirrors()
            mirror_count = 0
            for m in mirrors:
                try:
                    mirror_bot = mirror_bots.get(m['bot_token'])
                    if mirror_bot:
                        # Get subscribers from mirror's database
                        # For simplicity, send to owner
                        await mirror_bot.send_message(m['owner_id'], f"📢 {message.text}", parse_mode="HTML")
                        mirror_count += 1
                except: pass
            
            await message.answer(f"✅ Отправлено {success} подписчикам + {mirror_count} зеркал")
            await state.clear()
        
        @dp.message(F.text == "📢 Рассылка с фото")
        async def broadcast_photo_start(message: types.Message, state: FSMContext):
            if message.from_user.id != ADMIN_ID: return
            await message.answer("📷 Отправь фото с подписью:", reply_markup=back_kb())
            await state.set_state(States.broadcast_photo)
        
        @dp.message(States.broadcast_photo)
        async def do_broadcast_photo(message: types.Message, state: FSMContext):
            if message.text == "🔙 Назад":
                await state.clear()
                await message.answer("🔧 Админ", reply_markup=admin_kb())
                return
            
            if message.photo:
                photo_id = message.photo[-1].file_id
                caption = message.caption or ""
                
                users = await get_subscribed_users()
                success = 0
                for uid in users:
                    try:
                        await main_bot_instance.send_photo(uid, photo_id, caption=caption, parse_mode="HTML")
                        success += 1
                        await asyncio.sleep(0.05)
                    except: pass
                
                await message.answer(f"✅ Отправлено {success} подписчикам")
            else:
                await message.answer("❌ Отправь фото")
            await state.clear()
        
        @dp.message(F.text == "📩 Поддержка")
        async def admin_support(message: types.Message):
            if message.from_user.id != ADMIN_ID: return
            tickets = await get_open_tickets()
            if not tickets:
                await message.answer("✅ Нет открытых тикетов")
                return
            text = "📩 <b>Открытые тикеты:</b>\n\n"
            for t in tickets[:10]:
                mirror_info = f"🪞 @{t['mirror_bot_username']}" if t.get('mirror_bot_username') else ""
                text += f"🎫 #{t['id']} @{t['username']}\n{t['message'][:30]}...\n{mirror_info}\n\n"
            await message.answer(text, parse_mode="HTML")
        
        @dp.message(F.text == "🪞 Все зеркала")
        async def all_mirrors(message: types.Message):
            if message.from_user.id != ADMIN_ID: return
            mirrors = await get_all_mirrors()
            if not mirrors:
                await message.answer("❌ Нет зеркалов")
                return
            text = f"🪞 <b>Все зеркала ({len(mirrors)}):</b>\n\n"
            for m in mirrors[:15]:
                status = "✅" if m['is_active'] else "❌"
                num = m.get('mirror_number', '?')
                text += f"{status} #{num} @{m.get('bot_username')} - @{m.get('owner_username')}\n"
            await message.answer(text, parse_mode="HTML")
        
        @dp.message(F.text == "💰 Донаты")
        async def donation_stats(message: types.Message):
            if message.from_user.id != ADMIN_ID: return
            stats = await get_donation_stats()
            await message.answer(f"💰 <b>Донаты</b>\n\n📊 Всего: {stats['count']}\n💵 Сумма: ${stats['total_usd']:.2f}", parse_mode="HTML")
        
        @dp.message(F.text == "👥 Пользователи")
        async def user_stats(message: types.Message):
            if message.from_user.id != ADMIN_ID: return
            users = await get_subscribed_users()
            await message.answer(f"👥 <b>Пользователи</b>\n\n🔔 Подписчиков: {len(users)}", parse_mode="HTML")

# ==================== RUN MIRROR BOT ====================
async def run_mirror_bot(token: str, mirror_id: int = None):
    """Запустить зеркало бота"""
    try:
        mirror_bot = Bot(token=token)
        mirror_dp = Dispatcher(storage=MemoryStorage())
        
        # Get mirror info
        mirror_info = await get_mirror(mirror_id) if mirror_id else None
        
        setup_handlers(mirror_dp, mirror_bot, is_main_bot=False, mirror_info=mirror_info)
        running_mirrors[token] = mirror_dp
        mirror_bots[token] = mirror_bot
        logger.info(f"🪞 Mirror bot started")
        await mirror_dp.start_polling(mirror_bot, skip_updates=True)
    except Exception as e:
        logger.error(f"Mirror error: {e}")
    finally:
        if token in running_mirrors:
            del running_mirrors[token]
        if token in mirror_bots:
            del mirror_bots[token]

async def stop_mirror_bot(token: str):
    """Остановить зеркало бота"""
    if token in running_mirrors:
        dp = running_mirrors[token]
        try:
            await dp.stop_polling()
            logger.info(f"🪞 Mirror bot stopped")
        except Exception as e:
            logger.error(f"Stop mirror error: {e}")
        finally:
            if token in running_mirrors:
                del running_mirrors[token]
            if token in mirror_bots:
                del mirror_bots[token]
        return True
    return False

# ==================== MAIN ====================
async def main():
    global main_bot_instance
    await init_databases()
    logger.info("🚀 Бот запускается...")
    
    main_bot = Bot(token=BOT_TOKEN)
    main_bot_instance = main_bot
    main_dp = Dispatcher(storage=MemoryStorage())
    setup_handlers(main_dp, main_bot, is_main_bot=True)
    
    # Invoice tracking
    asyncio.create_task(track_invoices(main_bot))
    
    # Start all active mirrors
    mirrors = await get_active_mirrors()
    logger.info(f"🪞 Запуск {len(mirrors)} зеркалов...")
    for m in mirrors:
        asyncio.create_task(run_mirror_bot(m['bot_token'], mirror_id=m['id']))
        await asyncio.sleep(0.3)
    
    await main_dp.start_polling(main_bot, skip_updates=True)

if __name__ == "__main__":
    asyncio.run(main())
