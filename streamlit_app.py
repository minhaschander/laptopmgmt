"""
╔══════════════════════════════════════════════════════════╗
║        LAPTOP ASSET MANAGEMENT SYSTEM                   ║
║        Built for Desktop Engineers                      ║
╚══════════════════════════════════════════════════════════╝
Deploy on Streamlit Cloud — fully cloud-based, no local setup needed.
"""

import streamlit as st
import pandas as pd
import json
import io
from datetime import datetime, date, timedelta
from pathlib import Path
import uuid

# ─────────────────────────────────────────────────────────────
# PAGE CONFIG
# ─────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="Laptop Asset Manager",
    page_icon="💻",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ─────────────────────────────────────────────────────────────
# CUSTOM CSS
# ─────────────────────────────────────────────────────────────
st.markdown("""
<style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&family=JetBrains+Mono:wght@400;600&display=swap');

    html, body, [class*="css"] {
        font-family: 'Inter', sans-serif;
    }

    /* ── Sidebar ── */
    [data-testid="stSidebar"] {
        background: linear-gradient(180deg, #0f172a 0%, #1e293b 100%);
    }
    [data-testid="stSidebar"] * {
        color: #e2e8f0 !important;
    }

    /* ── Metric cards ── */
    [data-testid="metric-container"] {
        background: white;
        border: 1px solid #e2e8f0;
        border-radius: 12px;
        padding: 16px;
        box-shadow: 0 1px 3px rgba(0,0,0,0.06);
    }

    /* ── EOL highlight in dataframe ── */
    .eol-critical { background-color: #fee2e2; color: #991b1b; font-weight: 600; }
    .eol-warning  { background-color: #fef3c7; color: #92400e; font-weight: 600; }
    .eol-ok       { background-color: #dcfce7; color: #166534; }

    /* ── Scan box ── */
    .scan-box {
        background: linear-gradient(135deg, #0f172a, #1e3a5f);
        border-radius: 16px;
        padding: 32px;
        text-align: center;
        border: 2px dashed #3b82f6;
        margin-bottom: 24px;
    }
    .scan-box h2 { color: white; font-size: 1.4rem; margin-bottom: 8px; }
    .scan-box p  { color: #94a3b8; font-size: 0.9rem; }

    /* ── Status badges ── */
    .badge {
        display: inline-block;
        padding: 3px 10px;
        border-radius: 999px;
        font-size: 0.75rem;
        font-weight: 600;
    }
    .badge-active   { background:#dcfce7; color:#166534; }
    .badge-retired  { background:#fee2e2; color:#991b1b; }
    .badge-repair   { background:#fef3c7; color:#92400e; }
    .badge-storage  { background:#e0e7ff; color:#3730a3; }
    .badge-lost     { background:#fce7f3; color:#9d174d; }

    /* ── Section headers ── */
    .section-header {
        font-size: 1.1rem;
        font-weight: 700;
        color: #0f172a;
        border-left: 4px solid #3b82f6;
        padding-left: 12px;
        margin: 24px 0 16px 0;
    }

    /* ── Alert boxes ── */
    .alert-eol {
        background: #fee2e2;
        border: 1px solid #fca5a5;
        border-radius: 8px;
        padding: 12px 16px;
        color: #7f1d1d;
        margin-bottom: 8px;
    }
    .alert-warn {
        background: #fef3c7;
        border: 1px solid #fde68a;
        border-radius: 8px;
        padding: 12px 16px;
        color: #78350f;
        margin-bottom: 8px;
    }

    /* ── Table styling ── */
    .stDataFrame { border-radius: 10px; overflow: hidden; }

    /* ── Hide default streamlit branding ── */
    #MainMenu {visibility: hidden;}
    footer {visibility: hidden;}
</style>
""", unsafe_allow_html=True)


