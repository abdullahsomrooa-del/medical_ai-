import streamlit as st
import pandas as pd
import plotly.express as px
from datetime import datetime, date
from fpdf import FPDF
from database import init_db, get_all_medicines, add_medicine, delete_medicine, record_sale, get_sales_history
from ai_engine import get_medicine_details

# Initialize SQLite Database
init_db()

st.set_page_config(page_title="Smart Medical Inventory & POS", page_icon="🏥", layout="wide")

# --- SESSION STATE INITIALIZATION ---
if "logged_in" not in st.session_state:
    st.session_state.logged_in = False
    st.session_state.role = None
if "cart" not in st.session_state:
    st.session_state.cart = []

# --- PDF RECEIPT GENERATOR ---
def generate_pdf_receipt(customer_name, cart_items, grand_total):
    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Arial", "B", 16)
    pdf.cell(0, 10, "SMART MEDICAL STORE - INVOICE", ln=True, align="C")
    pdf.set_font("Arial", "", 11)
    pdf.cell(0, 8, f"Date: {datetime.now().strftime('%Y-%m-%d %H:%M')}", ln=True)
    pdf.cell(0, 8, f"Customer: {customer_name if customer_name else 'Walk-in Customer'}", ln=True)
    pdf.ln(5)
    pdf.set_font("Arial", "B", 11)
    pdf.cell(80, 8, "Medicine", border=1)
    pdf.cell(30, 8, "Qty", border=1, align="C")
    pdf.cell(40, 8, "Unit Price", border=1, align="R")
    pdf.cell(40, 8, "Total", border=1, align="R", ln=True)
    pdf.set_font("Arial", "", 11)
    for item in cart_items:
        pdf.cell(80, 8, item["name"], border=1)
        pdf.cell(30, 8, str(item["qty"]), border=1, align="C")
        pdf.cell(40, 8, f"Rs. {item['price']:.2f}", border=1, align="R")
        pdf.cell(40, 8, f"Rs. {item['total']:.2f}", border=1, align="R", ln=True)
    pdf.set_font("Arial", "B", 12)
    pdf.cell(150, 10, "GRAND TOTAL:", border=1, align="R")
    pdf.cell(40, 10, f"Rs. {grand_total:.2f}", border=1, align="R", ln=True)
    return bytes(pdf.output())

# ==========================================
# ROLE-BASED LOGIN SCREEN
# ==========================================
if not st.session_state.logged_in:
    st.title("🏥 Smart Medical Store Management System")
    st.subheader("🔐 Role-Based Login Portal")
    
    col1, _ = st.columns([1, 1.5])
    with col1:
        role_choice = st.selectbox("Select Role:", ["Admin", "Pharmacist / Staff"])
        username = st.text_input("Username:", placeholder="admin or staff")
        password = st.text_input("Password:", type="password", placeholder="1234")
        
        st.caption("💡 Demo Credentials: **admin / 1234** (Full Access) | **staff / 1234** (POS & AI Lookup)")
        
        if st.button("Login", type="primary"):
            if (role_choice == "Admin" and username == "admin" and password == "1234") or \
               (role_choice == "Pharmacist / Staff" and username == "staff" and password == "1234"):
                st.session_state.logged_in = True
                st.session_state.role = role_choice
                st.rerun()
            else:
                st.error("❌ Invalid Username or Password!")
    st.stop()

# ==========================================
# SIDEBAR NAVIGATION (AFTER LOGIN)
# ==========================================
with st.sidebar:
    st.title("🏥 Smart Pharmacy")
    st.success(f"Logged in as: **{st.session_state.role}**")
    
    if st.session_state.role == "Admin":
        menu = ["📊 Dashboard & Alerts", "🧾 POS Billing", "📦 Manage Inventory", "💊 AI Medicine Engine", "📈 Analytics & Exports"]
    else:
        menu = ["🧾 POS Billing", "💊 AI Medicine Engine"]
        
    page = st.radio("Navigation:", menu)
    st.divider()
    api_key = st.text_input("🔑 Gemini API Key", type="password")
    
    if st.button("🚪 Logout"):
        st.session_state.logged_in = False
        st.session_state.role = None
        st.rerun()

meds = get_all_medicines()
today = date.today()

