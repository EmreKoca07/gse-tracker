"""
app.py
------
The web app of the GSE Improvement Tracker, made with Streamlit.

The app runs on ONE central server. Everybody opens it in their browser
(laptop or phone), from any site, and works in the same live database.

Start it with:   streamlit run app.py
"""

import io
from datetime import date, datetime

import pandas as pd
import qrcode
import streamlit as st

import database as db
from sample_data import load_sample_data

st.set_page_config(page_title="GSE Improvement Tracker", page_icon="🛰️", layout="wide")

conn = db.connect()
db.create_tables(conn)
load_sample_data(conn)

LABELS = {"code": "ID", "eq_id": "Equipment ID", "equipment_name": "Equipment", "gse_type": "GSE type",
          "description": "Finding", "category": "Category", "priority": "Priority", "status": "Status",
          "owner": "Owner", "due_date": "Due date", "report_ref": "Report ref.", "source": "Source",
          "reported_by": "Reported by", "site": "Seen at", "equipment_site": "Equipment is now at",
          "updated": "Last update", "updated_by": "Updated by"}

# ---------------------------------------------------------------- who is using the app?
# In a real system people log in with their company account (single sign-on),
# and their role decides what they can do. Here you simply choose.
st.sidebar.title("🛰️ GSE Tracker")
user = st.sidebar.text_input("Your name", value="Emre Koca")
role = st.sidebar.selectbox("Your role", ["Reviewer", "Reporter (on site)", "Admin"],
                            help="Reporters can report problems and move equipment. "
                                 "Reviewers and admins can also review and edit findings.")

# A QR code on an item opens the app with ?eq=<ID>  ->  go straight to the report form.
qr_item = st.query_params.get("eq")

if role.startswith("Reporter"):
    pages = ["Report a problem", "Dashboard", "Equipment & locations"]
else:
    inbox = sum(1 for f in db.list_findings(conn) if f["status"] == "Submitted")
    pages = ["Dashboard", "Report a problem", f"Review inbox ({inbox})", "Findings",
             "Equipment & locations", "QR codes", "Data check", "History", "Import / Export",
             "How it works online"]
page = st.sidebar.radio("Menu", pages, index=pages.index("Report a problem") if qr_item else 0)
st.sidebar.caption("Prototype by Emre Koca · all data is fictional example data.")


def findings_table():
    return pd.DataFrame(db.list_findings(conn))


def is_overdue(row):
    return bool(row["due_date"]) and row["status"] != "Done" and row["due_date"] < date.today().isoformat()


# ================================================================ DASHBOARD (live)
if page == "Dashboard":
    st.title("GSE Improvement Tracker")

    # This part refreshes itself every 5 seconds: when somebody on another site
    # reports or changes something, you see it here without reloading.
    @st.fragment(run_every="5s")
    def live_dashboard():
        st.caption(f"🟢 Live · updated {datetime.now().strftime('%H:%M:%S')} · example data")
        df = findings_table()
        active = df[df["status"] != "Done"]
        c1, c2, c3, c4, c5 = st.columns(5)
        c1.metric("Total findings", len(df))
        c2.metric("New reports to review", int((df["status"] == "Submitted").sum()))
        c3.metric("Open", int(active["status"].isin(["Open", "In progress"]).sum()))
        c4.metric("Open & high priority", int((active["priority"] == "High").sum()))
        c5.metric("Overdue", int(df.apply(is_overdue, axis=1).sum()))

        left, right = st.columns(2)
        with left:
            st.subheader("Findings by status")
            st.bar_chart(df["status"].value_counts().reindex(db.STATUSES, fill_value=0))
        with right:
            st.subheader("Equipment per site")
            st.bar_chart(pd.DataFrame(db.list_equipment(conn))["site"].value_counts())

        st.subheader("⚠️ Needs attention")
        attention = active[(active["priority"] == "High") | active.apply(is_overdue, axis=1) |
                           (active["status"] == "Submitted")]
        st.dataframe(attention[["code", "equipment_name", "description", "priority", "status",
                                "owner", "due_date", "equipment_site"]].rename(columns=LABELS),
                     hide_index=True, width="stretch")

    live_dashboard()

