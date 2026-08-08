"""
Shopping list: generate from a weekly plan, tick items off while shopping,
edit (quantities/add/delete) until you hit "Done", and share as text
formatted for Apple Notes checklists.
"""

import sqlite3
import streamlit as st
import db

st.set_page_config(page_title="Shopping List", page_icon="🛒", layout="wide")
st.title("🛒 Shopping List")

# ---- Generate a new list from a plan ---------------------------------------

st.subheader("Generate a new shopping list")
plans = db.get_plans()
if not plans:
    st.info("Create a weekly plan first (see the Weekly Plan page).")
else:
    plan_choice = st.selectbox("From which weekly plan?", [p["name"] for p in plans])
    if st.button("Create shopping list"):
        plan = next(p for p in plans if p["name"] == plan_choice)
        list_id = db.create_shopping_list(plan["id"])
        st.session_state["active_list_id"] = list_id
        st.success(f"Created shopping list from '{plan_choice}'.")
        st.rerun()

st.divider()

# ---- Pick which list to view -----------------------------------------------

lists = db.get_lists()
if not lists:
    st.info("No shopping lists yet.")
    st.stop()

st.subheader("View a shopping list")
labels = [f"#{l['id']} — {l['plan_name'] or '(plan deleted)'} — {l['status']}" for l in lists]
default_idx = 0
if "active_list_id" in st.session_state:
    ids = [l["id"] for l in lists]
    if st.session_state["active_list_id"] in ids:
        default_idx = ids.index(st.session_state["active_list_id"])

picked_label = st.selectbox("Shopping lists", labels, index=default_idx)
active_list = lists[labels.index(picked_label)]
list_id = active_list["id"]
is_done = active_list["status"] == "done"

items = db.get_list_items(list_id)

if not items:
    st.info("This list is empty.")
else:
    # Group by shop (in SHOPS order), then by section (in SECTIONS order).
    # get_list_items() already returns them pre-sorted, so we just need to
    # detect where each new shop/section heading starts.
    current_shop = None
    current_section = None
    for item in items:
        if item["shop"] != current_shop:
            current_shop = item["shop"]
            current_section = None
            st.markdown(f"### {current_shop}")
        if item["section"] != current_section:
            current_section = item["section"]
            st.markdown(f"**{current_section}**")

        c1, c2, c3, c4 = st.columns([0.5, 3, 1.5, 1])
        checked = c1.checkbox(
            "", value=bool(item["checked"]), key=f"chk_{item['id']}", disabled=is_done
        )
        if checked != bool(item["checked"]):
            db.update_list_item(item["id"], checked=checked)
            st.rerun()

        label = f"~~{item['name']}~~" if checked else item["name"]
        c2.write(label)

        if is_done:
            c3.write(f"{db.format_quantity(item['quantity'])} {item['unit']}")
        else:
            new_qty = c3.number_input(
                "Qty", value=float(item["quantity"]), min_value=0.0, step=0.1,
                key=f"editqty_{item['id']}", label_visibility="collapsed",
            )
            if new_qty != item["quantity"]:
                db.update_list_item(item["id"], quantity=round(new_qty, 1))
                st.rerun()

        if not is_done:
            if c4.button("🗑️", key=f"delitem_{item['id']}"):
                db.delete_list_item(item["id"])
                st.rerun()

st.divider()

# ---- Editing controls: add items, mark done --------------------------------

if not is_done:
    st.subheader("Add an item to this list")
    typed = st.text_input("Ingredient name", key="add_to_list_search")
    if typed.strip():
        matches = db.search_ingredients(typed.strip())
        if matches:
            names = [m["name"] for m in matches]
            picked = st.selectbox("Matches", names, key="list_match_pick")
            picked_ing = next(m for m in matches if m["name"] == picked)
            qty = st.number_input("Quantity", min_value=0.1, value=1.0, step=0.1, key="list_add_qty")
            if st.button("Add to list"):
                db.add_list_item(
                    list_id, picked_ing["name"], round(qty, 1),
                    picked_ing["unit"], picked_ing["section"], picked_ing["shop"],
                )
                st.rerun()
        else:
            st.write(f"No ingredient named '{typed}' in storage — add it on the Ingredients page first, "
                      "or add it here as a one-off:")
            c1, c2, c3, c4 = st.columns(4)
            unit = c1.selectbox("Unit", db.UNITS, key="list_new_unit")
            section = c2.selectbox("Section", db.SECTIONS, key="list_new_section")
            shop = c3.selectbox("Shop", db.SHOPS, key="list_new_shop")
            qty = c4.number_input("Quantity", min_value=0.1, value=1.0, step=0.1, key="list_new_qty")
            if st.button("Add one-off item to list"):
                db.add_list_item(list_id, typed, round(qty, 1), unit, section, shop)
                st.rerun()

    st.divider()
    if st.button("✅ Done editing", type="primary"):
        db.mark_list_done(list_id)
        st.rerun()
else:
    st.success("This list is marked Done — editing is locked.")
    if st.button("Reopen for editing"):
        db.reopen_list(list_id)
        st.rerun()

st.divider()

# ---- Share as a checklist in another app -----------------------------------

st.subheader("Share")

target_app = st.radio(
    "Which app are you pasting into?",
    ["Apple Notes", "Google Keep"],
    horizontal=True,
)

if target_app == "Apple Notes":
    st.caption(
        "Notes' checkboxes are a special format only Notes itself can create — "
        "pasted text can't fake them. So: copy the text below, paste it into a "
        "new note, select all of it, then tap the checklist button (⊟) in the "
        "Notes formatting bar. Every line turns into a real, tappable checkbox "
        "that the person you share the note with can also check off. Note: "
        "the shop and section headings become checkboxes too (there's no way "
        "around that when converting a whole block at once) — just leave "
        "those ones unticked."
    )
else:
    st.caption(
        "In Google Keep: start a new note and tap the checklist icon (☑) "
        "*first* — before pasting anything. With an empty checklist item "
        "already active, pasting the text below auto-splits it into one "
        "checkbox per line, no extra conversion step needed. Keep works on "
        "iPhone, Android, and the web, so it's a good pick if the person "
        "you're sharing with doesn't use an iPhone. Share it to them via the "
        "collaborator icon (adds their Google account) so you both see "
        "checkbox changes live. Note: the shop and section headings become "
        "checkboxes too — just leave those ones unticked."
    )

# Grouped by shop (written once), then by section underneath, items indented.
# No fake checkbox glyphs here (e.g. "☐") -- those are just inert text
# characters and can't be made tappable; real checkboxes only come from
# Notes'/Keep's own checklist conversion after pasting, which is why the
# instructions above walk through that step.
lines = []
current_shop = None
current_section = None
for item in items:
    if item["shop"] != current_shop:
        current_shop = item["shop"]
        current_section = None
        if lines:
            lines.append("")
        lines.append(current_shop.upper())
    if item["section"] != current_section:
        current_section = item["section"]
        lines.append(f"  {current_section}")
    prefix = "(bought) " if item["checked"] else ""
    lines.append(f"    {prefix}{item['name']} — {db.format_quantity(item['quantity'])} {item['unit']}")

share_text = "\n".join(lines)

# st.code()'s copy button uses the browser's JS clipboard API, which only
# works over https:// or localhost -- it's silently blocked when the app is
# opened over plain http:// on your phone's local network. st.text_area is
# natively selectable (tap-and-hold -> Select All -> Copy) regardless of
# http vs https, so it works consistently on mobile.
st.text_area(
    "Tap and hold to select, then copy",
    value=share_text or "(list is empty)",
    height=300,
)
