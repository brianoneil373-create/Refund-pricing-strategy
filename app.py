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
# "Reset to defaults"). After that, prices live in bundle_prices.json, which
# is created/updated from the "Update Bundle Prices" page.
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
                return json.load(f)
        except (json.JSONDecodeError, OSError):
            st.warning("Could not read bundle_prices.json, using default prices.")
    return json.loads(json.dumps(DEFAULT_BUNDLES))


def save_bundles(bundles):
    with open(PRICES_FILE, "w", encoding="utf-8") as f:
        json.dump(bundles, f, ensure_ascii=False, indent=2)


def clear_editor_state():
    for key in list(st.session_state.keys()):
        if key.startswith("editor_"):
            del st.session_state[key]


def get_admin_password():
    """Optional password: set ADMIN_PASSWORD in .streamlit/secrets.toml."""
    try:
        return st.secrets["ADMIN_PASSWORD"]
    except Exception:
        return None


# ---------------------------------------------------------------------------
# Page: Price editor
# ---------------------------------------------------------------------------
def price_editor_page(bundles):
    st.title("⚙️ Update Bundle Prices")
    st.markdown("Edit the base price of each item, then press **Save prices**.")

    password = get_admin_password()
    if password:
        entered = st.text_input("Admin password", type="password")
        if entered != password:
            st.info("Enter the admin password to edit prices.")
            return

    if "flash" in st.session_state:
        st.success(st.session_state.pop("flash"))

    bundle_name = st.selectbox("Bundle:", options=list(bundles.keys()))
    items = bundles[bundle_name]

    df = pd.DataFrame({
        "Item Name": list(items.keys()),
        "Base Price (EGP)": list(items.values()),
    })

    edited_df = st.data_editor(
        df,
        hide_index=True,
        use_container_width=True,
        disabled=["Item Name"],
        key=f"editor_{bundle_name}",
        column_config={
            "Base Price (EGP)": st.column_config.NumberColumn(
                min_value=0.0, step=0.5, format="%.2f", required=True
            )
        },
    )

    st.caption(f"Current bundle total: EGP {edited_df['Base Price (EGP)'].sum():,.2f}")

    col1, col2 = st.columns(2)

    if col1.button("💾 Save prices", type="primary"):
        if edited_df["Base Price (EGP)"].isna().any() or (edited_df["Base Price (EGP)"] < 0).any():
            st.error("All prices must be filled in and cannot be negative.")
        else:
            bundles[bundle_name] = {
                row["Item Name"]: float(row["Base Price (EGP)"])
                for _, row in edited_df.iterrows()
            }
            try:
                save_bundles(bundles)
            except OSError as e:
                st.error(f"Could not save prices: {e}")
            else:
                clear_editor_state()
                st.session_state["flash"] = f"Prices for '{bundle_name}' saved."
                st.rerun()

    if col2.button("↩️ Reset all to defaults"):
        try:
            save_bundles(DEFAULT_BUNDLES)
        except OSError as e:
            st.error(f"Could not reset prices: {e}")
        else:
            clear_editor_state()
            st.session_state["flash"] = "All bundle prices were reset to the defaults."
            st.rerun()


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
page = st.sidebar.radio("Menu", ["Refund Calculator", "Update Bundle Prices"])
bundles = load_bundles()

if page == "Refund Calculator":
    calculator_page(bundles)
else:
    price_editor_page(bundles)