# ================================================================ REPORT A PROBLEM
elif page == "Report a problem":
    st.title("📱 Report a problem")
    st.write("Anyone can report a problem with a GSE item in one minute, also on a phone. "
             "Scan the QR code on the item, and the item is filled in for you.")
    equipment = db.list_equipment(conn)
    ids = [e["eq_id"] for e in equipment]
    start = ids.index(qr_item) if qr_item in ids else 0
    with st.form("report", clear_on_submit=True):
        eq = st.selectbox("Equipment", equipment, index=start,
                          format_func=lambda e: f"{e['eq_id']} · {e['name']}")
        where = st.selectbox("Where are you?", db.SITES, index=db.SITES.index(equipment[start]["site"]))
        desc = st.text_area("What is the problem?")
        category = st.selectbox("Type of problem", db.CATEGORIES)
        moved = st.checkbox("The item is not at its registered site: update its location to where I am")
        sent = st.form_submit_button("📨 Send report", type="primary")
    if sent:
        if not desc.strip():
            st.error("Please describe the problem.")
        else:
            code = db.add_finding(conn, {"eq_id": eq["eq_id"], "description": desc.strip(),
                                         "category": category, "status": "Submitted",
                                         "source": "Reported by user", "site": where}, user)
            if moved and where != eq["site"]:
                db.move_equipment(conn, eq["eq_id"], where, user, "Updated by a report")
            st.success(f"Thank you! Report {code} was sent. A reviewer will check it.")

# ================================================================ REVIEW INBOX
elif page.startswith("Review inbox"):
    st.title("📥 Review inbox")
    st.write("New reports from people on site. Check each one, then accept it as a finding "
             "(with a priority, owner and due date) or reject it.")
    new = [f for f in db.list_findings(conn) if f["status"] == "Submitted"]
    if not new:
        st.success("No new reports. ✅")
    for f in new:
        with st.container(border=True):
            st.markdown(f"**{f['code']} · {f['equipment_name']}** ({f['eq_id']})  \n"
                        f"{f['description']}  \n"
                        f"_Reported by {f['reported_by']} at {f['site']} · {f['created']}_")
            a, b, c, d = st.columns(4)
            prio = a.selectbox("Priority", db.PRIORITIES, key=f"p{f['code']}")
            owner = b.text_input("Owner", key=f"o{f['code']}")
            due = c.date_input("Due date", value=None, key=f"d{f['code']}")
            d.write("")
            if d.button("✅ Accept", key=f"a{f['code']}"):
                db.update_finding(conn, f["code"], {"status": "Open", "priority": prio, "owner": owner,
                                                    "due_date": due.isoformat() if due else ""}, user)
                st.rerun()
            if d.button("✖ Reject", key=f"r{f['code']}"):
                db.update_finding(conn, f["code"], {"status": "Done", "report_ref": "Rejected in review"}, user)
                st.rerun()

# ================================================================ FINDINGS
elif page == "Findings":
    st.title("Findings")
    df = findings_table()
    f1, f2, f3, f4 = st.columns(4)
    status = f1.multiselect("Status", db.STATUSES, default=["Open", "In progress"])
    priority = f2.multiselect("Priority", db.PRIORITIES, default=db.PRIORITIES)
    site = f3.multiselect("Equipment site", db.SITES, default=db.SITES)
    search = f4.text_input("Search text")
    shown = df[df["status"].isin(status) & df["priority"].isin(priority) & df["equipment_site"].isin(site)]
    if search:
        shown = shown[shown["description"].str.contains(search, case=False) |
                      shown["equipment_name"].str.contains(search, case=False)]
    st.write(f"{len(shown)} of {len(df)} findings")
    st.dataframe(shown[["code", "equipment_name", "description", "category", "priority", "status",
                        "owner", "due_date", "equipment_site", "source", "updated"]].rename(columns=LABELS),
                 hide_index=True, width="stretch")

    st.subheader("Edit a finding")
    code = st.selectbox("Choose finding", df["code"],
                        format_func=lambda c: f"{c} · {df.loc[df.code == c, 'description'].values[0]}")
    f = df[df.code == code].iloc[0]
    with st.form("edit"):
        a, b, c = st.columns(3)
        new_status = a.selectbox("Status", db.STATUSES, index=db.STATUSES.index(f["status"]))
        new_priority = b.selectbox("Priority", db.PRIORITIES, index=db.PRIORITIES.index(f["priority"]))
        new_owner = c.text_input("Owner", f["owner"] or "")
        d1, d2 = st.columns(2)
        new_due = d1.text_input("Due date (YYYY-MM-DD)", f["due_date"] or "")
        new_ref = d2.text_input("Report reference", f["report_ref"] or "")
        new_desc = st.text_area("Finding", f["description"])
        save = st.form_submit_button("💾 Save changes")
    if save:
        db.update_finding(conn, code, {"status": new_status, "priority": new_priority, "owner": new_owner,
                                       "due_date": new_due, "report_ref": new_ref, "description": new_desc}, user)
        st.success(f"{code} saved. The change is in the history.")
        st.rerun()

