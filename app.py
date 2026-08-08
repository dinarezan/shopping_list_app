"""
app.py
------
Entry point. Run with:  streamlit run app.py

Streamlit auto-discovers files in the pages/ folder and turns them into
extra pages in the sidebar -- that's the whole "multi-page app" mechanism,
no routing code needed.
"""

import streamlit as st
import db

st.set_page_config(page_title="Shopping List", page_icon="🛒", layout="wide")

db.init_db()  # safe to call every time the app starts; only creates tables if missing

st.title("🛒 Shopping List App")

st.markdown(
    """
    Welcome! Use the sidebar to navigate:

    - **Ingredients** — the master list of everything you can cook with
      (name, quantity unit, supermarket section, shop).
    - **Meals** — build a meal out of ingredients + quantities.
    - **Weekly Plan** — pick which meals you're cooking this week.
    - **Shopping List** — generate, tick off, edit, and share the list.

    Everything is saved automatically to a local file (`shopping.db`) so it's
    still there next time you open the app.
    """
)

col1, col2, col3 = st.columns(3)
col1.metric("Ingredients stored", len(db.get_ingredients()))
col2.metric("Meals created", len(db.get_meals()))
col3.metric("Weekly plans", len(db.get_plans()))
