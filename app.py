import streamlit as st
import pandas as pd
import numpy as np
import math
import matplotlib.pyplot as plt

st.set_page_config(page_title="Interactive Loan Calculator", page_icon="💸", layout="wide")

# --- Custom CSS for Hover Effects ---
st.markdown("""
    <style>
    /* Card-style containers */
    .stExpander, .stDataFrame, .stPlotlyChart, .stDownloadButton, .stCheckbox, .stSelectbox {
        transition: all 0.3s ease-in-out;
    }
    .stExpander:hover, .stDataFrame:hover, .stPlotlyChart:hover {
        transform: scale(1.02);
        box-shadow: 0px 4px 18px rgba(0,0,0,0.25);
        border-radius: 12px;
    }

    /* Hover for buttons */
    .stDownloadButton button:hover, .stButton button:hover {
        background-color: #4CAF50 !important;
        color: white !important;
        transform: scale(1.05);
        box-shadow: 0px 4px 12px rgba(0,0,0,0.3);
    }

    /* Sidebar hover effect */
    section[data-testid="stSidebar"] .stExpander:hover {
        background-color: rgba(76, 175, 80, 0.1);
        border-radius: 10px;
        box-shadow: inset 0px 0px 8px rgba(76,175,80,0.2);
    }

    /* Metric hover effect */
    [data-testid="stMetric"] {
        transition: transform 0.2s ease;
    }
    [data-testid="stMetric"]:hover {
        transform: scale(1.08);
        box-shadow: 0px 4px 12px rgba(0,0,0,0.25);
        border-radius: 10px;
    }
    </style>
""", unsafe_allow_html=True)

# --- Sidebar: User & Loan Inputs ---
st.sidebar.title("🔧 Configure Your Loan")

# User details
with st.sidebar.expander("👤 Borrower Details", expanded=True):
    name = st.text_input("Full Name", value="Alex Doe")
    age = st.number_input("Age", min_value=18, max_value=100, value=28, step=1)
    country = st.text_input("Country (optional)", value="India")

# Loan basics
with st.sidebar.expander("💰 Loan Basics", expanded=True):
    price = st.number_input("Asset Price / Total Cost", min_value=0.0, value=1_500_000.0, step=10_000.0, format="%.2f")
    deposit = st.number_input("Down Payment / Deposit", min_value=0.0, value=300_000.0, step=10_000.0, format="%.2f")
    principal = max(0.0, price - deposit)
    col = st.columns(2)
    with col[0]:
        annual_rate = st.number_input("Annual Interest Rate (%)", min_value=0.0, value=8.5, step=0.1, format="%.2f")
    with col[1]:
        years = st.number_input("Loan Duration (years)", min_value=0.5, value=20.0, step=0.5, format="%.1f")
    compounding = st.selectbox("Compounding Frequency", ["Monthly", "Quarterly", "Semi-Annually", "Annually"], index=0)
    periods_per_year = {"Monthly":12, "Quarterly":4, "Semi-Annually":2, "Annually":1}[compounding]
    payments_per_year = st.selectbox("Payments Per Year", [12, 26, 24, 4, 2, 1], index=0, help="12=monthly, 26=biweekly, 24=semi-monthly, etc.")

# Options
with st.sidebar.expander("🧰 Options & Extras", expanded=True):
    fixed_rate = st.toggle("Fixed Rate", value=True)
    show_amort = st.checkbox("Show amortization table", value=True)
    include_taxes_insurance = st.checkbox("Include Taxes & Insurance (escrow)", value=False)
    annual_tax_insurance = st.number_input("Annual Taxes + Insurance (if escrow)", min_value=0.0, value=0.0, step=1000.0, format="%.2f", disabled=not include_taxes_insurance)
    extra_payment = st.slider("Extra Payment per Period", min_value=0.0, max_value=50000.0, value=0.0, step=500.0)
    prepay_toggle = st.toggle("Enable One-time Prepayment", value=False)
    prepay_period = st.number_input("Prepayment Period (Nth payment)", min_value=1, value=12, step=1, disabled=not prepay_toggle)
    prepay_amount = st.number_input("Prepayment Amount", min_value=0.0, value=0.0, step=10000.0, format="%.2f", disabled=not prepay_toggle)

