"""
╔══════════════════════════════════════════════════════════╗
║     LAPTOP ASSET MANAGEMENT SYSTEM  v3.0                ║
║     SQLite · Streamlit Cloud · Zero Setup               ║
╚══════════════════════════════════════════════════════════╝
No external DB needed — SQLite file lives at data/laptop_assets.db
"""

import streamlit as st
import pandas as pd
import io
from datetime import date, datetime

import database as db
from database import (
    DatabaseError, init_db, seed_eol_reference,
    next_asset_id, peek_next_asset_id, insert_asset,
    fetch_all_assets, fetch_asset_by_id, fetch_asset_by_serial,
    update_asset, delete_asset, bulk_insert_assets,
    fetch_dashboard_stats, fetch_dept_breakdown,
    fetch_recent_scans, fetch_eol_assets, fetch_model_breakdown,
    fetch_audit_log, fetch_eol_reference, upsert_eol_reference,
    lookup_eol_from_db, compute_eol_status, backup_db,
)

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
# ONE-TIME DB STARTUP
# ─────────────────────────────────────────────────────────────
@st.cache_resource
def startup():
    init_db()
    seed_eol_reference()
    return True

startup()

# ─────────────────────────────────────────────────────────────
# CUSTOM CSS
# ─────────────────────────────────────────────────────────────
st.markdown("""
<style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&display=swap');
    html, body, [class*="css"] { font-family: 'Inter', sans-serif; }

    [data-testid="stSidebar"] {
        background: linear-gradient(180deg, #0f172a 0%, #1e293b 100%);
    }
    [data-testid="stSidebar"] * { color: #e2e8f0 !important; }

    [data-testid="metric-container"] {
        background: white; border: 1px solid #e2e8f0;
        border-radius: 12px; padding: 16px;
        box-shadow: 0 1px 3px rgba(0,0,0,0.06);
    }
    .scan-box {
        background: linear-gradient(135deg, #0f172a, #1e3a5f);
        border-radius: 16px; padding: 32px; text-align: center;
        border: 2px dashed #3b82f6; margin-bottom: 24px;
    }
    .scan-box h2 { color: white; font-size: 1.4rem; margin-bottom: 8px; }
    .scan-box p  { color: #94a3b8; font-size: 0.9rem; }
    .section-header {
        font-size: 1.1rem; font-weight: 700; color: #0f172a;
        border-left: 4px solid #3b82f6; padding-left: 12px;
        margin: 24px 0 16px 0;
    }
    .alert-eol {
        background: #fee2e2; border: 1px solid #fca5a5;
        border-radius: 8px; padding: 12px 16px;
        color: #7f1d1d; margin-bottom: 8px;
    }
    .alert-warn {
        background: #fef3c7; border: 1px solid #fde68a;
        border-radius: 8px; padding: 12px 16px;
        color: #78350f; margin-bottom: 8px;
    }
    .db-badge {
        background: #dcfce7; color: #166534; font-size: 0.75rem;
        font-weight: 600; padding: 3px 10px; border-radius: 999px;
        display: inline-block; margin-bottom: 12px;
    }
    #MainMenu { visibility: hidden; }
    footer     { visibility: hidden; }
</style>
""", unsafe_allow_html=True)

# ─────────────────────────────────────────────────────────────
# CONSTANTS
# ─────────────────────────────────────────────────────────────
DEPARTMENTS = ["Engineering","Finance","HR","IT","Legal","Marketing","Operations","Sales","Other"]
CONDITIONS  = ["Excellent","Good","Fair","Poor","Decommissioned"]
STATUSES    = ["Active","In Repair","In Storage","Retired","Lost/Stolen"]

# ─────────────────────────────────────────────────────────────
# HELPERS
# ─────────────────────────────────────────────────────────────
def color_eol_row(row):
    s = row.get("EOL Status", "unknown")
    if s == "expired":
        return ["background-color:#fee2e2;color:#7f1d1d;font-weight:600"] * len(row)
    elif s == "warning":
        return ["background-color:#fef9c3;color:#713f12;"] * len(row)
    return [""] * len(row)

def to_csv(df: pd.DataFrame) -> bytes:
    return df.to_csv(index=False).encode("utf-8")

def to_excel(df: pd.DataFrame) -> bytes:
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as w:
        df.to_excel(w, index=False, sheet_name="Inventory")
    return buf.getvalue()