# ================================================================ EQUIPMENT & LOCATIONS
elif page == "Equipment & locations":
    st.title("📍 Equipment & locations")
    st.write("Where is every GSE item right now? Items move between sites, so every move is registered.")
    eq = pd.DataFrame(db.list_equipment(conn))
    df = findings_table()
    open_count = df[df.status != "Done"].groupby("eq_id").size()
    eq["Open findings"] = eq["eq_id"].map(open_count).fillna(0).astype(int)
    st.dataframe(eq.rename(columns={"eq_id": "ID", "name": "Name", "gse_type": "GSE type",
                                    "site": "Current site", "responsible": "Responsible"}),
                 hide_index=True, width="stretch")

    st.subheader("Move an item")
    with st.form("move"):
        a, b = st.columns(2)
        item = a.selectbox("Item", db.list_equipment(conn), format_func=lambda e: f"{e['eq_id']} · {e['name']} (now: {e['site']})")
        to_site = b.selectbox("New site", db.SITES)
        note = st.text_input("Reason (optional)", placeholder="e.g. for thermal vacuum test")
        if st.form_submit_button("🚚 Register move"):
            if to_site == item["site"]:
                st.warning("The item is already at this site.")
            else:
                db.move_equipment(conn, item["eq_id"], to_site, user, note)
                st.success(f"{item['eq_id']} moved to {to_site}.")
                st.rerun()

    st.subheader("Movement history")
    st.dataframe(pd.DataFrame(db.list_movements(conn))[["moved_at", "eq_id", "name", "from_site", "to_site",
                                                        "moved_by", "note"]]
                 .rename(columns={"moved_at": "When", "eq_id": "ID", "name": "Item", "from_site": "From",
                                  "to_site": "To", "moved_by": "By", "note": "Reason"}),
                 hide_index=True, width="stretch")

    if not role.startswith("Reporter"):
        with st.expander("➕ Add equipment"):
            with st.form("add_eq", clear_on_submit=True):
                a, b = st.columns(2)
                eq_id = a.text_input("ID (e.g. MGSE-04)")
                name = b.text_input("Name")
                c, d, e = st.columns(3)
                gse_type = c.selectbox("GSE type", db.GSE_TYPES)
                site = d.selectbox("Site", db.SITES)
                responsible = e.text_input("Responsible")
                if st.form_submit_button("Add"):
                    try:
                        db.add_equipment(conn, eq_id, name, gse_type, site, responsible)
                        st.success(f"{eq_id} added.")
                        st.rerun()
                    except Exception:
                        st.error("This ID already exists, or a field is empty.")

# ================================================================ QR CODES
elif page == "QR codes":
    st.title("🏷️ QR codes for the equipment")
    st.write("Print these and stick them on the items. Scanning one with a phone opens the report form "
             "with the item already filled in.")
    default_base = "http://localhost:8501"
    try:
        url = getattr(st.context, "url", None)
        if url:
            default_base = url.split("?")[0].rstrip("/")
    except Exception:
        pass
    base = st.text_input("Address of the app on the company network", value=default_base)
    cols = st.columns(4)
    for i, e in enumerate(db.list_equipment(conn)):
        img = qrcode.make(f"{base}/?eq={e['eq_id']}")
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        with cols[i % 4]:
            st.image(buf.getvalue(), width=160)
            st.markdown(f"**{e['eq_id']}**  \n{e['name']}")
            st.download_button("Download", buf.getvalue(), file_name=f"QR_{e['eq_id']}.png", key=e["eq_id"])

# ================================================================ DATA CHECK
elif page == "Data check":
    st.title("Data check")
    st.write("Automatic check that the database stays **complete and correct**.")
    problems = db.quality_check(conn)
    if not problems:
        st.success("✅ No problems found.")
    else:
        st.warning(f"{len(problems)} points need attention.")
        st.dataframe(pd.DataFrame(problems, columns=["Finding", "Problem"]), hide_index=True, width="stretch")

