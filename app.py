import json
from pathlib import Path

import pandas as pd
import streamlit as st

# Set page title and layout
st.set_page_config(
    page_title="Bundle Refund Calculator",
    page_icon="📦",
    layout="centered"
)

# ---------------------------------------------------------------------------
# Bundle data (EGP)
# ---------------------------------------------------------------------------
# DEFAULT_BUNDLES is only used the first time the app runs (or when you press
# "Reset all to defaults"). After that, prices live in bundle_prices.json, which
# is created/updated from the "Manage Bundles" page.
PRICES_FILE = Path(__file__).parent / "bundle_prices.json"

DEFAULT_BUNDLES = {
    "The Ultimate Grooming Bundle": {
        "ماكينة حلاقة تريمايز للرجال": 3099.00,
        "تريمايز جل الاستحمام": 349.00,
        "مزيل رائحة العرق من تريمايز": 349.00,
        "تريمايز غسول المناطق الحساسة": 349.00,
    },
    "The Full Routine Bundle": {
        "تريمايز جل الاستحمام": 333.00,
        "مزيل رائحة العرق من تريمايز": 333.00,
        "تريمايز غسول المناطق الحساسة": 333.00,
    },
    "Intimate Bundle": {
        "مزيل رائحة العرق من تريمايز": 374.50,
        "تريمايز غسول المناطق الحساسة": 374.50,
    },
    "The Intimate Care Kit": {
        "ماكينة حلاقة تريمايز للرجال": 3132.3333333333335,
        "مزيل رائحة العرق من تريمايز": 382.3333333333333,
        "تريمايز غسول المناطق الحساسة": 382.3333333333333,
    },
}

DISCOUNT_OPTIONS = {
    "0%": 0.00,
    "5%": 0.05,
    "10%": 0.10,
    "25%": 0.25,
    "50%": 0.50,
}