# ─────────────────────────────────────────────────────────────
# EOL DATABASE  (Model keyword → EOL date)
# ─────────────────────────────────────────────────────────────
EOL_DB = {
    # Lenovo ThinkPad
    "ThinkPad T470":  "2023-06-30",
    "ThinkPad T480":  "2024-12-31",
    "ThinkPad T490":  "2025-06-30",
    "ThinkPad T14s":  "2026-12-31",
    "ThinkPad T14":   "2027-12-31",
    "ThinkPad X1 Carbon 7":  "2024-12-31",
    "ThinkPad X1 Carbon 10": "2028-12-31",
    "ThinkPad E580":  "2023-12-31",
    # Dell
    "Latitude 5490":  "2023-09-30",
    "Latitude 5500":  "2024-06-30",
    "Latitude 5510":  "2025-12-31",
    "Latitude 5520":  "2027-06-30",
    "Latitude 5530":  "2028-06-30",
    "Latitude 7490":  "2023-09-30",
    "Latitude 7400":  "2024-09-30",
    "XPS 15 9570":    "2023-12-31",
    # HP
    "EliteBook 840 G5": "2023-12-31",
    "EliteBook 840 G6": "2025-06-30",
    "EliteBook 840 G7": "2026-06-30",
    "EliteBook 840 G8": "2027-12-31",
    "EliteBook 850 G8": "2027-12-31",
    "ProBook 450 G8":   "2026-12-31",
    # Apple
    "MacBook Pro 2019": "2024-10-31",
    "MacBook Pro 2020": "2025-10-31",
    "MacBook Pro 2021": "2026-10-31",
    "MacBook Pro 2023": "2028-10-31",
    "MacBook Air 2020": "2025-10-31",
    "MacBook Air M2":   "2028-10-31",
    # Microsoft
    "Surface Pro 7":  "2024-10-13",
    "Surface Pro 8":  "2026-10-13",
    "Surface Pro 9":  "2028-10-13",
    "Surface Laptop 3": "2024-10-13",
    "Surface Laptop 4": "2026-04-10",
    # Asus / Acer
    "ZenBook 14 UX425": "2024-12-31",
    "Aspire 5 A515":    "2024-12-31",
}


def lookup_eol(model: str) -> str | None:
    if not model:
        return None
    for key, eol_date in EOL_DB.items():
        if key.lower() in model.lower():
            return eol_date
    return None


def eol_status(eol_date_str: str) -> str:
    """Returns: 'expired', 'warning' (<6 months), 'ok', or 'unknown'"""
    if not eol_date_str or eol_date_str == "Unknown":
        return "unknown"
    try:
        eol = datetime.strptime(eol_date_str, "%Y-%m-%d").date()
        today = date.today()
        if eol <= today:
            return "expired"
        elif eol <= today + timedelta(days=180):
            return "warning"
        return "ok"
    except Exception:
        return "unknown"


# ─────────────────────────────────────────────────────────────
# SESSION STATE  (in-memory store — replace with DB in prod)
# ─────────────────────────────────────────────────────────────
def init_state():
    if "records" not in st.session_state:
        st.session_state.records = pd.DataFrame([
            {
                "Asset ID": "AST-0001", "Serial Number": "SN-LNV-TH4701",
                "Hostname": "CORP-LT-001", "User ID": "jsmith",
                "Model": "ThinkPad T470", "Department": "Finance",
                "Condition": "Fair", "Status": "Active",
                "Location": "HQ - Floor 2", "Warranty Expiry": "2023-06-30",
                "Scan Date": "2025-01-15", "Last Updated": "2025-01-15",
                "EOL Date": "2023-06-30", "EOL Status": "expired",
                "Notes": "Flagged for replacement",
            },
            {
                "Asset ID": "AST-0002", "Serial Number": "SN-DELL-LAT550",
                "Hostname": "CORP-LT-002", "User ID": "mjohnson",
                "Model": "Latitude 5500", "Department": "HR",
                "Condition": "Good", "Status": "Active",
                "Location": "HQ - Floor 3", "Warranty Expiry": "2024-06-30",
                "Scan Date": "2025-02-01", "Last Updated": "2025-02-01",
                "EOL Date": "2024-06-30", "EOL Status": "expired",
                "Notes": "",
            },
            {
                "Asset ID": "AST-0003", "Serial Number": "SN-HP-EBK840G8",
                "Hostname": "CORP-LT-003", "User ID": "alee",
                "Model": "EliteBook 840 G8", "Department": "Engineering",
                "Condition": "Excellent", "Status": "Active",
                "Location": "Remote", "Warranty Expiry": "2027-12-31",
                "Scan Date": "2025-02-10", "Last Updated": "2025-02-10",
                "EOL Date": "2027-12-31", "EOL Status": "ok",
                "Notes": "Senior dev machine",
            },
            {
                "Asset ID": "AST-0004", "Serial Number": "SN-APL-MBP2020",
                "Hostname": "CORP-MAC-001", "User ID": "rbrown",
                "Model": "MacBook Pro 2020", "Department": "Marketing",
                "Condition": "Good", "Status": "Active",
                "Location": "Branch Office", "Warranty Expiry": "2025-10-31",
                "Scan Date": "2025-01-28", "Last Updated": "2025-01-28",
                "EOL Date": "2025-10-31", "EOL Status": "warning",
                "Notes": "",
            },
            {
                "Asset ID": "AST-0005", "Serial Number": "SN-MS-SRFP9",
                "Hostname": "CORP-SRF-001", "User ID": "kwilliams",
                "Model": "Surface Pro 9", "Department": "Sales",
                "Condition": "Excellent", "Status": "Active",
                "Location": "HQ - Floor 1", "Warranty Expiry": "2028-10-13",
                "Scan Date": "2025-02-15", "Last Updated": "2025-02-15",
                "EOL Date": "2028-10-13", "EOL Status": "ok",
                "Notes": "Executive device",
            },
        ])
    if "scan_buffer" not in st.session_state:
        st.session_state.scan_buffer = ""
    if "last_asset_num" not in st.session_state:
        st.session_state.last_asset_num = 5


