# Shopping List App

A personal shopping list app built in Python. You manage ingredients, build
meals out of them, group meals into a weekly plan, and generate a shopping
list sorted by shop and supermarket section.

## How to run it

1. Install Python 3.9+ if you don't have it.
2. In this folder, install the one dependency:

   ```
   pip install -r requirements.txt
   ```

3. Start the app:

   ```
   streamlit run app.py
   ```

4. Your browser opens automatically at `http://localhost:8501`. Use the
   sidebar to move between Ingredients / Meals / Weekly Plan / Shopping List.

All your data is saved in a file called `shopping.db` that appears in this
same folder the first time you run the app. Nothing leaves your machine.

If you already had a `shopping.db` from an earlier version of this app,
it's upgraded automatically the next time you run `streamlit run app.py` —
no data is lost.

**Meals can be added more than once to a weekly plan** — on the Weekly Plan
page, pick a meal, set "Times this week" (e.g. 2), and click "Add to plan".
That meal's ingredients get multiplied by that count when the shopping list
is generated.

## Project layout

```
shopping_app/
├── app.py                     # home page + app config
├── db.py                      # all database logic (SQLite)
├── pages/
│   ├── 1_Ingredients.py       # manage the master ingredient list
│   ├── 2_Meals.py             # build meals out of ingredients
│   ├── 3_Weekly_Plan.py       # pick which meals you're cooking this week
│   └── 4_Shopping_List.py     # generate / edit / tick off / share the list
└── shopping.db                # created automatically on first run
```

`db.py` is where the real Python logic lives (reading `db.py` top to bottom
is a good way to understand the whole app). The `pages/` files are mostly
Streamlit widgets calling those functions.

## What to extend first

Roughly in order of how much you'd learn from each:

1. **Edit an ingredient's name.** Right now names are locked after creation
   (per the original spec) — try adding a "rename" feature that updates the
   name everywhere it's referenced. Good practice with `UPDATE` and thinking
   through what "everywhere" means in a relational schema.
2. **Undo the "checked" state visually.** Right now checked items just get
   struck through — try graying out the whole row, or auto-sorting checked
   items to the bottom of their section.
3. **Export/import.** Add a button that dumps the whole database to a JSON
   file, and one that restores it — useful for backups, and good practice
   with `sqlite3` + `json`.
4. **Recipes with scaling.** Add a "servings" field to meals, and scale
   quantities up/down automatically when adding a meal to a plan (e.g. "make
   this for 4 people instead of 2").
5. **Basic tests.** The `db.py` module has zero Streamlit dependency, so it's
   easy to unit test with `pytest` — write tests for the quantity-summing and
   sorting logic in `create_shopping_list()` / `get_list_items()`.
6. **Swap SQLite for a REST API.** If you later want this on your phone too,
   the natural next step is wrapping `db.py`'s functions in a small FastAPI
   app and pointing a mobile-friendly frontend at it instead of Streamlit.
