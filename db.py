"""
db.py
-----
All database access lives here. Everything else in the app (the Streamlit
pages) calls into these functions instead of writing raw SQL directly.
This keeps the "how do I talk to the database" logic in one place.

We use SQLite because it's a single file on disk (shopping.db) and needs
no separate server -- perfect for a personal, single-user app.
"""

import sqlite3
from contextlib import contextmanager
from pathlib import Path

DB_PATH = Path(__file__).parent / "shopping.db"

# ---- Predefined choices from the spec -------------------------------------

UNITS = ["-", "kg", "g", "L", "mL", "can", "package"]

# Order matters here: this is also the sort order used in the shopping list.
SECTIONS = [
    "Bakery",
    "Fruits&Vegetables",
    "Meat",
    "Fridge",
    "Cheese&Salami",
    "Milk products",
    "Can&Dry food",
    "Drinks",
    "Detergents&Household",
]

# Order matters here too: this is the order shops appear in the list.
SHOPS = ["Lidl", "Kaufland", "Rewe", "Dm"]


@contextmanager
def connection():
    """
    Opens a connection and guarantees it's closed afterwards -- even if the
    code inside raises (e.g. a UNIQUE constraint violation from a duplicate
    ingredient name). Without this guarantee, a failed insert can leave a
    connection open and the next write hangs with 'database is locked'.
    """
    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA foreign_keys = ON")
    conn.row_factory = sqlite3.Row  # lets us access columns by name
    try:
        yield conn
    finally:
        conn.close()