init_state()

DEPARTMENTS = ["Engineering", "Finance", "HR", "IT", "Legal", "Marketing", "Operations", "Sales", "Other"]
CONDITIONS   = ["Excellent", "Good", "Fair", "Poor", "Decommissioned"]
STATUSES     = ["Active", "In Repair", "In Storage", "Retired", "Lost/Stolen"]


# ─────────────────────────────────────────────────────────────
# HELPERS
# ─────────────────────────────────────────────────────────────
def next_asset_id() -> str:
    st.session_state.last_asset_num += 1
    return f"AST-{st.session_state.last_asset_num:04d}"


def add_record(data: dict):
    eol_date = data.get("EOL Date", "Unknown")
    data["EOL Status"] = eol_status(eol_date)
    data["Last Updated"] = date.today().isoformat()
    new_row = pd.DataFrame([data])
    st.session_state.records = pd.concat(
        [st.session_state.records, new_row], ignore_index=True
    )


def update_record(asset_id: str, data: dict):
    idx = st.session_state.records[
        st.session_state.records["Asset ID"] == asset_id
    ].index
    if len(idx) == 0:
        return False
    eol_date = data.get("EOL Date", "Unknown")
    data["EOL Status"] = eol_status(eol_date)
    data["Last Updated"] = date.today().isoformat()
    for col, val in data.items():
        st.session_state.records.at[idx[0], col] = val
    return True


def delete_record(asset_id: str):
    st.session_state.records = st.session_state.records[
        st.session_state.records["Asset ID"] != asset_id
    ].reset_index(drop=True)


def get_df() -> pd.DataFrame:
    return st.session_state.records.copy()


def color_eol_row(row):
    status = row.get("EOL Status", "unknown")
    if status == "expired":
        return ["background-color: #fee2e2; color: #7f1d1d; font-weight:600"] * len(row)
    elif status == "warning":
        return ["background-color: #fef9c3; color: #713f12;"] * len(row)
    return [""] * len(row)


def to_csv(df: pd.DataFrame) -> bytes:
    return df.to_csv(index=False).encode("utf-8")


def to_excel(df: pd.DataFrame) -> bytes:
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        df.to_excel(writer, index=False, sheet_name="Inventory")
    return buf.getvalue()