# ─────────────────────────────────────────────────────────────
# SIDEBAR
# ─────────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown("## 💻 Asset Manager")
    st.markdown('<span class="db-badge">🗄️ SQLite</span>', unsafe_allow_html=True)
    st.markdown("---")

    nav = st.radio(
        "Navigation",
        ["📊 Dashboard", "🔍 Scan & Register", "📋 Inventory",
         "📁 Reports & Export", "📜 Audit Log", "⚙️ Settings"],
        label_visibility="collapsed",
    )
    st.markdown("---")

    try:
        stats = fetch_dashboard_stats()
        st.markdown("### 📈 Quick Stats")
        st.metric("Total Assets",   stats.get("total", 0))
        st.metric("🔴 EOL Expired", stats.get("eol_expired", 0))
        st.metric("🟡 Near EOL",    stats.get("eol_warning", 0))
        st.metric("✅ Active",      stats.get("active", 0))
    except Exception as e:
        st.error(f"DB error: {e}")

    st.markdown("---")
    st.caption(f"DB: `data/laptop_assets.db`")
    st.caption(f"Refreshed: {datetime.now().strftime('%d %b %Y %H:%M')}")


# ─────────────────────────────────────────────────────────────
# PAGE: DASHBOARD
# ─────────────────────────────────────────────────────────────
if nav == "📊 Dashboard":
    st.title("📊 Laptop Asset Dashboard")
    st.caption("Powered by SQLite · data/laptop_assets.db")

    try:
        stats = fetch_dashboard_stats()
    except Exception as e:
        st.error(f"Database error: {e}")
        st.stop()

    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("Total Laptops",  stats["total"])
    c2.metric("Active",         stats["active"])
    c3.metric("🔴 EOL Expired", stats["eol_expired"])
    c4.metric("🟡 Near EOL",    stats["eol_warning"])
    c5.metric("In Repair",      stats["in_repair"])

    st.markdown("---")
    col_a, col_b = st.columns(2)

    with col_a:
        st.markdown('<div class="section-header">🚨 EOL Alerts</div>', unsafe_allow_html=True)
        eol_df = fetch_eol_assets()
        if eol_df.empty:
            st.success("No EOL issues detected. All assets are in good standing! ✅")
        else:
            for _, row in eol_df.iterrows():
                if row["EOL Status"] == "expired":
                    st.markdown(
                        f'<div class="alert-eol">🔴 <b>{row["Asset ID"]}</b> — {row["Model"]} '
                        f'| User: {row["User ID"]} | EOL: {row["EOL Date"]}</div>',
                        unsafe_allow_html=True,
                    )
                else:
                    st.markdown(
                        f'<div class="alert-warn">🟡 <b>{row["Asset ID"]}</b> — {row["Model"]} '
                        f'| User: {row["User ID"]} | EOL: {row["EOL Date"]}</div>',
                        unsafe_allow_html=True,
                    )

    with col_b:
        st.markdown('<div class="section-header">🏢 Assets by Department</div>', unsafe_allow_html=True)
        dept_df = fetch_dept_breakdown()
        if not dept_df.empty:
            st.bar_chart(dept_df.set_index("Department")["Total"])
        else:
            st.info("No data yet.")

    st.markdown("---")
    col_c, col_d = st.columns(2)

    with col_c:
        st.markdown('<div class="section-header">📶 Status Distribution</div>', unsafe_allow_html=True)
        df_all = fetch_all_assets()
        if not df_all.empty:
            st.bar_chart(df_all["Status"].value_counts())

    with col_d:
        st.markdown('<div class="section-header">🔧 Condition Overview</div>', unsafe_allow_html=True)
        if not df_all.empty:
            st.bar_chart(df_all["Condition"].value_counts())

    st.markdown('<div class="section-header">🕐 Recent Scan Activity</div>', unsafe_allow_html=True)
    recent = fetch_recent_scans(10)
    if not recent.empty:
        st.dataframe(recent.style.apply(color_eol_row, axis=1),
                     use_container_width=True, hide_index=True)
    else:
        st.info("No records yet. Start scanning laptops to populate the dashboard.")