# ================================================================ HISTORY
elif page == "History":
    st.title("Change history")
    st.write("Every change is logged: who changed what, and when (traceability).")
    hist = pd.DataFrame(db.list_history(conn))
    st.dataframe(hist.drop(columns=["id"]).rename(columns={
        "finding_code": "Finding", "changed_at": "When", "changed_by": "Who", "field": "Field",
        "old_value": "Old value", "new_value": "New value"}), hide_index=True, width="stretch")

# ================================================================ IMPORT / EXPORT
elif page == "Import / Export":
    st.title("Import / Export")
    st.subheader("Export to Excel")
    buffer = io.BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        findings_table().drop(columns=["created"]).rename(columns=LABELS).to_excel(writer, sheet_name="Findings", index=False)
        pd.DataFrame(db.list_equipment(conn)).to_excel(writer, sheet_name="Equipment", index=False)
        pd.DataFrame(db.list_movements(conn)).to_excel(writer, sheet_name="Movements", index=False)
    st.download_button("⬇️ Download Excel", buffer.getvalue(), file_name="gse_findings.xlsx")

    st.subheader("Import findings from Excel (e.g. the audit report list)")
    st.write("Columns: Equipment ID, Finding, Category, Priority, Status, Owner, Due date, Report ref.")
    uploaded = st.file_uploader("Excel file", type=["xlsx"])
    if uploaded:
        new = pd.read_excel(uploaded).fillna("")
        known = {e["eq_id"] for e in db.list_equipment(conn)}
        added, skipped = 0, []
        for i, row in new.iterrows():
            # Check every row first, so no wrong data enters the database.
            if row.get("Equipment ID") not in known:
                skipped.append(f"Row {i + 2}: unknown equipment ID '{row.get('Equipment ID')}'")
            elif row.get("Priority") not in db.PRIORITIES or row.get("Status") not in db.STATUSES:
                skipped.append(f"Row {i + 2}: priority or status not in the allowed list")
            elif not str(row.get("Finding")).strip():
                skipped.append(f"Row {i + 2}: empty finding")
            else:
                db.add_finding(conn, {"eq_id": row["Equipment ID"], "description": row["Finding"],
                                      "category": row.get("Category", ""), "priority": row["Priority"],
                                      "status": row["Status"], "owner": row.get("Owner", ""),
                                      "due_date": str(row.get("Due date", ""))[:10],
                                      "report_ref": row.get("Report ref.", "")}, user)
                added += 1
        st.success(f"{added} findings imported.")
        for s in skipped:
            st.error(s)

# ================================================================ HOW IT WORKS ONLINE
elif page == "How it works online":
    st.title("🌐 How it works online")
    st.graphviz_chart("""
        digraph {
            rankdir=LR; node [shape=box, style="rounded,filled", fillcolor="#eef6fc", fontname="Helvetica"];
            phone [label="📱 Phone on site\\n(scan QR, report)"];
            laptop [label="💻 Laptop\\n(review, edit)"];
            other [label="💻 Other site\\n(Noordwijk, supplier)"];
            server [label="🖥️ Web app on central server\\n(company network)", fillcolor="#0f2a44", fontcolor="white"];
            dbase [label="🗄️ One central database\\n(always up to date)", fillcolor="#0f2a44", fontcolor="white"];
            excel [label="📊 Excel export\\n(reports)"];
            phone -> server; laptop -> server; other -> server; server -> dbase; dbase -> server; server -> excel;
        }
    """)
    st.markdown("""
**How data is collected from people**
1. **Start:** import the findings from the audit report once (Excel import).
2. **Every day:** people on site report problems with a **QR code + phone form**, in one minute.
3. **Review:** a reviewer checks every new report and gives it a **priority, owner and due date**.
4. **Locations:** every time an item moves, it is **registered**, so everybody knows where it is.
5. **Control:** the **data check** and the **history** keep the database correct and traceable.

**From prototype to real system**
- Run the app on a **central server** in the company network: everybody uses the same live data, from every site.
- Replace the SQLite file with a **central database server** (e.g. PostgreSQL), or connect to **SharePoint lists**.
- **Log in with the company account** (single sign-on), with roles: reporter, reviewer, admin.
- Add **e-mail notifications** to owners when a finding is assigned or overdue.
""")