# ─────────────────────────────────────────────────────────────
# SIDEBAR NAVIGATION
# ─────────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown("## 💻 Asset Manager")
    st.markdown("---")

    nav = st.radio(
        "Navigation",
        ["📊 Dashboard", "🔍 Scan & Register", "📋 Inventory", "📁 Reports & Export", "⚙️ Settings"],
        label_visibility="collapsed",
    )
    st.markdown("---")

    df_all = get_df()
    total     = len(df_all)
    expired   = len(df_all[df_all["EOL Status"] == "expired"])
    warning   = len(df_all[df_all["EOL Status"] == "warning"])
    active    = len(df_all[df_all["Status"] == "Active"])

    st.markdown("### 📈 Quick Stats")
    st.metric("Total Assets", total)
    st.metric("🔴 EOL Expired", expired)
    st.metric("🟡 EOL Warning", warning)
    st.metric("✅ Active", active)

    st.markdown("---")
    st.caption(f"Last refreshed: {datetime.now().strftime('%d %b %Y %H:%M')}")


# ─────────────────────────────────────────────────────────────
# PAGE: DASHBOARD
# ─────────────────────────────────────────────────────────────
if nav == "📊 Dashboard":
    st.title("📊 Laptop Asset Dashboard")
    st.caption("Real-time overview of your laptop fleet")

    df = get_df()

    # ── KPI Row ──────────────────────────────────────────────
    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("Total Laptops",   len(df))
    c2.metric("Active",          len(df[df["Status"] == "Active"]))
    c3.metric("🔴 EOL Expired",  len(df[df["EOL Status"] == "expired"]))
    c4.metric("🟡 Near EOL",     len(df[df["EOL Status"] == "warning"]))
    c5.metric("In Repair",       len(df[df["Status"] == "In Repair"]))

    st.markdown("---")

    col_a, col_b = st.columns(2)

    # ── EOL Alerts ───────────────────────────────────────────
    with col_a:
        st.markdown('<div class="section-header">🚨 EOL Alerts</div>', unsafe_allow_html=True)
        eol_expired = df[df["EOL Status"] == "expired"]
        eol_warn    = df[df["EOL Status"] == "warning"]

        if eol_expired.empty and eol_warn.empty:
            st.success("No EOL issues detected. All assets are in good standing! ✅")
        else:
            for _, row in eol_expired.iterrows():
                st.markdown(
                    f'<div class="alert-eol">🔴 <b>{row["Asset ID"]}</b> — {row["Model"]} '
                    f'| User: {row["User ID"]} | EOL: {row["EOL Date"]}</div>',
                    unsafe_allow_html=True,
                )
            for _, row in eol_warn.iterrows():
                st.markdown(
                    f'<div class="alert-warn">🟡 <b>{row["Asset ID"]}</b> — {row["Model"]} '
                    f'| User: {row["User ID"]} | EOL: {row["EOL Date"]}</div>',
                    unsafe_allow_html=True,
                )

    # ── Department Breakdown ──────────────────────────────────
    with col_b:
        st.markdown('<div class="section-header">🏢 Assets by Department</div>', unsafe_allow_html=True)
        if not df.empty:
            dept_counts = df["Department"].value_counts().reset_index()
            dept_counts.columns = ["Department", "Count"]
            st.bar_chart(dept_counts.set_index("Department"))
        else:
            st.info("No data yet.")

    st.markdown("---")

    # ── Status Distribution ───────────────────────────────────
    col_c, col_d = st.columns(2)

    with col_c:
        st.markdown('<div class="section-header">📶 Status Distribution</div>', unsafe_allow_html=True)
        if not df.empty:
            status_counts = df["Status"].value_counts().reset_index()
            status_counts.columns = ["Status", "Count"]
            st.bar_chart(status_counts.set_index("Status"))

    with col_d:
        st.markdown('<div class="section-header">🔧 Condition Overview</div>', unsafe_allow_html=True)
        if not df.empty:
            cond_counts = df["Condition"].value_counts().reset_index()
            cond_counts.columns = ["Condition", "Count"]
            st.bar_chart(cond_counts.set_index("Condition"))

    # ── Recent Scans ──────────────────────────────────────────
    st.markdown('<div class="section-header">🕐 Recent Scan Activity</div>', unsafe_allow_html=True)
    recent = df.sort_values("Scan Date", ascending=False).head(5)[
        ["Asset ID", "Serial Number", "Hostname", "User ID", "Model", "Scan Date", "EOL Status"]
    ]
    styled = recent.style.apply(color_eol_row, axis=1)
    st.dataframe(styled, use_container_width=True, hide_index=True)