# Helper function for status calculation
def get_status(expiry_str):
    exp_date = datetime.strptime(expiry_str, "%Y-%m-%d").date()
    days_left = (exp_date - today).days
    if days_left < 0:
        return "🔴 Expired"
    elif days_left <= 60:
        return "🟡 Expiring Soon"
    return "🟢 Safe"

# ==========================================
# 1. DASHBOARD & SMART ALERTS
# ==========================================
if page == "📊 Dashboard & Alerts":
    st.title("📊 Pharmacy Command Dashboard")
    
    df = pd.DataFrame(meds)
    df["Status"] = df["expiry_date"].apply(get_status)
    df["Stock Value"] = df["quantity"] * df["unit_price"]
    
    expired_df = df[df["Status"] == "🔴 Expired"]
    expiring_df = df[df["Status"] == "🟡 Expiring Soon"]
    low_stock_df = df[df["quantity"] < 10]
    
    # Top KPI Metrics
    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Total Medicines", len(df))
    k2.metric("Total Stock Value", f"Rs. {df['Stock Value'].sum():,.0f}")
    k3.metric("🔴 Expired Batches", len(expired_df))
    k4.metric("⚠️ Low Stock (<10)", len(low_stock_df))
    
    st.divider()
    c1, c2 = st.columns(2)
    with c1:
        st.subheader("🚨 Expiry Alerts (Expired & Within 60 Days)")
        alerts_df = df[df["Status"] != "🟢 Safe"][["name", "batch_no", "expiry_date", "Status"]]
        st.dataframe(alerts_df, use_container_width=True, hide_index=True)
    with c2:
        st.subheader("📉 Low Stock Warnings (< 10 Units)")
        st.dataframe(low_stock_df[["name", "batch_no", "quantity", "category"]], use_container_width=True, hide_index=True)

# ==========================================
# 2. POS BILLING SYSTEM
# ==========================================
elif page == "🧾 POS Billing":
    st.title("🧾 Point of Sale (POS) & Billing")
    col_left, col_right = st.columns([1.2, 1])
    
    with col_left:
        med_names = [f"{m['name']} ({m['batch_no']})" for m in meds]
        selected_label = st.selectbox("Select Medicine:", med_names)
        med_obj = next(m for m in meds if f"{m['name']} ({m['batch_no']})" == selected_label)
        
        exp_date = datetime.strptime(med_obj["expiry_date"], "%Y-%m-%d").date()
        is_expired = exp_date < today
        
        c1, c2, c3 = st.columns(3)
        c1.metric("In Stock", f"{med_obj['quantity']} units")
        c2.metric("Price", f"Rs. {med_obj['unit_price']}")
        c3.metric("Expiry", med_obj['expiry_date'])
        
        if is_expired:
            st.error("🚫 BLOCKED: Yeh batch EXPIRED hai! Sale mumkin nahi.")
        elif med_obj["quantity"] <= 0:
            st.warning("⚠️ Out of Stock!")
        else:
            buy_qty = st.number_input("Quantity:", min_value=1, max_value=med_obj["quantity"], value=1)
            if st.button("➕ Add to Cart", type="primary"):
                st.session_state.cart.append({
                    "id": med_obj["id"],
                    "name": med_obj["name"],
                    "qty": buy_qty,
                    "price": med_obj["unit_price"],
                    "total": buy_qty * med_obj["unit_price"]
                })
                st.success("Added to bill!")

    with col_right:
        st.subheader("Customer Receipt Cart")
        customer_name = st.text_input("Customer Name:", placeholder="Walk-in Customer")
        if st.session_state.cart:
            df_cart = pd.DataFrame(st.session_state.cart)
            st.table(df_cart[["name", "qty", "price", "total"]])
            grand_total = sum(i["total"] for i in st.session_state.cart)
            st.markdown(f"### 💰 Grand Total: **Rs. {grand_total:,.2f}**")
            
            b1, b2 = st.columns(2)
            with b1:
                if st.button("✅ Confirm Sale", type="primary"):
                    record_sale(customer_name, st.session_state.cart, datetime.now().strftime("%Y-%m-%d %H:%M"))
                    st.session_state.last_receipt = generate_pdf_receipt(customer_name, st.session_state.cart, grand_total)
                    st.session_state.cart = []
                    st.rerun()
            with b2:
                if st.button("🗑️ Clear"):
                    st.session_state.cart = []
                    st.rerun()
                    
        if "last_receipt" in st.session_state:
            st.success("Sale recorded in SQLite Database!")
            st.download_button("📄 Download PDF Receipt", st.session_state.last_receipt, "Invoice.pdf", "application/pdf")