# --- Helper functions ---
def payment_amount(P, r_annual, n_years, m_payments):
    n = int(round(n_years * m_payments))
    if n == 0:
        return 0.0, 0
    r_period = (r_annual / 100.0) / m_payments
    if r_period == 0:
        return P / n, n
    A = P * (r_period * (1 + r_period)**n) / ((1 + r_period)**n - 1)
    return A, n

def amortization_schedule(P, r_annual, n_years, m_payments, extra=0.0, escrow_annual=0.0, prepay=None):
    A, n = payment_amount(P, r_annual, n_years, m_payments)
    escrow_per_period = escrow_annual / m_payments if escrow_annual > 0 else 0.0
    rows = []
    balance = P
    total_interest = 0.0
    total_paid = 0.0
    k = 0
    while balance > 1e-6 and k < 2_000_000:
        k += 1
        r_period = (r_annual / 100.0) / m_payments
        interest = balance * r_period
        principal_pay = min(balance, A - interest + extra)
        if A == 0 and extra == 0:
            principal_pay = balance
        balance = max(0.0, balance - principal_pay)
        prepay_now = 0.0
        if prepay and k == prepay[0] and balance > 0:
            prepay_now = min(balance, prepay[1])
            balance -= prepay_now
        period_paid = (A + extra + escrow_per_period) + prepay_now
        total_interest += interest
        total_paid += period_paid
        rows.append({
            "Payment #": k,
            "Payment": round(A, 2),
            "Extra Payment": round(extra, 2),
            "Escrow": round(escrow_per_period, 2),
            "Prepayment": round(prepay_now, 2),
            "Interest": round(interest, 2),
            "Principal": round(principal_pay + prepay_now, 2),
            "Total Paid This Period": round(period_paid, 2),
            "Remaining Balance": round(balance, 2)
        })
        if k > 100_000:
            break
    df = pd.DataFrame(rows)
    return df, total_interest, total_paid, k

# --- Calculations ---
if principal <= 0:
    st.error("Deposit must be less than the asset price to create a positive loan principal.")
    st.stop()

periodic_payment, n_periods = payment_amount(principal, annual_rate, years, payments_per_year)
prepay_tuple = (int(prepay_period), float(prepay_amount)) if prepay_toggle and prepay_amount > 0 else None
df, tot_interest, tot_paid, periods_used = amortization_schedule(
    principal, annual_rate, years, payments_per_year, 
    extra=extra_payment, escrow_annual=annual_tax_insurance if include_taxes_insurance else 0.0,
    prepay=prepay_tuple
)
months_equiv = periods_used * (12 / payments_per_year)
years_equiv = months_equiv / 12.0

# --- Header ---
st.title("💸 Interactive Loan Calculator (Hover Mode)")
st.caption("Now with hover animations for a more interactive experience.")

top = st.container()
with top:
    l, r = st.columns([2, 1])
    with l:
        st.subheader(f"Summary for {name}")
        st.write(f"**Principal**: ₹{principal:,.2f}")
        st.write(f"**Rate**: {annual_rate:.2f}% — **Duration**: {years:.1f} years")
    with r:
        st.metric("Estimated Payment", f"₹{periodic_payment:,.2f}")
        st.metric("Total Interest", f"₹{tot_interest:,.2f}")
        st.metric("Time to Payoff", f"{int(years_equiv)}y {int(round((years_equiv-int(years_equiv))*12))}m")

# --- Charts ---
st.markdown("### 📈 Visualizations")
if not df.empty:
    fig1, ax1 = plt.subplots()
    ax1.plot(df["Payment #"], df["Remaining Balance"])
    st.pyplot(fig1)

# --- Dataframes ---
st.markdown("### 🧮 Amortization Table")
st.dataframe(df, use_container_width=True, height=400)