# ─────────────────────────────────────────────────────────────
# PAGE: SCAN & REGISTER
# ─────────────────────────────────────────────────────────────
elif nav == "🔍 Scan & Register":
    st.title("🔍 Scan & Register Laptop")

    st.markdown("""
    <div class="scan-box">
        <h2>📷 Barcode / Serial Number Scanner</h2>
        <p>Plug in your USB barcode scanner — it acts as a keyboard and auto-fills the serial field.<br>
        Or type the serial number manually and press Enter.</p>
    </div>
    """, unsafe_allow_html=True)

    serial_scanned = st.text_input(
        "🔎 Scan Serial Number Here (scanner or manual entry)",
        key="scanner_field",
        placeholder="Scan barcode or type serial → press Enter",
    )

    # Duplicate check
    duplicate = None
    if serial_scanned:
        duplicate = fetch_asset_by_serial(serial_scanned)
        if duplicate:
            st.error(
                f"⚠️ **Duplicate Detected!** Serial `{serial_scanned}` already registered as "
                f"**{duplicate['asset_id']}** → assigned to **{duplicate['user_id']}**."
            )

    preview_id = peek_next_asset_id()
    st.markdown("---")

    with st.form("register_form", clear_on_submit=True):
        st.markdown('<div class="section-header">📝 Asset Details</div>', unsafe_allow_html=True)

        col1, col2, col3 = st.columns(3)
        with col1:
            f_asset_id   = st.text_input("Asset ID *",   value=preview_id)
            f_hostname   = st.text_input("Hostname *",   placeholder="CORP-LT-007")
            f_department = st.selectbox("Department",    DEPARTMENTS)
            f_location   = st.text_input("Location",     placeholder="HQ Floor 2 / Remote")

        with col2:
            f_serial     = st.text_input("Serial Number *", value=serial_scanned or "",
                                          placeholder="Auto-filled by scanner")
            f_user       = st.text_input("User ID *",    placeholder="jsmith")
            f_condition  = st.selectbox("Condition",     CONDITIONS)
            f_warranty   = st.date_input("Warranty Expiry", value=None)

        with col3:
            f_model      = st.text_input("Model",        placeholder="e.g. ThinkPad T14")
            f_status     = st.selectbox("Status",        STATUSES)
            f_scan_date  = st.date_input("Date of Scan", value=date.today())
            f_notes      = st.text_area("Notes",         height=105)

        # EOL live lookup
        eol_found = None
        if f_model:
            eol_found = lookup_eol_from_db(f_model)
            if eol_found:
                s = compute_eol_status(eol_found)
                if s == "expired":
                    st.error(f"🔴 **EOL EXPIRED** — This model's End-of-Life was `{eol_found}`. Immediate replacement recommended.")
                elif s == "warning":
                    st.warning(f"🟡 **Near EOL** — End-of-Life on `{eol_found}`. Plan replacement within 6 months.")
                else:
                    st.success(f"✅ **EOL OK** — Supported until `{eol_found}`.")
            else:
                st.info("ℹ️ Model not in EOL database. Enter EOL date manually below if known.")

        f_eol = st.text_input(
            "EOL Date (YYYY-MM-DD)",
            value=eol_found or "",
            placeholder="Auto-populated or enter manually",
        )

        st.markdown("---")
        submitted = st.form_submit_button("💾 Register Asset", type="primary", use_container_width=True)

        if submitted:
            errors = []
            if not f_asset_id:  errors.append("Asset ID is required.")
            if not f_serial:    errors.append("Serial Number is required.")
            if not f_hostname:  errors.append("Hostname is required.")
            if not f_user:      errors.append("User ID is required.")
            if duplicate:       errors.append("Duplicate serial number — resolve before saving.")

            if errors:
                for e in errors:
                    st.error(f"❌ {e}")
            else:
                try:
                    aid = next_asset_id()   # consume the real next ID
                    insert_asset({
                        "asset_id":       f_asset_id,
                        "serial_number":  f_serial,
                        "hostname":       f_hostname,
                        "user_id":        f_user,
                        "model":          f_model,
                        "department":     f_department,
                        "condition":      f_condition,
                        "status":         f_status,
                        "location":       f_location,
                        "warranty_expiry": f_warranty.isoformat() if f_warranty else None,
                        "scan_date":      f_scan_date.isoformat(),
                        "eol_date":       f_eol or None,
                        "notes":          f_notes,
                    })
                    st.success(f"✅ Asset **{f_asset_id}** saved to SQLite database!")
                    st.balloons()
                except DatabaseError as e:
                    st.error(f"❌ {e}")