# ─────────────────────────────────────────────────────────────
# PAGE: SCAN & REGISTER
# ─────────────────────────────────────────────────────────────
elif nav == "🔍 Scan & Register":
    st.title("🔍 Scan & Register Laptop")

    # ── Scanner Input Area ────────────────────────────────────
    st.markdown("""
    <div class="scan-box">
        <h2>📷 Barcode / Serial Number Scanner</h2>
        <p>Point your USB barcode scanner at a laptop barcode. The serial number will auto-populate below.<br>
        You can also type the serial number manually.</p>
    </div>
    """, unsafe_allow_html=True)

    # Scanner field — most USB barcode scanners act as keyboards and send Enter
    serial_scanned = st.text_input(
        "🔎 Scan Serial Number Here (scanner or manual entry)",
        key="scanner_field",
        placeholder="Scan barcode or type serial number → press Enter",
        help="USB barcode scanners auto-submit. For manual entry press Enter after typing.",
    )

    st.markdown("---")

    # ── Check if serial already exists ───────────────────────
    df_existing = get_df()
    duplicate_found = False
    prefill_asset_id = next_asset_id()

    if serial_scanned:
        match = df_existing[df_existing["Serial Number"].str.upper() == serial_scanned.upper()]
        if not match.empty:
            duplicate_found = True
            st.error(
                f"⚠️ **Duplicate Detected!** Serial `{serial_scanned}` already exists as "
                f"**{match.iloc[0]['Asset ID']}** assigned to **{match.iloc[0]['User ID']}**. "
                f"Please verify before proceeding."
            )

    # ── Registration Form ─────────────────────────────────────
    with st.form("register_form", clear_on_submit=True):
        st.markdown('<div class="section-header">📝 Asset Details</div>', unsafe_allow_html=True)

        col1, col2, col3 = st.columns(3)
        with col1:
            asset_id     = st.text_input("Asset ID *", value=prefill_asset_id)
            hostname     = st.text_input("Hostname *", placeholder="CORP-LT-006")
            department   = st.selectbox("Department", DEPARTMENTS)
            location     = st.text_input("Location", placeholder="HQ Floor 2 / Remote / Branch")

        with col2:
            serial_number = st.text_input(
                "Serial Number *",
                value=serial_scanned or "",
                placeholder="Auto-filled by scanner",
            )
            user_id      = st.text_input("User ID *", placeholder="e.g. jsmith")
            condition    = st.selectbox("Condition", CONDITIONS)
            warranty_exp = st.date_input("Warranty Expiry Date", value=None)

        with col3:
            model_input  = st.text_input("Model", placeholder="e.g. ThinkPad T14, Dell Latitude 5530")
            status       = st.selectbox("Status", STATUSES)
            scan_date    = st.date_input("Date of Scan", value=date.today())
            notes        = st.text_area("Notes", placeholder="Any additional information...", height=100)

        # ── EOL Auto-Lookup ───────────────────────────────────
        eol_preview = lookup_eol(model_input)
        if model_input:
            if eol_preview:
                s = eol_status(eol_preview)
                if s == "expired":
                    st.error(f"🔴 **EOL EXPIRED** — This model reached End-of-Life on `{eol_preview}`. Recommend immediate replacement.")
                elif s == "warning":
                    st.warning(f"🟡 **EOL WARNING** — This model reaches End-of-Life on `{eol_preview}` (within 6 months). Plan replacement soon.")
                else:
                    st.success(f"✅ **EOL OK** — End-of-Life date: `{eol_preview}`. Asset is within support lifecycle.")
            else:
                st.info("ℹ️ EOL date not found in database. Enter manually below.")

        eol_manual = st.text_input(
            "EOL Date (YYYY-MM-DD)",
            value=eol_preview or "",
            placeholder="Auto-populated or enter manually",
        )

        st.markdown("---")
        submitted = st.form_submit_button("💾 Register Asset", type="primary", use_container_width=True)

        if submitted:
            errors = []
            if not asset_id:      errors.append("Asset ID is required.")
            if not serial_number: errors.append("Serial Number is required.")
            if not hostname:      errors.append("Hostname is required.")
            if not user_id:       errors.append("User ID is required.")

            if errors:
                for e in errors:
                    st.error(f"❌ {e}")
            elif duplicate_found:
                st.error("❌ Cannot register — duplicate serial number detected. Please resolve first.")
            else:
                add_record({
                    "Asset ID":       asset_id,
                    "Serial Number":  serial_number,
                    "Hostname":       hostname,
                    "User ID":        user_id,
                    "Model":          model_input,
                    "Department":     department,
                    "Condition":      condition,
                    "Status":         status,
                    "Location":       location,
                    "Warranty Expiry": warranty_exp.isoformat() if warranty_exp else "",
                    "Scan Date":      scan_date.isoformat(),
                    "EOL Date":       eol_manual or "Unknown",
                    "Notes":          notes,
                })
                st.success(f"✅ Asset **{asset_id}** registered successfully!")
                st.balloons()


