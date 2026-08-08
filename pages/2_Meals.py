"""
Meals: create a meal, then add ingredients to it.

The "autocomplete" behaviour from the spec works like this:
  - You type into a text box.
  - We search the ingredient storage for names starting with what you typed.
  - If matches exist, you pick one from a dropdown (its unit/section/shop
    come along automatically -- those are locked once an ingredient exists).
  - If nothing matches, we offer to create a brand new ingredient right here,
    which adds it to both the storage AND this meal.
"""

import sqlite3
import streamlit as st
import db

st.set_page_config(page_title="Meals", page_icon="🍽️", layout="wide")
st.title("🍽️ Meals")

# ---- Pick or create a meal --------------------------------------------------

meals = db.get_meals()
meal_names = [m["name"] for m in meals]

st.subheader("Choose a meal to edit, or create a new one")
c1, c2 = st.columns([2, 1])

choice = c1.selectbox("Existing meals", ["-- new meal --"] + meal_names)

if choice == "-- new meal --":
    new_meal_name = c2.text_input("New meal name")
    if c2.button("Create meal"):
        if not new_meal_name.strip():
            st.error("Give the meal a name first.")
        else:
            try:
                db.add_meal(new_meal_name)
                st.success(f"Created meal '{new_meal_name}'. Select it above to add ingredients.")
                st.rerun()
            except sqlite3.IntegrityError:
                st.error(f"A meal named '{new_meal_name}' already exists.")
    st.stop()

active_meal = next(m for m in meals if m["name"] == choice)
st.divider()
st.subheader(f"Editing: {active_meal['name']}")

if st.button("🗑️ Delete this whole meal"):
    db.delete_meal(active_meal["id"])
    st.warning(f"Deleted '{active_meal['name']}'.")
    st.rerun()

# ---- Current ingredients in this meal --------------------------------------

current = db.get_meal_ingredients(active_meal["id"])
if current:
    st.write("**Ingredients in this meal:**")
    for ing in current:
        c1, c2, c3 = st.columns([3, 1, 1])
        c1.write(f"{ing['name']}  ({ing['unit']}, {ing['section']}, {ing['shop']})")
        new_qty = c2.number_input(
            "Qty", value=float(ing["quantity"]), min_value=0.0, step=0.1,
            key=f"qty_{active_meal['id']}_{ing['id']}", label_visibility="collapsed",
        )
        if new_qty != ing["quantity"]:
            db.set_meal_ingredient(active_meal["id"], ing["id"], round(new_qty, 1))
        if c3.button("Remove", key=f"rm_{active_meal['id']}_{ing['id']}"):
            db.remove_meal_ingredient(active_meal["id"], ing["id"])
            st.rerun()
else:
    st.info("No ingredients added yet.")

st.divider()

# ---- Add an ingredient (the autocomplete flow) -----------------------------

st.write("**Add an ingredient:**")
typed = st.text_input("Start typing an ingredient name", key="ingredient_search")

if typed.strip():
    matches = db.search_ingredients(typed.strip())
    match_names = [m["name"] for m in matches]

    if match_names:
        picked = st.selectbox("Matching ingredients (pick one, or keep typing to narrow down)", match_names)
        picked_ing = next(m for m in matches if m["name"] == picked)
        qty = st.number_input("Quantity", min_value=0.1, value=1.0, step=0.1, key="qty_existing")
        st.caption(f"Unit: {picked_ing['unit']} · Section: {picked_ing['section']} · Shop: {picked_ing['shop']}")
        if st.button("Add to meal", key="add_existing"):
            db.set_meal_ingredient(active_meal["id"], picked_ing["id"], round(qty, 1))
            st.success(f"Added {picked_ing['name']} to {active_meal['name']}.")
            st.rerun()

    else:
        st.write(f"No existing ingredient matches **'{typed}'** — create it:")
        c1, c2, c3, c4 = st.columns(4)
        unit = c1.selectbox("Unit", db.UNITS, key="new_unit")
        section = c2.selectbox("Section", db.SECTIONS, key="new_section")
        shop = c3.selectbox("Shop", db.SHOPS, key="new_shop")
        qty = c4.number_input("Quantity", min_value=0.1, value=1.0, step=0.1, key="qty_new")
        if st.button(f"Create '{typed}' and add to meal"):
            try:
                new_id = db.add_ingredient(typed, unit, section, shop)
                db.set_meal_ingredient(active_meal["id"], new_id, round(qty, 1))
                st.success(f"Created '{typed}' and added it to {active_meal['name']}.")
                st.rerun()
            except sqlite3.IntegrityError:
                st.error("That ingredient was just created by someone else — refresh and pick it from the list.")
