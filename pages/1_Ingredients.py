"""
Ingredient storage: add, edit (unit/section/shop only), and delete
ingredients. Quantity is NOT here on purpose -- per the spec, quantity only
exists in the context of a meal, not in the master ingredient list.
"""

import sqlite3
import streamlit as st
import db

st.set_page_config(page_title="Ingredients", page_icon="🥕", layout="wide")
st.title("🥕 Ingredient Storage")

# ---- Add a new ingredient --------------------------------------------------

st.subheader("Add a new ingredient")
with st.form("add_ingredient_form", clear_on_submit=True):
    c1, c2, c3, c4 = st.columns(4)
    name = c1.text_input("Name")
    unit = c2.selectbox("Unit", db.UNITS)
    section = c3.selectbox("Section", db.SECTIONS)
    shop = c4.selectbox("Shop", db.SHOPS)
    submitted = st.form_submit_button("Add ingredient")

    if submitted:
        if not name.strip():
            st.error("Name can't be empty.")
        else:
            try:
                db.add_ingredient(name, unit, section, shop)
                st.success(f"Added '{name}'.")
            except sqlite3.IntegrityError:
                st.error(f"An ingredient named '{name}' already exists.")

st.divider()

# ---- Existing ingredients: edit / delete ----------------------------------

st.subheader("Existing ingredients")
ingredients = db.get_ingredients()

if not ingredients:
    st.info("No ingredients yet — add one above.")
else:
    search = st.text_input("Filter by name", "")
    filtered = [i for i in ingredients if search.lower() in i["name"].lower()]

    for ing in filtered:
        with st.expander(f"{ing['name']}  ·  {ing['unit']}  ·  {ing['section']}  ·  {ing['shop']}"):
            c1, c2, c3, c4 = st.columns(4)
            new_unit = c1.selectbox("Unit", db.UNITS, index=db.UNITS.index(ing["unit"]), key=f"unit_{ing['id']}")
            new_section = c2.selectbox(
                "Section", db.SECTIONS, index=db.SECTIONS.index(ing["section"]), key=f"section_{ing['id']}"
            )
            new_shop = c3.selectbox("Shop", db.SHOPS, index=db.SHOPS.index(ing["shop"]), key=f"shop_{ing['id']}")

            with c4:
                st.write("")  # spacing to align buttons with the selectboxes
                st.write("")
                if st.button("Save changes", key=f"save_{ing['id']}"):
                    db.update_ingredient(ing["id"], new_unit, new_section, new_shop)
                    st.success("Updated.")
                    st.rerun()
                if st.button("🗑️ Delete", key=f"delete_{ing['id']}"):
                    db.delete_ingredient(ing["id"])
                    st.warning(f"Deleted '{ing['name']}'.")
                    st.rerun()