# ==========================================
# 3. MANAGE INVENTORY (CRUD)
# ==========================================
elif page == "📦 Manage Inventory":
    st.title("📦 Medicine Inventory Management")
    
    with st.expander("➕ Add New Medicine Batch", expanded=False):
        with st.form("add_med_form"):
            c1, c2, c3 = st.columns(3)
            name = c1.text_input("Medicine Name*")
            batch = c2.text_input("Batch Number*")
            category = c3.selectbox("Category", ["Analgesic", "Antibiotic", "Painkiller", "Gastro", "Pediatric", "Multivitamin", "Other"])
            qty = c1.number_input("Quantity*", min_value=1, value=50)
            price = c2.number_input("Unit Price (Rs.)*", min_value=1.0, value=100.0)
            expiry = c3.date_input("Expiry Date*", min_value=today)
            
            if st.form_submit_button("Save Medicine"):
                if name and batch:
                    ok, msg = add_medicine(name, batch, category, qty, price, expiry)
                    if ok:
                        st.success(msg)
                        st.rerun()
                    else:
                        st.error(msg)
                else:
                    st.warning("Please fill all required fields.")

    df = pd.DataFrame(meds)
    df["Status"] = df["expiry_date"].apply(get_status)
    st.dataframe(df, use_container_width=True, hide_index=True)
    
    del_id = st.number_input("Enter Medicine ID to Delete:", min_value=1, step=1)
    if st.button("🗑️ Delete Medicine"):
        delete_medicine(del_id)
        st.success(f"ID {del_id} deleted.")
        st.rerun()

# ==========================================
# 4. AI MEDICINE ENGINE
# ==========================================
elif page == "💊 AI Medicine Engine":
    st.title("💊 AI Pharmaceutical Reference Engine")
    med_input = st.text_input("Enter Medicine Name:", placeholder="e.g., Panadol, Augmentin, Risek")
    if st.button("🔍 Get AI Info", type="primary"):
        if not med_input or not api_key:
            st.error("Please enter medicine name and Gemini API Key in sidebar.")
        else:
            with st.spinner("Analyzing..."):
                res = get_medicine_details(med_input, api_key)
                if isinstance(res, str):
                    st.error(res)
                else:
                    st.success(f"**{res.medicine_name}**")
                    c1, c2 = st.columns(2)
                    c1.info(f"**🧪 Formula:**\n{res.active_formula}")
                    c1.success(f"**🩺 Uses:**\n{res.primary_use}")
                    c2.warning(f"**📦 Storage:**\n{res.storage_instructions}")
                    c2.error(f"**⚠️ Side Effects:**\n" + "\n".join([f"- {s}" for s in res.common_side_effects]))

# ==========================================
# 5. ANALYTICS & CSV EXPORTS
# ==========================================
elif page == "📈 Analytics & Exports":
    st.title("📈 Visual Analytics & Audit Reports")
    df = pd.DataFrame(meds)
    df["Total Value"] = df["quantity"] * df["unit_price"]
    
    c1, c2 = st.columns(2)
    with c1:
        fig_cat = px.pie(df, names="category", values="Total Value", title="Stock Valuation by Category")
        st.plotly_chart(fig_cat, use_container_width=True)
    with c2:
        fig_qty = px.bar(df, x="name", y="quantity", color="category", title="Current Stock Levels")
        st.plotly_chart(fig_qty, use_container_width=True)
        
    st.divider()
    st.subheader("📥 Export Audit Reports (CSV)")
    csv_inv = df.to_csv(index=False).encode("utf-8")
    st.download_button("⬇️ Download Full Inventory Report (CSV)", csv_inv, "Inventory_Audit.csv", "text/csv")
    
    sales_data = get_sales_history()
    if sales_data:
        df_sales = pd.DataFrame(sales_data)
        st.subheader("🧾 Recent Sales History")
        st.dataframe(df_sales, use_container_width=True, hide_index=True)
