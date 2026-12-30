import time
import aiosqlite

DAILY_BONUS = 1000
MAX_ENERGY = 1000
ENERGY_REGEN_SECONDS = 5


async def init_db(path):
    async with aiosqlite.connect(path) as db:
        await db.execute("""
            CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY,
                username TEXT DEFAULT '',
                first_name TEXT DEFAULT 'Player',
                coins INTEGER NOT NULL DEFAULT 0,
                energy INTEGER NOT NULL DEFAULT 1000,
                energy_updated REAL NOT NULL DEFAULT 0,
                total_taps INTEGER NOT NULL DEFAULT 0,
                last_daily TEXT DEFAULT ''
            )
        """)
        await db.commit()


async def get_or_create_user(path, user_id, username="", first_name="Player"):
    now = time.time()
    async with aiosqlite.connect(path) as db:
        await db.execute(
            """INSERT OR IGNORE INTO users
               (user_id, username, first_name, energy_updated)
               VALUES (?, ?, ?, ?)""",
            (user_id, username, first_name, now),
        )
        await db.commit()


async def _refresh_energy(db, row):
    user_id, username, first_name, coins, energy, updated, total_taps, last_daily = row
    now = time.time()
    elapsed = max(0, int(now - updated))
    regenerated = elapsed // ENERGY_REGEN_SECONDS
    energy = min(MAX_ENERGY, energy + regenerated)
    # Keep fractional regeneration time when not full.
    if energy >= MAX_ENERGY:
        new_updated = now
    else:
        new_updated = updated + regenerated * ENERGY_REGEN_SECONDS
    await db.execute("UPDATE users SET energy=?, energy_updated=? WHERE user_id=?",
                     (energy, new_updated, user_id))
    return energy


async def get_user(path, user_id):
    async with aiosqlite.connect(path) as db:
        async with db.execute("SELECT * FROM users WHERE user_id=?", (user_id,)) as cur:
            row = await cur.fetchone()
        if not row:
            raise ValueError("User not found")
        energy = await _refresh_energy(db, row)
        await db.commit()
        return {
            "user_id": row[0],
            "first_name": row[2],
            "coins": row[3],
            "energy": energy,
            "max_energy": MAX_ENERGY,
            "total_taps": row[6],
        }


async def apply_taps(path, user_id, count):
    async with aiosqlite.connect(path) as db:
        await db.execute("BEGIN IMMEDIATE")
        async with db.execute("SELECT * FROM users WHERE user_id=?", (user_id,)) as cur:
            row = await cur.fetchone()
        if not row:
            await db.rollback()
            raise ValueError("User not found")
        energy = await _refresh_energy(db, row)
        accepted = min(count, energy)
        coins = row[3] + accepted
        remaining = energy - accepted
        now = time.time()
        await db.execute(
            "UPDATE users SET coins=?, energy=?, energy_updated=?, total_taps=total_taps+? WHERE user_id=?",
            (coins, remaining, now, accepted, user_id),
        )
        await db.commit()
        return {"coins": coins, "energy": remaining, "max_energy": MAX_ENERGY,
                "accepted": accepted, "total_taps": row[6] + accepted}


async def claim_daily(path, user_id):
    today = time.strftime("%Y-%m-%d", time.gmtime())
    async with aiosqlite.connect(path) as db:
        await db.execute("BEGIN IMMEDIATE")
        async with db.execute("SELECT coins, last_daily FROM users WHERE user_id=?", (user_id,)) as cur:
            row = await cur.fetchone()
        if not row or row[1] == today:
            await db.rollback()
            return {"claimed": False}
        new_coins = row[0] + DAILY_BONUS
        await db.execute("UPDATE users SET coins=?, last_daily=? WHERE user_id=?",
                         (new_coins, today, user_id))
        await db.commit()
        return {"claimed": True, "bonus": DAILY_BONUS, "coins": new_coins}
