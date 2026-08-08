"""
Weekly plan: pick from EXISTING meals only (per spec -- you can't invent a
meal from inside the plan screen, you have to go create it on the Meals page
first). Each plan is a name + a set of meals, and the same meal can be added
more than once (e.g. cooking Tomato Pasta twice this week) via a count.
"""

import streamlit as st
import db

st.set_page_config(page_title="Weekly Plan", page_icon="📅", layout="wide")
st.title("📅 Weekly Plan")

meals = db.get_meals()

# session_state holds the plan being built before it's saved:
# {meal_id: count}
if "plan_builder" not in st.session_state:
    st.session_state.plan_builder = {}

st.subheader("Create a new weekly plan")

if not meals:
    st.info("You need to create at least one meal first (see the Meals page).")
    st.stop()

plan_name = st.text_input("Plan name", placeholder="e.g. Week of Aug 10")

st.write("**Add meals to the plan:**")
c1, c2, c3 = st.columns([2, 1, 1])
meal_choice = c1.selectbox("Meal", [m["name"] for m in meals], key="plan_meal_choice")
count = c2.number_input("Times this week", min_value=1, value=1, step=1, key="plan_meal_count")
c3.write("")  # spacing so the button lines up with the inputs
c3.write("")
if c3.button("➕ Add to plan"):
    chosen_meal = next(m for m in meals if m["name"] == meal_choice)
    st.session_state.plan_builder[chosen_meal["id"]] = (
        st.session_state.plan_builder.get(chosen_meal["id"], 0) + count
    )

# ---- Show what's in the plan so far, before saving -------------------------

if st.session_state.plan_builder:
    st.write("**Meals in this plan so far:**")
    meals_by_id = {m["id"]: m["name"] for m in meals}
    for meal_id, cnt in list(st.session_state.plan_builder.items()):
        row1, row2, row3 = st.columns([3, 1, 1])
        row1.write(meals_by_id.get(meal_id, "(deleted meal)"))
        new_cnt = row2.number_input(
            "Count", min_value=1, value=cnt, step=1,
            key=f"builder_count_{meal_id}", label_visibility="collapsed",
        )
        st.session_state.plan_builder[meal_id] = new_cnt
        if row3.button("Remove", key=f"builder_remove_{meal_id}"):
            del st.session_state.plan_builder[meal_id]
            st.rerun()

    if st.button("Save weekly plan", type="primary"):
        if not plan_name.strip():
            st.error("Give the plan a name.")
        else:
            meal_counts = list(st.session_state.plan_builder.items())
            db.add_plan(plan_name, meal_counts)
            st.session_state.plan_builder = {}
            st.success(f"Saved plan '{plan_name}'.")
            st.rerun()
else:
    st.caption("No meals added yet — pick one above and click 'Add to plan'.")

st.divider()
st.subheader("Existing plans")

plans = db.get_plans()
if not plans:
    st.info("No weekly plans yet.")
else:
    for plan in plans:
        plan_meals = db.get_plan_meals(plan["id"])
        total_meal_count = sum(m["count"] for m in plan_meals)
        with st.expander(f"{plan['name']}  ({total_meal_count} meal-servings)"):
            for m in plan_meals:
                suffix = f"  ×{m['count']}" if m["count"] > 1 else ""
                st.write(f"- {m['name']}{suffix}")
            if st.button("🗑️ Delete plan", key=f"delplan_{plan['id']}"):
                db.delete_plan(plan["id"])
                st.rerun()