# ─────────────────────────────────────────────────────────────
# PAGE: INVENTORY
# ─────────────────────────────────────────────────────────────
elif nav == "📋 Inventory":
    st.title("📋 Laptop Inventory")

    df = get_df()

    # ── Filters ───────────────────────────────────────────────
    with st.expander("🔎 Filters", expanded=True):
        fc1, fc2, fc3, fc4 = st.columns(4)
        with fc1:
            search_q = st.text_input("Search (Asset ID / Serial / Hostname / User)", "")
        with fc2:
            f_status = st.multiselect("Status", STATUSES, default=STATUSES)
        with fc3:
            f_dept   = st.multiselect("Department", DEPARTMENTS, default=DEPARTMENTS)
        with fc4:
            f_eol    = st.multiselect("EOL Status", ["expired", "warning", "ok", "unknown"],
                                       default=["expired", "warning", "ok", "unknown"])

    # Apply filters
    filtered = df.copy()
    if search_q:
        q = search_q.lower()
        filtered = filtered[
            filtered["Asset ID"].str.lower().str.contains(q, na=False) |
            filtered["Serial Number"].str.lower().str.contains(q, na=False) |
            filtered["Hostname"].str.lower().str.contains(q, na=False) |
            filtered["User ID"].str.lower().str.contains(q, na=False)
        ]
    if f_status:
        filtered = filtered[filtered["Status"].isin(f_status)]
    if f_dept:
        filtered = filtered[filtered["Department"].isin(f_dept)]
    if f_eol:
        filtered = filtered[filtered["EOL Status"].isin(f_eol)]

    st.caption(f"Showing **{len(filtered)}** of **{len(df)}** records")

    # ── Styled Table ──────────────────────────────────────────
    display_cols = ["Asset ID", "Serial Number", "Hostname", "User ID",
                    "Model", "Department", "Status", "Condition",
                    "Location", "Scan Date", "EOL Date", "EOL Status", "Notes"]
    styled_df = filtered[display_cols].style.apply(color_eol_row, axis=1)
    st.dataframe(styled_df, use_container_width=True, hide_index=True, height=400)

    st.markdown("---")

    # ── Edit / Delete ─────────────────────────────────────────
    st.markdown('<div class="section-header">✏️ Edit or Delete an Asset</div>', unsafe_allow_html=True)

    col_sel, col_act = st.columns([3, 1])
    asset_ids = df["Asset ID"].tolist()
    selected_id = col_sel.selectbox("Select Asset ID to Edit / Delete", asset_ids)

    row = df[df["Asset ID"] == selected_id].iloc[0] if selected_id else None

    action = col_act.radio("Action", ["Edit", "Delete"], horizontal=True)

    if action == "Delete" and selected_id:
        if st.button(f"🗑️ Delete {selected_id}", type="primary"):
            delete_record(selected_id)
            st.success(f"Deleted {selected_id}")
            st.rerun()

    elif action == "Edit" and row is not None:
        with st.form("edit_form"):
            ec1, ec2, ec3 = st.columns(3)
            with ec1:
                e_hostname   = st.text_input("Hostname",   value=row["Hostname"])
                e_user       = st.text_input("User ID",    value=row["User ID"])
                e_dept       = st.selectbox("Department",  DEPARTMENTS,
                                             index=DEPARTMENTS.index(row["Department"]) if row["Department"] in DEPARTMENTS else 0)
                e_location   = st.text_input("Location",   value=row.get("Location", ""))
            with ec2:
                e_model      = st.text_input("Model",      value=row.get("Model", ""))
                e_condition  = st.selectbox("Condition",   CONDITIONS,
                                             index=CONDITIONS.index(row["Condition"]) if row["Condition"] in CONDITIONS else 0)
                e_status     = st.selectbox("Status",      STATUSES,
                                             index=STATUSES.index(row["Status"]) if row["Status"] in STATUSES else 0)
            with ec3:
                e_eol        = st.text_input("EOL Date",   value=row.get("EOL Date", ""))
                e_warranty   = st.text_input("Warranty Expiry", value=row.get("Warranty Expiry", ""))
                e_notes      = st.text_area("Notes",       value=row.get("Notes", ""), height=120)

            if st.form_submit_button("💾 Save Changes", type="primary"):
                auto_eol = lookup_eol(e_model)
                update_record(selected_id, {
                    "Hostname":       e_hostname,
                    "User ID":        e_user,
                    "Department":     e_dept,
                    "Location":       e_location,
                    "Model":          e_model,
                    "Condition":      e_condition,
                    "Status":         e_status,
                    "EOL Date":       e_eol or auto_eol or "Unknown",
                    "Warranty Expiry": e_warranty,
                    "Notes":          e_notes,
                })
                st.success(f"✅ {selected_id} updated.")
                st.rerun()