# ─────────────────────────────────────────────────────────────
# PAGE: INVENTORY
# ─────────────────────────────────────────────────────────────
elif nav == "📋 Inventory":
    st.title("📋 Laptop Inventory")

    with st.expander("🔎 Filters", expanded=True):
        fc1, fc2, fc3, fc4 = st.columns(4)
        search_q = fc1.text_input("Search (Asset ID / Serial / Hostname / User)", "")
        f_status = fc2.multiselect("Status",     STATUSES,                                default=STATUSES)
        f_dept   = fc3.multiselect("Department", DEPARTMENTS,                             default=DEPARTMENTS)
        f_eol    = fc4.multiselect("EOL Status", ["expired","warning","ok","unknown"],    default=["expired","warning","ok","unknown"])

    try:
        df = fetch_all_assets(
            search=search_q,
            status_filter=f_status,
            dept_filter=f_dept,
            eol_filter=f_eol,
        )
    except Exception as e:
        st.error(f"Database error: {e}")
        st.stop()

    st.caption(f"Showing **{len(df)}** records")

    display_cols = [c for c in [
        "Asset ID","Serial Number","Hostname","User ID","Model",
        "Department","Status","Condition","Location",
        "Scan Date","EOL Date","EOL Status","Notes"
    ] if c in df.columns]

    if not df.empty:
        st.dataframe(
            df[display_cols].style.apply(color_eol_row, axis=1),
            use_container_width=True, hide_index=True, height=420,
        )
    else:
        st.info("No records match your filters.")

    st.markdown("---")
    st.markdown('<div class="section-header">✏️ Edit or Delete an Asset</div>', unsafe_allow_html=True)

    all_df  = fetch_all_assets()
    all_ids = all_df["Asset ID"].tolist() if not all_df.empty else []

    if not all_ids:
        st.info("No assets in the database yet.")
    else:
        col_sel, col_act = st.columns([3, 1])
        selected_id = col_sel.selectbox("Select Asset ID", all_ids)
        action      = col_act.radio("Action", ["Edit", "Delete"], horizontal=True)
        row         = fetch_asset_by_id(selected_id)

        if action == "Delete" and selected_id:
            st.warning(f"⚠️ This will permanently delete **{selected_id}** and log the action to the audit trail.")
            if st.button(f"🗑️ Confirm Delete {selected_id}", type="primary"):
                try:
                    delete_asset(selected_id)
                    st.success(f"Deleted {selected_id}")
                    st.rerun()
                except DatabaseError as e:
                    st.error(str(e))

        elif action == "Edit" and row:
            with st.form("edit_form"):
                ec1, ec2, ec3 = st.columns(3)
                with ec1:
                    e_hostname = st.text_input("Hostname",   value=row.get("hostname",""))
                    e_user     = st.text_input("User ID",    value=row.get("user_id",""))
                    e_dept     = st.selectbox("Department",  DEPARTMENTS,
                                              index=DEPARTMENTS.index(row["department"]) if row.get("department") in DEPARTMENTS else 0)
                    e_location = st.text_input("Location",   value=row.get("location","") or "")
                with ec2:
                    e_model    = st.text_input("Model",      value=row.get("model","") or "")
                    e_cond     = st.selectbox("Condition",   CONDITIONS,
                                              index=CONDITIONS.index(row["condition"]) if row.get("condition") in CONDITIONS else 1)
                    e_status   = st.selectbox("Status",      STATUSES,
                                              index=STATUSES.index(row["status"]) if row.get("status") in STATUSES else 0)
                with ec3:
                    e_eol      = st.text_input("EOL Date",      value=row.get("eol_date","") or "")
                    e_warranty = st.text_input("Warranty Expiry", value=row.get("warranty_expiry","") or "")
                    e_notes    = st.text_area("Notes",          value=row.get("notes","") or "", height=120)

                if st.form_submit_button("💾 Save Changes", type="primary"):
                    try:
                        resolved_eol = e_eol or lookup_eol_from_db(e_model)
                        update_asset(selected_id, {
                            "hostname":       e_hostname,
                            "user_id":        e_user,
                            "department":     e_dept,
                            "location":       e_location,
                            "model":          e_model,
                            "condition":      e_cond,
                            "status":         e_status,
                            "eol_date":       resolved_eol,
                            "warranty_expiry": e_warranty or None,
                            "notes":          e_notes,
                        })
                        st.success(f"✅ {selected_id} updated in database.")
                        st.rerun()
                    except DatabaseError as e:
                        st.error(str(e))