def load_bundles():
    """Load prices from the JSON file, falling back to the defaults."""
    if PRICES_FILE.exists():
        try:
            with open(PRICES_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
            if data:
                return data
        except (json.JSONDecodeError, OSError):
            st.warning("Could not read bundle_prices.json, using default prices.")
    return json.loads(json.dumps(DEFAULT_BUNDLES))


def save_bundles(bundles):
    with open(PRICES_FILE, "w", encoding="utf-8") as f:
        json.dump(bundles, f, ensure_ascii=False, indent=2)


def clear_editor_state():
    for key in list(st.session_state.keys()):
        if key.startswith(("editor_", "name_", "new_bundle_name", "confirm_")):
            del st.session_state[key]


def get_admin_password():
    """Optional password: set ADMIN_PASSWORD in .streamlit/secrets.toml."""
    try:
        return st.secrets["ADMIN_PASSWORD"]
    except Exception:
        return None


# ---------------------------------------------------------------------------
# Page: Manage bundles (edit / add / delete)
# ---------------------------------------------------------------------------
ITEM_COLUMNS = {
    "Item Name": st.column_config.TextColumn("Item Name"),
    "Base Price (EGP)": st.column_config.NumberColumn(
        "Base Price (EGP)", min_value=0.0, step=0.5, format="%.2f"
    ),
}


def clean_items_df(df):
    """Drop blank rows, validate the rest. Returns (items_dict, error_message)."""
    items = {}
    for _, row in df.iterrows():
        name = row["Item Name"]
        price = row["Base Price (EGP)"]
        name_blank = pd.isna(name) or str(name).strip() == ""
        price_blank = pd.isna(price)
        if name_blank and price_blank:
            continue  # fully empty row, ignore it
        if name_blank:
            return None, "Every item needs a name."
        name = str(name).strip()
        if price_blank:
            return None, f"Please enter a price for '{name}'."
        if price < 0:
            return None, f"The price for '{name}' cannot be negative."
        if name in items:
            return None, f"The item name '{name}' appears more than once."
        items[name] = float(price)
    if not items:
        return None, "A bundle needs at least one item."
    return items, None


def persist(bundles, message):
    """Save to disk, clear editor state, show a message after the rerun."""
    try:
        save_bundles(bundles)
    except OSError as e:
        st.error(f"Could not save: {e}")
        return
    clear_editor_state()
    st.session_state["flash"] = message
    st.rerun()


def edit_bundle_tab(bundles):
    bundle_name = st.selectbox("Bundle:", options=list(bundles.keys()), key="edit_bundle_select")
    items = bundles[bundle_name]

    new_name = st.text_input("Bundle name", value=bundle_name, key=f"name_{bundle_name}")

    df = pd.DataFrame({
        "Item Name": list(items.keys()),
        "Base Price (EGP)": list(items.values()),
    })
    st.caption("Edit prices or names directly. Use the empty row at the bottom to add an item; "
               "select a row and press Delete to remove it.")
    edited_df = st.data_editor(
        df,
        hide_index=True,
        num_rows="dynamic",
        use_container_width=True,
        column_config=ITEM_COLUMNS,
        key=f"editor_{bundle_name}",
    )
    st.caption(f"Bundle total: EGP {edited_df['Base Price (EGP)'].fillna(0).sum():,.2f}")

    if st.button("💾 Save changes", type="primary", key="save_edit"):
        new_name = new_name.strip()
        new_items, error = clean_items_df(edited_df)
        if not new_name:
            st.error("The bundle needs a name.")
        elif new_name != bundle_name and new_name in bundles:
            st.error(f"A bundle called '{new_name}' already exists.")
        elif error:
            st.error(error)
        else:
            updated = {}
            for name, value in bundles.items():  # keep the original order
                if name == bundle_name:
                    updated[new_name] = new_items
                else:
                    updated[name] = value
            persist(updated, f"Bundle '{new_name}' saved.")


def add_bundle_tab(bundles):
    st.markdown("Enter the new bundle's name and its items with their base prices.")
    name = st.text_input("New bundle name", key="new_bundle_name")

    blank = pd.DataFrame({
        "Item Name": ["", "", ""],
        "Base Price (EGP)": [float("nan")] * 3,
    })
    edited_df = st.data_editor(
        blank,
        hide_index=True,
        num_rows="dynamic",
        use_container_width=True,
        column_config=ITEM_COLUMNS,
        key="editor_new_bundle",
    )

    if st.button("➕ Add bundle", type="primary", key="save_new"):
        name = name.strip()
        items, error = clean_items_df(edited_df)
        if not name:
            st.error("Please enter a bundle name.")
        elif name in bundles:
            st.error(f"A bundle called '{name}' already exists. Use the Edit tab to change it.")
        elif error:
            st.error(error)
        else:
            updated = dict(bundles)
            updated[name] = items
            persist(updated, f"Bundle '{name}' added.")


def delete_bundle_tab(bundles):
    st.markdown("**Delete a bundle**")
    bundle_name = st.selectbox("Bundle to delete:", options=list(bundles.keys()), key="delete_bundle_select")
    confirm = st.checkbox(f"Yes, permanently delete '{bundle_name}'", key="confirm_delete")
    if st.button("🗑️ Delete bundle", disabled=not confirm or len(bundles) <= 1):
        updated = {k: v for k, v in bundles.items() if k != bundle_name}
        persist(updated, f"Bundle '{bundle_name}' deleted.")
    if len(bundles) <= 1:
        st.caption("The last remaining bundle can't be deleted.")

    st.markdown("---")
    st.markdown("**Reset everything**")
    confirm_reset = st.checkbox("Yes, restore the original bundles and prices", key="confirm_reset")
    if st.button("↩️ Reset all to defaults", disabled=not confirm_reset):
        persist(json.loads(json.dumps(DEFAULT_BUNDLES)), "All bundles were reset to the defaults.")


def manage_bundles_page(bundles):
    st.title("⚙️ Manage Bundles")

    password = get_admin_password()
    if password:
        entered = st.text_input("Admin password", type="password")
        if entered != password:
            st.info("Enter the admin password to manage bundles.")
            return

    if "flash" in st.session_state:
        st.success(st.session_state.pop("flash"))

    tab_edit, tab_add, tab_delete = st.tabs(["✏️ Edit bundle", "➕ Add new bundle", "🗑️ Delete / Reset"])
    with tab_edit:
        edit_bundle_tab(bundles)
    with tab_add:
        add_bundle_tab(bundles)
    with tab_delete:
        delete_bundle_tab(bundles)


# ---------------------------------------------------------------------------
# Page: Refund calculator
# ---------------------------------------------------------------------------
def calculator_page(BUNDLES):
    st.title("📦 Operations Refund Calculator")
    st.markdown("Calculate customer refund amounts for bundles according to company refund policy.")

    # --- Step 1: Select Bundle ---
    selected_bundle_name = st.selectbox(
        "1. Please specify the bundle:",
        options=list(BUNDLES.keys())
    )

    bundle_items = BUNDLES[selected_bundle_name]

    # --- Step 2: Select Refund Type ---
    refund_type = st.selectbox(
        "2. Select Refund Type:",
        options=["Full Refund", "Partial Refund"]
    )

    # --- Step 3: Select Discount Percentage ---
    discount_label = st.selectbox(
        "3. Select Discount Percentage (%):",
        options=list(DISCOUNT_OPTIONS.keys())
    )
    discount_pct = DISCOUNT_OPTIONS[discount_label]

    st.markdown("---")

    # --- Step 4: Logic & Calculation ---
    if refund_type == "Full Refund":
        st.subheader("📋 Full Refund Summary")

        total_base_price = sum(bundle_items.values())
        discounted_total = total_base_price * (1 - discount_pct)

        # Fixed shipping deduction for Full Refund
        shipping_deduction = 200.00

        final_refund = discounted_total - shipping_deduction

        st.write("**Bundle Breakdown:**")
        item_rows = []
        for item_name, base_price in bundle_items.items():
            discounted_item_price = base_price * (1 - discount_pct)
            item_rows.append({
                "Item Name": item_name,
                "Base Price (EGP)": f"{base_price:.2f}",
                "After Discount (EGP)": f"{discounted_item_price:.2f}"
            })
        st.dataframe(item_rows, use_container_width=True)

        st.markdown(f"""
        * **Bundle Original Base Price:** EGP {total_base_price:,.2f}
        * **Bundle Price Paid ({discount_label} Discount):** EGP {discounted_total:,.2f}
        * **Shipping Fee Deduction:** - EGP {shipping_deduction:,.2f}
        """)

        if final_refund > 0:
            st.success(f"### 💰 Final Refund Amount: EGP {final_refund:,.2f}")
        else:
            st.warning("### 💰 Final Refund Amount: EGP 0.00 (Shipping deduction exceeds refund amount)")

    else:  # Partial Refund
        st.subheader("📋 Partial Refund Selection")

        returned_items = st.multiselect(
            "Select the item(s) returned by the customer:",
            options=list(bundle_items.keys())
        )

        if not returned_items:
            st.info("Please select at least one item being returned to calculate the partial refund.")
        else:
            partial_base_total = sum(bundle_items[item] for item in returned_items)
            partial_discounted_total = partial_base_total * (1 - discount_pct)
            shipping_deduction = 100.00

            final_refund = partial_discounted_total - shipping_deduction

            st.write("**Selected Items Refund Breakdown:**")
            item_rows = []
            for item_name in returned_items:
                base_price = bundle_items[item_name]
                discounted_price = base_price * (1 - discount_pct)
                item_rows.append({
                    "Item Name": item_name,
                    "Base Price (EGP)": f"{base_price:.2f}",
                    "Refund Amount ({})".format(discount_label): f"{discounted_price:.2f}"
                })
            st.dataframe(item_rows, use_container_width=True)

            st.markdown(f"""
            * **Subtotal for Returned Items ({discount_label} Discount):** EGP {partial_discounted_total:,.2f}
            * **Shipping Fee Deduction:** - EGP {shipping_deduction:,.2f}
            """)

            if final_refund > 0:
                st.success(f"### 💰 Final Refund Amount: EGP {final_refund:,.2f}")
            else:
                st.warning("### 💰 Final Refund Amount: EGP 0.00 (Shipping deduction exceeds item refund)")


# ---------------------------------------------------------------------------
# Navigation
# ---------------------------------------------------------------------------
page = st.sidebar.radio("Menu", ["Refund Calculator", "Manage Bundles"])
bundles = load_bundles()

if page == "Refund Calculator":
    calculator_page(bundles)
else:
    manage_bundles_page(bundles)