def init_db():
    """Create all tables if they don't already exist. Safe to call every run."""
    with connection() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS ingredients (
                id      INTEGER PRIMARY KEY AUTOINCREMENT,
                name    TEXT NOT NULL UNIQUE,
                unit    TEXT NOT NULL,
                section TEXT NOT NULL,
                shop    TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS meals (
                id   INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL UNIQUE
            );

            CREATE TABLE IF NOT EXISTS meal_ingredients (
                meal_id       INTEGER NOT NULL REFERENCES meals(id) ON DELETE CASCADE,
                ingredient_id INTEGER NOT NULL REFERENCES ingredients(id) ON DELETE CASCADE,
                quantity      REAL NOT NULL,
                PRIMARY KEY (meal_id, ingredient_id)
            );

            CREATE TABLE IF NOT EXISTS weekly_plans (
                id   INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL
            );

            -- 'count' lets the same meal appear more than once in a plan
            -- (e.g. cooking Tomato Pasta twice this week) without duplicate
            -- rows: we just bump the count instead.
            CREATE TABLE IF NOT EXISTS plan_meals (
                id      INTEGER PRIMARY KEY AUTOINCREMENT,
                plan_id INTEGER NOT NULL REFERENCES weekly_plans(id) ON DELETE CASCADE,
                meal_id INTEGER NOT NULL REFERENCES meals(id) ON DELETE CASCADE,
                count   INTEGER NOT NULL DEFAULT 1,
                UNIQUE (plan_id, meal_id)
            );

            CREATE TABLE IF NOT EXISTS shopping_lists (
                id      INTEGER PRIMARY KEY AUTOINCREMENT,
                plan_id INTEGER REFERENCES weekly_plans(id) ON DELETE SET NULL,
                status  TEXT NOT NULL DEFAULT 'active'  -- 'active' or 'done'
            );

            -- Items are a snapshot at creation time: name/unit/section/shop are
            -- copied in (not just referenced) so the list stays stable even if
            -- someone edits an ingredient in storage later. Quantity/checked are
            -- editable per-list, per the spec.
            CREATE TABLE IF NOT EXISTS shopping_list_items (
                id       INTEGER PRIMARY KEY AUTOINCREMENT,
                list_id  INTEGER NOT NULL REFERENCES shopping_lists(id) ON DELETE CASCADE,
                name     TEXT NOT NULL,
                quantity REAL NOT NULL,
                unit     TEXT NOT NULL,
                section  TEXT NOT NULL,
                shop     TEXT NOT NULL,
                checked  INTEGER NOT NULL DEFAULT 0
            );
            """
        )
        conn.commit()

        # ---- Migration: upgrade an old plan_meals table that doesn't have
        # a 'count' column yet (from before meals could repeat in a plan).
        # SQLite can't just ALTER a column into a table's primary key, so we
        # rebuild the table: rename it aside, create the new shape, copy the
        # old rows in with count=1, then drop the old one.
        existing_cols = [row["name"] for row in conn.execute("PRAGMA table_info(plan_meals)").fetchall()]
        if "count" not in existing_cols:
            conn.executescript(
                """
                ALTER TABLE plan_meals RENAME TO plan_meals_old;

                CREATE TABLE plan_meals (
                    id      INTEGER PRIMARY KEY AUTOINCREMENT,
                    plan_id INTEGER NOT NULL REFERENCES weekly_plans(id) ON DELETE CASCADE,
                    meal_id INTEGER NOT NULL REFERENCES meals(id) ON DELETE CASCADE,
                    count   INTEGER NOT NULL DEFAULT 1,
                    UNIQUE (plan_id, meal_id)
                );

                INSERT INTO plan_meals (plan_id, meal_id, count)
                    SELECT plan_id, meal_id, 1 FROM plan_meals_old;

                DROP TABLE plan_meals_old;
                """
            )
            conn.commit()


def format_quantity(q: float) -> str:
    """1 decimal place if not whole, no decimal point if whole (per spec)."""
    q = round(q, 1)
    if q == int(q):
        return str(int(q))
    return f"{q:.1f}"


# ---- Ingredients ------------------------------------------------------------

def get_ingredients():
    with connection() as conn:
        return conn.execute("SELECT * FROM ingredients ORDER BY name").fetchall()


def search_ingredients(prefix: str):
    """Case-insensitive 'starts with' search, used for the autocomplete."""
    with connection() as conn:
        return conn.execute(
            "SELECT * FROM ingredients WHERE name LIKE ? ORDER BY name",
            (f"{prefix}%",),
        ).fetchall()


def get_ingredient_by_name(name: str):
    with connection() as conn:
        return conn.execute(
            "SELECT * FROM ingredients WHERE name = ?", (name,)
        ).fetchone()


def add_ingredient(name: str, unit: str, section: str, shop: str) -> int:
    """Adds a new ingredient. Raises sqlite3.IntegrityError if name exists."""
    with connection() as conn:
        cur = conn.execute(
            "INSERT INTO ingredients (name, unit, section, shop) VALUES (?, ?, ?, ?)",
            (name.strip(), unit, section, shop),
        )
        conn.commit()
        return cur.lastrowid


def update_ingredient(ingredient_id: int, unit: str, section: str, shop: str):
    """Name is intentionally not editable here (see spec: locked once created,
    only quantity is editable elsewhere). Delete + recreate if you need to
    rename."""
    with connection() as conn:
        conn.execute(
            "UPDATE ingredients SET unit = ?, section = ?, shop = ? WHERE id = ?",
            (unit, section, shop, ingredient_id),
        )
        conn.commit()


def delete_ingredient(ingredient_id: int):
    with connection() as conn:
        conn.execute("DELETE FROM ingredients WHERE id = ?", (ingredient_id,))
        conn.commit()


# ---- Meals --------------------------------------------------------------

def get_meals():
    with connection() as conn:
        return conn.execute("SELECT * FROM meals ORDER BY name").fetchall()


def get_meal_ingredients(meal_id: int):
    with connection() as conn:
        return conn.execute(
            """
            SELECT i.id, i.name, i.unit, i.section, i.shop, mi.quantity
            FROM meal_ingredients mi
            JOIN ingredients i ON i.id = mi.ingredient_id
            WHERE mi.meal_id = ?
            ORDER BY i.name
            """,
            (meal_id,),
        ).fetchall()


def add_meal(name: str) -> int:
    with connection() as conn:
        cur = conn.execute("INSERT INTO meals (name) VALUES (?)", (name.strip(),))
        conn.commit()
        return cur.lastrowid


def delete_meal(meal_id: int):
    with connection() as conn:
        conn.execute("DELETE FROM meals WHERE id = ?", (meal_id,))
        conn.commit()


def set_meal_ingredient(meal_id: int, ingredient_id: int, quantity: float):
    """Insert or update the quantity of an ingredient within a meal."""
    with connection() as conn:
        conn.execute(
            """
            INSERT INTO meal_ingredients (meal_id, ingredient_id, quantity)
            VALUES (?, ?, ?)
            ON CONFLICT(meal_id, ingredient_id) DO UPDATE SET quantity = excluded.quantity
            """,
            (meal_id, ingredient_id, quantity),
        )
        conn.commit()


def remove_meal_ingredient(meal_id: int, ingredient_id: int):
    with connection() as conn:
        conn.execute(
            "DELETE FROM meal_ingredients WHERE meal_id = ? AND ingredient_id = ?",
            (meal_id, ingredient_id),
        )
        conn.commit()


# ---- Weekly plans ---------------------------------------------------------

def get_plans():
    with connection() as conn:
        return conn.execute("SELECT * FROM weekly_plans ORDER BY id DESC").fetchall()


def get_plan_meals(plan_id: int):
    """Returns each meal in the plan along with how many times it's used."""
    with connection() as conn:
        return conn.execute(
            """
            SELECT m.id, m.name, pm.count
            FROM plan_meals pm
            JOIN meals m ON m.id = pm.meal_id
            WHERE pm.plan_id = ?
            ORDER BY m.name
            """,
            (plan_id,),
        ).fetchall()


def add_plan(name: str, meal_counts: list) -> int:
    """
    meal_counts: list of (meal_id, count) tuples, e.g. [(3, 2), (5, 1)]
    means meal id 3 is cooked twice this week, meal id 5 once.
    """
    with connection() as conn:
        cur = conn.execute("INSERT INTO weekly_plans (name) VALUES (?)", (name.strip(),))
        plan_id = cur.lastrowid
        conn.executemany(
            "INSERT INTO plan_meals (plan_id, meal_id, count) VALUES (?, ?, ?)",
            [(plan_id, mid, count) for mid, count in meal_counts],
        )
        conn.commit()
        return plan_id


def delete_plan(plan_id: int):
    with connection() as conn:
        conn.execute("DELETE FROM weekly_plans WHERE id = ?", (plan_id,))
        conn.commit()


# ---- Shopping lists -------------------------------------------------------

def create_shopping_list(plan_id: int) -> int:
    """
    Builds a shopping list from every meal in the given plan:
      1. Sum quantities of the same ingredient across all meals in the plan.
      2. Snapshot name/unit/section/shop onto each list item.
    """
    with connection() as conn:
        # Each meal's ingredient quantities get multiplied by how many times
        # that meal appears in the plan (pm.count) before being summed --
        # this is what makes "add the same meal twice" double its ingredients.
        rows = conn.execute(
            """
            SELECT i.name, i.unit, i.section, i.shop, SUM(mi.quantity * pm.count) AS total_qty
            FROM plan_meals pm
            JOIN meal_ingredients mi ON mi.meal_id = pm.meal_id
            JOIN ingredients i ON i.id = mi.ingredient_id
            WHERE pm.plan_id = ?
            GROUP BY i.id
            """,
            (plan_id,),
        ).fetchall()

        cur = conn.execute(
            "INSERT INTO shopping_lists (plan_id, status) VALUES (?, 'active')",
            (plan_id,),
        )
        list_id = cur.lastrowid

        conn.executemany(
            """
            INSERT INTO shopping_list_items (list_id, name, quantity, unit, section, shop, checked)
            VALUES (?, ?, ?, ?, ?, ?, 0)
            """,
            [(list_id, r["name"], r["total_qty"], r["unit"], r["section"], r["shop"]) for r in rows],
        )
        conn.commit()
        return list_id


def get_lists():
    with connection() as conn:
        return conn.execute(
            """
            SELECT sl.id, sl.status, wp.name AS plan_name
            FROM shopping_lists sl
            LEFT JOIN weekly_plans wp ON wp.id = sl.plan_id
            ORDER BY sl.id DESC
            """
        ).fetchall()


def get_list_items(list_id: int, sorted_by_shop_section: bool = True):
    with connection() as conn:
        rows = conn.execute(
            "SELECT * FROM shopping_list_items WHERE list_id = ?", (list_id,)
        ).fetchall()
    rows = [dict(r) for r in rows]
    if sorted_by_shop_section:
        rows.sort(
            key=lambda r: (
                SHOPS.index(r["shop"]) if r["shop"] in SHOPS else len(SHOPS),
                SECTIONS.index(r["section"]) if r["section"] in SECTIONS else len(SECTIONS),
                r["name"],
            )
        )
    return rows


def update_list_item(item_id: int, quantity: float = None, checked: bool = None):
    with connection() as conn:
        if quantity is not None:
            conn.execute(
                "UPDATE shopping_list_items SET quantity = ? WHERE id = ?",
                (quantity, item_id),
            )
        if checked is not None:
            conn.execute(
                "UPDATE shopping_list_items SET checked = ? WHERE id = ?",
                (1 if checked else 0, item_id),
            )
        conn.commit()


def delete_list_item(item_id: int):
    with connection() as conn:
        conn.execute("DELETE FROM shopping_list_items WHERE id = ?", (item_id,))
        conn.commit()


def add_list_item(list_id: int, name: str, quantity: float, unit: str, section: str, shop: str):
    with connection() as conn:
        conn.execute(
            """
            INSERT INTO shopping_list_items (list_id, name, quantity, unit, section, shop, checked)
            VALUES (?, ?, ?, ?, ?, ?, 0)
            """,
            (list_id, name.strip(), quantity, unit, section, shop),
        )
        conn.commit()


def mark_list_done(list_id: int):
    with connection() as conn:
        conn.execute("UPDATE shopping_lists SET status = 'done' WHERE id = ?", (list_id,))
        conn.commit()


def reopen_list(list_id: int):
    with connection() as conn:
        conn.execute("UPDATE shopping_lists SET status = 'active' WHERE id = ?", (list_id,))
        conn.commit()