# ─────────────────────────────────────────────────────────────
# PAGE: REPORTS & EXPORT
# ─────────────────────────────────────────────────────────────
elif nav == "📁 Reports & Export":
    st.title("📁 Reports & Export")

    tab1, tab2, tab3 = st.tabs(["📥 Export Data", "🔴 EOL Report", "📊 Summary Report"])

    with tab1:
        st.subheader("Export Full Inventory")
        df = fetch_all_assets()
        col_e1, col_e2 = st.columns(2)
        with col_e1:
            st.download_button("⬇️ Download CSV",
                data=to_csv(df),
                file_name=f"laptop_inventory_{date.today().isoformat()}.csv",
                mime="text/csv", use_container_width=True, type="primary")
        with col_e2:
            st.download_button("⬇️ Download Excel (.xlsx)",
                data=to_excel(df),
                file_name=f"laptop_inventory_{date.today().isoformat()}.xlsx",
                mime="application/vnd.ms-excel", use_container_width=True)

        st.markdown("---")
        st.subheader("Filtered Export")
        ef_dept   = st.multiselect("Department", DEPARTMENTS, default=DEPARTMENTS, key="exp_dept")
        ef_status = st.multiselect("Status",     STATUSES,   default=STATUSES,   key="exp_stat")
        filtered  = fetch_all_assets(status_filter=ef_status, dept_filter=ef_dept)
        st.caption(f"{len(filtered)} records will be exported")
        st.download_button("⬇️ Download Filtered CSV",
            data=to_csv(filtered),
            file_name=f"filtered_inventory_{date.today().isoformat()}.csv",
            mime="text/csv")

        st.markdown("---")
        st.subheader("🗄️ Database Backup")
        st.caption("Download a full binary copy of the SQLite database file.")
        try:
            db_bytes = backup_db()
            st.download_button("⬇️ Download laptop_assets.db",
                data=db_bytes,
                file_name=f"laptop_assets_backup_{date.today().isoformat()}.db",
                mime="application/octet-stream")
        except Exception as e:
            st.error(f"Backup failed: {e}")

    with tab2:
        st.subheader("🔴 End-of-Life Report")
        eol_df = fetch_eol_assets()
        if eol_df.empty:
            st.success("✅ No EOL issues found across all assets!")
        else:
            st.dataframe(eol_df.style.apply(color_eol_row, axis=1),
                         use_container_width=True, hide_index=True)
            st.download_button("⬇️ Download EOL Report (CSV)",
                data=to_csv(eol_df),
                file_name=f"eol_report_{date.today().isoformat()}.csv",
                mime="text/csv", type="primary")

    with tab3:
        st.subheader("📊 Fleet Summary Report")
        r1, r2 = st.columns(2)
        with r1:
            st.markdown("**By Department**")
            dept_df = fetch_dept_breakdown()
            st.dataframe(dept_df, use_container_width=True, hide_index=True)
        with r2:
            st.markdown("**By Model**")
            model_df = fetch_model_breakdown()
            st.dataframe(model_df.style.apply(color_eol_row, axis=1),
                         use_container_width=True, hide_index=True)

        buf = io.StringIO()
        buf.write(f"FLEET SUMMARY REPORT — {datetime.now().strftime('%Y-%m-%d %H:%M')}\n\n")
        buf.write("BY DEPARTMENT\n")
        dept_df.to_csv(buf, index=False)
        buf.write("\nBY MODEL\n")
        model_df.to_csv(buf, index=False)
        st.download_button("⬇️ Download Summary (CSV)",
            data=buf.getvalue().encode(),
            file_name=f"summary_report_{date.today().isoformat()}.csv",
            mime="text/csv")