# ─────────────────────────────────────────────────────────────
# PAGE: REPORTS & EXPORT
# ─────────────────────────────────────────────────────────────
elif nav == "📁 Reports & Export":
    st.title("📁 Reports & Export")

    df = get_df()

    tab1, tab2, tab3 = st.tabs(["📥 Export Data", "🔴 EOL Report", "📊 Summary Report"])

    with tab1:
        st.subheader("Export Full Inventory")
        st.markdown("Download the complete inventory in your preferred format.")

        col_e1, col_e2 = st.columns(2)
        with col_e1:
            st.download_button(
                label="⬇️ Download CSV",
                data=to_csv(df),
                file_name=f"laptop_inventory_{date.today().isoformat()}.csv",
                mime="text/csv",
                use_container_width=True,
                type="primary",
            )
        with col_e2:
            st.download_button(
                label="⬇️ Download Excel (.xlsx)",
                data=to_excel(df),
                file_name=f"laptop_inventory_{date.today().isoformat()}.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                use_container_width=True,
            )

        st.markdown("---")
        st.subheader("Export by Filter")
        ef_dept   = st.multiselect("Filter by Department", DEPARTMENTS, default=DEPARTMENTS, key="exp_dept")
        ef_status = st.multiselect("Filter by Status",     STATUSES,     default=STATUSES,     key="exp_stat")
        filtered_export = df[df["Department"].isin(ef_dept) & df["Status"].isin(ef_status)]
        st.caption(f"{len(filtered_export)} records will be exported")
        st.download_button(
            "⬇️ Download Filtered CSV",
            data=to_csv(filtered_export),
            file_name=f"filtered_inventory_{date.today().isoformat()}.csv",
            mime="text/csv",
        )

    with tab2:
        st.subheader("🔴 End-of-Life Report")
        st.markdown("Assets that have expired or are approaching EOL within 6 months.")

        eol_df = df[df["EOL Status"].isin(["expired", "warning"])].sort_values("EOL Date")

        if eol_df.empty:
            st.success("✅ No EOL issues found across all assets!")
        else:
            styled_eol = eol_df[
                ["Asset ID", "Serial Number", "Hostname", "User ID",
                 "Model", "Department", "Status", "EOL Date", "EOL Status", "Notes"]
            ].style.apply(color_eol_row, axis=1)
            st.dataframe(styled_eol, use_container_width=True, hide_index=True)

            st.download_button(
                "⬇️ Download EOL Report (CSV)",
                data=to_csv(eol_df),
                file_name=f"eol_report_{date.today().isoformat()}.csv",
                mime="text/csv",
                type="primary",
            )

    with tab3:
        st.subheader("📊 Fleet Summary Report")

        rpt1, rpt2 = st.columns(2)

        with rpt1:
            st.markdown("**By Department**")
            dept_summary = df.groupby("Department").agg(
                Total=("Asset ID", "count"),
                Active=("Status", lambda x: (x == "Active").sum()),
                EOL_Expired=("EOL Status", lambda x: (x == "expired").sum()),
                EOL_Warning=("EOL Status", lambda x: (x == "warning").sum()),
            ).reset_index()
            st.dataframe(dept_summary, use_container_width=True, hide_index=True)

        with rpt2:
            st.markdown("**By Model**")
            model_summary = df.groupby("Model").agg(
                Count=("Asset ID", "count"),
                EOL_Date=("EOL Date", "first"),
                EOL_Status=("EOL Status", "first"),
            ).reset_index().sort_values("Count", ascending=False)
            st.dataframe(
                model_summary.style.apply(color_eol_row, axis=1),
                use_container_width=True, hide_index=True
            )

        # Combined summary CSV
        summary_buf = io.StringIO()
        summary_buf.write("FLEET SUMMARY REPORT\n")
        summary_buf.write(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')}\n\n")
        summary_buf.write("BY DEPARTMENT\n")
        dept_summary.to_csv(summary_buf, index=False)
        summary_buf.write("\nBY MODEL\n")
        model_summary.to_csv(summary_buf, index=False)

        st.download_button(
            "⬇️ Download Summary Report (CSV)",
            data=summary_buf.getvalue().encode(),
            file_name=f"summary_report_{date.today().isoformat()}.csv",
            mime="text/csv",
        )


# ─────────────────────────────────────────────────────────────
# PAGE: SETTINGS
# ─────────────────────────────────────────────────────────────
elif nav == "⚙️ Settings":
    st.title("⚙️ Settings & Configuration")

    st.subheader("🗄️ EOL Database")
    st.markdown("Current model → EOL date mappings used for auto-detection.")
    eol_df = pd.DataFrame(
        [{"Model": k, "EOL Date": v, "Status": eol_status(v)} for k, v in EOL_DB.items()]
    ).sort_values("EOL Date")
    styled_eol = eol_df.style.apply(color_eol_row, axis=1)
    st.dataframe(styled_eol, use_container_width=True, hide_index=True, height=400)

    st.markdown("---")
    st.subheader("🗑️ Data Management")
    col_dm1, col_dm2 = st.columns(2)
    with col_dm1:
        st.info("To reset all data to sample records, click below.")
        if st.button("🔄 Reset to Sample Data", type="secondary"):
            del st.session_state["records"]
            del st.session_state["last_asset_num"]
            init_state()
            st.success("Data reset to sample records.")
            st.rerun()

    with col_dm2:
        st.info("Import assets from a CSV file matching the inventory columns.")
        uploaded = st.file_uploader("Upload CSV", type=["csv"])
        if uploaded:
            try:
                imported = pd.read_csv(uploaded)
                st.session_state.records = pd.concat(
                    [st.session_state.records, imported], ignore_index=True
                ).drop_duplicates(subset=["Serial Number"])
                st.success(f"✅ Imported {len(imported)} records (duplicates removed).")
            except Exception as e:
                st.error(f"Import failed: {e}")

    st.markdown("---")
    st.subheader("ℹ️ About")
    st.markdown("""
    **Laptop Asset Management System** v1.0  
    Built for Desktop Engineers managing laptop fleets.

    **Features:**
    - 📷 Barcode/serial scanner integration (USB HID)
    - 🔴 Automatic EOL detection with visual alerts
    - 📊 Multi-dimensional reporting
    - 📥 CSV & Excel export
    - 🔍 Duplicate serial detection
    - 🏢 Department & location tracking
    - 🔧 Condition & warranty management

    **Production Enhancement Tips:**
    - Replace `st.session_state` with a PostgreSQL / SQLite database for persistence
    - Add LDAP / Active Directory lookup for User ID validation
    - Integrate with manufacturer APIs (Lenovo, Dell, HP) for live EOL dates
    - Add email alerts for assets approaching EOL
    - Enable SSO / OAuth2 for team access
    """)