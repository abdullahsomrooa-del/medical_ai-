import streamlit as st
import pandas as pd
from datetime import datetime, date, timedelta
from fpdf import FPDF
from ai_engine import get_medicine_details

st.set_page_config(page_title="Smart Medical Store POS & AI", page_icon="🏥", layout="wide")

# --- SAMPLE INVENTORY (Session State mein store taake stock deduct ho sake) ---
if "inventory" not in st.session_state:
    today = date.today()
    st.session_state.inventory = [
        {"id": 101, "name": "Panadol 500mg", "batch": "B-001", "qty": 50, "price": 35.0, "expiry": today + timedelta(days=180)},
        {"id": 102, "name": "Augmentin 625mg", "batch": "B-002", "qty": 20, "price": 450.0, "expiry": today + timedelta(days=45)},
        {"id": 103, "name": "Brufen 400mg", "batch": "B-003", "qty": 8, "price": 60.0, "expiry": today + timedelta(days=200)},
        {"id": 104, "name": "Risek 20mg", "batch": "B-004", "qty": 30, "price": 320.0, "expiry": today - timedelta(days=10)}, # EXPIRED
        {"id": 105, "name": "Flagyl 400mg", "batch": "B-005", "qty": 40, "price": 45.0, "expiry": today + timedelta(days=120)},
    ]

if "cart" not in st.session_state:
    st.session_state.cart = []

# --- PDF RECEIPT GENERATOR FUNCTION ---
def generate_pdf_receipt(customer_name, cart_items, grand_total):
    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Arial", "B", 16)
    pdf.cell(0, 10, "SMART MEDICAL STORE - INVOICE", ln=True, align="C")
    
    pdf.set_font("Arial", "", 11)
    pdf.cell(0, 8, f"Date: {datetime.now().strftime('%Y-%m-%d %H:%M')}", ln=True)
    pdf.cell(0, 8, f"Customer: {customer_name if customer_name else 'Walk-in Customer'}", ln=True)
    pdf.ln(5)
    
    # Table Header
    pdf.set_font("Arial", "B", 11)
    pdf.cell(80, 8, "Medicine", border=1)
    pdf.cell(30, 8, "Qty", border=1, align="C")
    pdf.cell(40, 8, "Unit Price", border=1, align="R")
    pdf.cell(40, 8, "Total", border=1, align="R", ln=True)
    
    # Table Rows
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

# --- SIDEBAR NAVIGATION ---
with st.sidebar:
    st.title("🏥 Pharmacy Navigation")
    page = st.radio("Select Module:", ["🧾 POS Billing & Inventory", "💊 AI Medicine Engine"])
    st.divider()
    api_key = st.text_input("🔑 Gemini API Key", type="password")

# ==========================================
# MODULE 1: POS BILLING & LIVE INVENTORY
# ==========================================
if page == "🧾 POS Billing & Inventory":
    st.title("🧾 Point of Sale (POS) & Billing")
    
    col_left, col_right = st.columns([1.2, 1])
    
    with col_left:
        st.subheader("1. Select Medicine for Customer")
        med_names = [m["name"] for m in st.session_state.inventory]
        selected_name = st.selectbox("Choose Medicine:", med_names)
        
        # Selected medicine details nikalna
        med_obj = next(m for m in st.session_state.inventory if m["name"] == selected_name)
        is_expired = med_obj["expiry"] < date.today()
        
        # Status info dikhana
        c1, c2, c3 = st.columns(3)
        c1.metric("Available Stock", f"{med_obj['qty']} units")
        c2.metric("Unit Price", f"Rs. {med_obj['price']}")
        c3.metric("Expiry Date", str(med_obj['expiry']))
        
        if is_expired:
            st.error("🚫 BLOCKED: Yeh dawai EXPIRED ho chuki hai! Isay sale nahi kiya ja sakta.")
        elif med_obj["qty"] == 0:
            st.warning("⚠️ Out of Stock!")
        else:
            buy_qty = st.number_input("Quantity to Sell:", min_value=1, max_value=med_obj["qty"], value=1)
            if st.button("➕ Add to Bill Cart", type="primary"):
                # Cart mein add karna
                st.session_state.cart.append({
                    "id": med_obj["id"],
                    "name": med_obj["name"],
                    "qty": buy_qty,
                    "price": med_obj["price"],
                    "total": buy_qty * med_obj["price"]
                })
                st.success(f"{buy_qty}x {med_obj['name']} added to cart!")

        st.divider()
        st.subheader("📦 Live Inventory Status")
        df_inv = pd.DataFrame(st.session_state.inventory)
        st.dataframe(df_inv, use_container_width=True, hide_index=True)

    with col_right:
        st.subheader("2. Customer Bill / Cart")
        customer_name = st.text_input("Customer Name (Optional):", placeholder="e.g., Ali Khan")
        
        if not st.session_state.cart:
            st.info("Cart abhi khali hai. Baayein taraf se medicines add karein.")
        else:
            df_cart = pd.DataFrame(st.session_state.cart)
            st.table(df_cart[["name", "qty", "price", "total"]])
            
            grand_total = sum(item["total"] for item in st.session_state.cart)
            st.markdown(f"### 💰 Grand Total: **Rs. {grand_total:,.2f}**")
            
            b1, b2 = st.columns(2)
            with b1:
                if st.button("✅ Complete Sale & Deduct Stock", type="primary"):
                    # Inventory se stock minus karna
                    for cart_item in st.session_state.cart:
                        for inv_item in st.session_state.inventory:
                            if inv_item["id"] == cart_item["id"]:
                                inv_item["qty"] -= cart_item["qty"]
                    
                    pdf_bytes = generate_pdf_receipt(customer_name, st.session_state.cart, grand_total)
                    st.session_state.last_receipt = pdf_bytes
                    st.session_state.cart = [] # Cart khali karna
                    st.rerun()
            with b2:
                if st.button("🗑️ Clear Cart"):
                    st.session_state.cart = []
                    st.rerun()
                    
        # Receipt Download Button (Sale complete hone ke baad)
        if "last_receipt" in st.session_state:
            st.success("🎉 Sale Mukammal! Stock update ho gaya hai.")
            st.download_button(
                label="📄 Download PDF Customer Receipt",
                data=st.session_state.last_receipt,
                file_name=f"Receipt_{datetime.now().strftime('%H%M%S')}.pdf",
                mime="application/pdf"
            )

# ==========================================
# MODULE 2: AI MEDICINE ENGINE (DAY 4)
# ==========================================
elif page == "💊 AI Medicine Engine":
    st.title("💊 AI Medicine Details Engine")
    med_input = st.text_input("Enter Medicine Name:", placeholder="e.g., Panadol, Augmentin, Risek")
    if st.button("🔍 Fetch AI Medicine Card", type="primary"):
        if not med_input or not api_key:
            st.error("Medicine ka naam aur sidebar mein API Key darj karein.")
        else:
            with st.spinner("Fetching details..."):
                result = get_medicine_details(med_input, api_key)
                if isinstance(result, str):
                    st.error(result)
                else:
                    st.success(f"**{result.medicine_name}**")
                    c1, c2 = st.columns(2)
                    c1.info(f"**🧪 Active Formula:**\n{result.active_formula}")
                    c1.success(f"**🩺 Primary Use:**\n{result.primary_use}")
                    c2.warning(f"**📦 Storage:**\n{result.storage_instructions}")
                    c2.error(f"**⚠️ Side Effects:**\n" + "\n".join([f"- {s}" for s in result.common_side_effects]))