# ─────────────────────────────────────────────────────────────
# PAGE: AUDIT LOG
# ─────────────────────────────────────────────────────────────
elif nav == "📜 Audit Log":
    st.title("📜 Audit Log")
    st.caption("Complete history of every INSERT, UPDATE, and DELETE — auto-logged to SQLite.")

    col_a, col_b = st.columns([2, 1])
    filter_asset = col_a.text_input("Filter by Asset ID (leave blank for all)", "")
    limit        = col_b.selectbox("Show last", [50, 100, 250, 500], index=1)

    audit_df = fetch_audit_log(asset_id=filter_asset or None, limit=limit)

    if audit_df.empty:
        st.info("No audit records found yet.")
    else:
        def color_action(row):
            a = row.get("Action", "")
            if a == "DELETE": return ["background-color:#fee2e2"] * len(row)
            if a == "INSERT": return ["background-color:#dcfce7"] * len(row)
            if a == "UPDATE": return ["background-color:#e0f2fe"] * len(row)
            return [""] * len(row)

        st.dataframe(audit_df.style.apply(color_action, axis=1),
                     use_container_width=True, hide_index=True)
        st.download_button("⬇️ Export Audit Log (CSV)",
            data=to_csv(audit_df),
            file_name=f"audit_log_{date.today().isoformat()}.csv",
            mime="text/csv")


# ─────────────────────────────────────────────────────────────
# PAGE: SETTINGS
# ─────────────────────────────────────────────────────────────
elif nav == "⚙️ Settings":
    st.title("⚙️ Settings & Configuration")

    tab_eol, tab_import, tab_about = st.tabs(["🗓️ EOL Database", "📤 Bulk Import", "ℹ️ About"])

    with tab_eol:
        st.subheader("EOL Reference Database")
        st.caption("These model keywords are used for auto-detection when registering assets.")
        eol_ref = fetch_eol_reference()
        st.dataframe(eol_ref.style.apply(color_eol_row, axis=1),
                     use_container_width=True, hide_index=True, height=350)

        st.markdown("---")
        st.markdown("**Add / Update EOL Entry**")
        with st.form("eol_form"):
            c1, c2, c3 = st.columns(3)
            new_model  = c1.text_input("Model Keyword",      placeholder="ThinkPad T15")
            new_eol    = c2.text_input("EOL Date (YYYY-MM-DD)", placeholder="2026-12-31")
            new_mfr    = c3.text_input("Manufacturer",       placeholder="Lenovo")
            if st.form_submit_button("💾 Save EOL Entry"):
                try:
                    upsert_eol_reference(new_model, new_eol, new_mfr)
                    st.success(f"Saved: {new_model} → {new_eol}")
                    st.rerun()
                except Exception as e:
                    st.error(str(e))

    with tab_import:
        st.subheader("Bulk CSV Import")
        st.markdown("""
        Upload a CSV to bulk-import assets. Required columns:
        **`serial_number`**, **`hostname`**, **`user_id`**

        Optional: `asset_id, model, department, condition, status, location, warranty_expiry, eol_date, scan_date, notes`

        Asset IDs are auto-generated if omitted. Duplicate serials are skipped with an error report.
        """)
        uploaded = st.file_uploader("Choose CSV file", type=["csv"])
        if uploaded:
            try:
                import_df = pd.read_csv(uploaded)
                st.dataframe(import_df.head(5), use_container_width=True)
                st.caption(f"{len(import_df)} rows detected")
                if st.button("▶️ Import Now", type="primary"):
                    records = import_df.to_dict("records")
                    success, errors = bulk_insert_assets(records, changed_by="csv_import")
                    st.success(f"✅ Imported {success} records successfully.")
                    if errors:
                        st.warning(f"⚠️ {len(errors)} records skipped:")
                        for err in errors:
                            st.text(f"  {err['serial']}: {err['error']}")
            except Exception as e:
                st.error(f"Import error: {e}")

    with tab_about:
        st.markdown("""
        ### 💻 Laptop Asset Management System v3.0
        **Stack:** Python · SQLite · Streamlit

        **Database:** `data/laptop_assets.db` (SQLite, no server required)

        **Tables:**
        - `assets` — full inventory with EOL tracking
        - `audit_log` — every change logged automatically
        - `eol_reference` — model → EOL date lookup
        - `asset_counter` — thread-safe sequential Asset ID generator

        **Key features:**
        - 📷 USB barcode/serial scanner integration
        - 🔴 Automatic EOL detection (red highlight)
        - 🟡 Near-EOL warnings (6-month lookahead)
        - ⚠️ Duplicate serial detection
        - 📜 Full audit trail
        - 📥 CSV + Excel export
        - 🗄️ SQLite DB backup download
        - 📤 Bulk CSV import
        - 🗓️ EOL reference table editable from UI
        """)