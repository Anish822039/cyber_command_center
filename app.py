import streamlit as st
import sqlite3
import os
import feedparser
import pandas as pd
import plotly.graph_objects as go
import plotly.express as px
from pymongo import MongoClient
from bson.objectid import ObjectId
from streamlit.errors import StreamlitSecretNotFoundError
from datetime import datetime, date
import urllib.parse
from pathlib import Path

# --- PAGE CONFIG ---
st.set_page_config(
    page_title="SecOps & Career Command Center",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="collapsed"
)

# --- CUSTOM CYBER-HUD CSS ---
st.markdown("""
<style>
    /* Main background & subtle grid pattern */
    .stApp {
        background: radial-gradient(circle at top right, #0f172a 0%, #090d16 60%);
    }
    /* Glowing Hero Banner */
    .hero-banner {
        background: linear-gradient(135deg, rgba(0, 245, 212, 0.12) 0%, rgba(59, 130, 246, 0.12) 100%);
        border: 1px solid rgba(0, 245, 212, 0.3);
        border-radius: 16px;
        padding: 20px 24px;
        margin-bottom: 20px;
        box-shadow: 0 4px 25px rgba(0, 245, 212, 0.08);
    }
    .hero-title {
        font-size: 1.8rem;
        font-weight: 800;
        background: linear-gradient(90deg, #00F5D4, #38BDF8);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        margin: 0;
    }
    .hero-sub {
        color: #94A3B8;
        font-size: 0.9rem;
        margin-top: 4px;
    }
    /* Glassmorphism KPI Cards */
    .kpi-card {
        background: rgba(17, 24, 39, 0.75);
        border: 1px solid rgba(56, 189, 248, 0.25);
        border-radius: 14px;
        padding: 16px;
        text-align: center;
        backdrop-filter: blur(8px);
    }
    .kpi-label {
        color: #94A3B8;
        font-size: 0.8rem;
        text-transform: uppercase;
        letter-spacing: 1px;
    }
    .kpi-value {
        color: #F8FAFC;
        font-size: 1.6rem;
        font-weight: 700;
        margin-top: 4px;
    }
    .kpi-accent {
        color: #00F5D4;
    }
    /* News & Job Card Styling */
    .feed-card {
        background: rgba(17, 24, 39, 0.65);
        border-left: 3px solid #00F5D4;
        border-radius: 8px;
        padding: 12px 15px;
        margin-bottom: 10px;
    }
    .feed-card a {
        color: #E2E8F0 !important;
        text-decoration: none;
        font-weight: 600;
    }
    .feed-card a:hover {
        color: #00F5D4 !important;
    }
    .feed-meta {
        color: #64748B;
        font-size: 0.78rem;
        margin-top: 4px;
    }
    .badge {
        display: inline-block;
        padding: 2px 8px;
        font-size: 0.72rem;
        font-weight: 700;
        border-radius: 999px;
        background: rgba(0, 245, 212, 0.15);
        color: #00F5D4;
        border: 1px solid rgba(0, 245, 212, 0.4);
        margin-right: 6px;
    }
</style>
""", unsafe_allow_html=True)

# --- DATABASE SETUP (MongoDB Primary + SQLite Fallback) ---
DB_FILE = str(Path(__file__).resolve().parent / "command_center.db")


@st.cache_resource
def init_mongo_db():
    try:
        mongo_uri = st.secrets["MONGO_URI"]
    except (KeyError, StreamlitSecretNotFoundError):
        mongo_uri = os.getenv("MONGO_URI")

    if not mongo_uri:
        return None

    try:
        client = MongoClient(mongo_uri, serverSelectionTimeoutMS=5000)
        client.admin.command("ping")
        return client["cyber_command_center"]
    except Exception as e:
        st.warning(f"MongoDB connection failed ({e}). Falling back to local SQLite.")
        return None


mongo_db = init_mongo_db()
USE_MONGO = mongo_db is not None
if USE_MONGO:
    apps_collection = mongo_db["applications"]
    missions_collection = mongo_db["missions"]
    missions_collection.create_index("task_date")


def init_sqlite_db():
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("""
        CREATE TABLE IF NOT EXISTS daily_tasks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            task_date TEXT,
            category TEXT,
            task_desc TEXT,
            completed INTEGER DEFAULT 0
        )
    """)
    c.execute("""
        CREATE TABLE IF NOT EXISTS job_tracker (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            date_added TEXT,
            role TEXT,
            company TEXT,
            url TEXT,
            status TEXT
        )
    """)
    c.execute("""
        CREATE INDEX IF NOT EXISTS idx_daily_tasks_task_date
        ON daily_tasks (task_date)
    """)
    conn.commit()
    conn.close()


if not USE_MONGO:
    init_sqlite_db()


def seed_daily_tasks():
    today_str = str(date.today())
    day_name = datetime.now().strftime("%A")
    weekly_plan = {
        "Monday": [
            ("Recon & Labs", "Analyze 1 PCAP file in Wireshark & document suspicious TCP/DHCP flags"),
            ("Job Hunt", "Apply to 2 SOC Analyst / Cybersecurity Intern openings via LinkedIn"),
            ("Code Review", "Review 50 lines of your Port Scanner or Scapy Network Monitor code")
        ],
        "Tuesday": [
            ("AppSec", "Practice 1 OWASP Top 10 lab (SQLi or XSS) on PortSwigger Academy"),
            ("Job Hunt", "Send 2 direct LinkedIn connection notes to Security Engineers / Recruiters"),
            ("Threat Intel", "Read top 3 CVEs from CISA / The Hacker News and note mitigation steps")
        ],
        "Wednesday": [
            ("Defensive Sec", "Map a sample web app using STRIDE threat modeling & Data Flow Diagrams"),
            ("Job Hunt", "Apply to 2 VAPT / Junior Penetration Tester openings"),
            ("Build in Public", "Draft a short LinkedIn post sharing a technical takeaway from your lab")
        ],
        "Thursday": [
            ("Network Sec", "Run Nmap NSE scripts against a local VM & log open service banners"),
            ("Job Hunt", "Apply to 2 Python Security / Automation Developer openings"),
            ("Interview Prep", "Practice explaining CorrelateX insider-threat logic aloud for 3 minutes")
        ],
        "Friday": [
            ("SIEM & Logs", "Inspect Linux auth.log / Sysmon logs for brute-force & persistence IoCs"),
            ("Job Hunt", "Follow up on pending applications from earlier this week"),
            ("Code Upgrade", "Push a README or feature update to your GitHub portfolio")
        ],
        "Saturday": [
            ("CTF / Bug Bounty", "Inspect a HackerOne public disclosure report & replicate the recon steps"),
            ("Job Hunt", "Check fresh weekend internship listings across LinkedIn & Wellfound"),
            ("Weekly Review", "Audit completed tasks and prepare next week's focus areas")
        ],
        "Sunday": [
            ("System Hygiene", "Update Kali Linux VM tools and back up study notes"),
            ("Strategy", "Shortlist 5 target companies in Chennai, Bangalore, Coimbatore, or Remote"),
            ("Rest & Recharge", "Watch a movie or take a full screen break")
        ]
    }
    tasks_today = weekly_plan.get(day_name, weekly_plan["Monday"])

    if USE_MONGO:
        if missions_collection.count_documents({"task_date": today_str}) == 0:
            docs = [
                {
                    "task_date": today_str,
                    "category": cat,
                    "task_desc": desc,
                    "completed": 0,
                    "created_at": datetime.utcnow()
                }
                for cat, desc in tasks_today
            ]
            missions_collection.insert_many(docs)
    else:
        conn = sqlite3.connect(DB_FILE)
        c = conn.cursor()
        c.execute("SELECT COUNT(*) FROM daily_tasks WHERE task_date = ?", (today_str,))
        if c.fetchone()[0] == 0:
            for cat, desc in tasks_today:
                c.execute(
                    "INSERT INTO daily_tasks (task_date, category, task_desc, completed) VALUES (?, ?, ?, 0)",
                    (today_str, cat, desc)
                )
            conn.commit()
        conn.close()


def get_tasks_for_today(today_str):
    if USE_MONGO:
        docs = list(missions_collection.find({"task_date": today_str}).sort("_id", 1))
        if not docs:
            return pd.DataFrame(columns=["id", "task_date", "category", "task_desc", "completed"])
        for d in docs:
            d["id"] = str(d["_id"])
        return pd.DataFrame(docs)[["id", "task_date", "category", "task_desc", "completed"]]
    else:
        conn = sqlite3.connect(DB_FILE)
        try:
            return pd.read_sql_query("SELECT * FROM daily_tasks WHERE task_date = ?", conn, params=(today_str,))
        finally:
            conn.close()


def update_task_status(task_id, completed_int):
    if USE_MONGO:
        missions_collection.update_one({"_id": ObjectId(task_id)}, {"$set": {"completed": completed_int}})
    else:
        conn = sqlite3.connect(DB_FILE)
        conn.execute("UPDATE daily_tasks SET completed = ? WHERE id = ?", (completed_int, task_id))
        conn.commit()
        conn.close()


def insert_custom_mission(today_str, category, desc):
    if USE_MONGO:
        missions_collection.insert_one({
            "task_date": today_str,
            "category": category,
            "task_desc": desc,
            "completed": 0,
            "created_at": datetime.utcnow()
        })
    else:
        conn = sqlite3.connect(DB_FILE)
        conn.execute(
            "INSERT INTO daily_tasks (task_date, category, task_desc, completed) VALUES (?, ?, ?, 0)",
            (today_str, category, desc)
        )
        conn.commit()
        conn.close()


@st.cache_data(ttl=60)
def load_progress_history():
    if USE_MONGO:
        pipeline = [
            {
                "$group": {
                    "_id": "$task_date",
                    "total_tasks": {"$sum": 1},
                    "completed_tasks": {"$sum": "$completed"}
                }
            },
            {"$sort": {"_id": -1}}
        ]
        results = list(missions_collection.aggregate(pipeline))
        if not results:
            return pd.DataFrame(columns=["task_date", "total_tasks", "completed_tasks"])
        df = pd.DataFrame(results).rename(columns={"_id": "task_date"})
        return df[["task_date", "total_tasks", "completed_tasks"]]
    else:
        conn = sqlite3.connect(DB_FILE)
        try:
            return pd.read_sql_query(
                """
                SELECT task_date, COUNT(*) AS total_tasks, SUM(completed) AS completed_tasks
                FROM daily_tasks
                GROUP BY task_date
                ORDER BY task_date DESC
                """,
                conn
            )
        finally:
            conn.close()


@st.cache_data(ttl=60)
def load_missions_for_date(task_date):
    if USE_MONGO:
        docs = list(missions_collection.find({"task_date": task_date}).sort("_id", 1))
        if not docs:
            return pd.DataFrame(columns=["Category", "Mission", "completed"])
        df = pd.DataFrame(docs)
        return df[["category", "task_desc", "completed"]].rename(
            columns={"category": "Category", "task_desc": "Mission"}
        )
    else:
        conn = sqlite3.connect(DB_FILE)
        try:
            return pd.read_sql_query(
                """
                SELECT category AS Category, task_desc AS Mission, completed
                FROM daily_tasks
                WHERE task_date = ?
                ORDER BY id
                """,
                conn,
                params=(task_date,)
            )
        finally:
            conn.close()


def get_all_jobs():
    if USE_MONGO:
        docs = list(apps_collection.find().sort("_id", -1))
        if not docs:
            return pd.DataFrame(columns=["id", "date_added", "role", "company", "url", "status"])
        for d in docs:
            d["id"] = str(d["_id"])
        return pd.DataFrame(docs)[["id", "date_added", "role", "company", "url", "status"]]
    else:
        conn = sqlite3.connect(DB_FILE)
        try:
            return pd.read_sql_query("SELECT * FROM job_tracker ORDER BY id DESC", conn)
        finally:
            conn.close()


def insert_job(today_str, role, company, url, status):
    if USE_MONGO:
        apps_collection.insert_one({
            "date_added": today_str,
            "role": role,
            "company": company,
            "url": url,
            "status": status,
            "created_at": datetime.utcnow()
        })
    else:
        conn = sqlite3.connect(DB_FILE)
        conn.execute(
            "INSERT INTO job_tracker (date_added, role, company, url, status) VALUES (?, ?, ?, ?, ?)",
            (today_str, role, company, url, status)
        )
        conn.commit()
        conn.close()


def delete_jobs(ids_to_delete):
    if USE_MONGO:
        object_ids = [ObjectId(i) for i in ids_to_delete]
        apps_collection.delete_many({"_id": {"$in": object_ids}})
    else:
        conn = sqlite3.connect(DB_FILE)
        placeholders = ",".join("?" for _ in ids_to_delete)
        conn.execute(f"DELETE FROM job_tracker WHERE id IN ({placeholders})", ids_to_delete)
        conn.commit()
        conn.close()


def update_job(job_id, role, company, url, status):
    if USE_MONGO:
        apps_collection.update_one(
            {"_id": ObjectId(job_id)},
            {"$set": {"role": role, "company": company, "url": url, "status": status}}
        )
    else:
        conn = sqlite3.connect(DB_FILE)
        conn.execute(
            "UPDATE job_tracker SET role = ?, company = ?, url = ?, status = ? WHERE id = ?",
            (role, company, url, status, job_id)
        )
        conn.commit()
        conn.close()


seed_daily_tasks()


@st.cache_data(ttl=1800)
def fetch_rss(url, limit=6):
    try:
        feed = feedparser.parse(url)
        return [
            {
                "title": entry.get("title", "No Title"),
                "link": entry.get("link", "#"),
                "published": entry.get("published", entry.get("updated", "Recent"))
            }
            for entry in feed.entries[:limit]
        ]
    except Exception:
        return []


# --- LOAD DATA ---
today_str = str(date.today())
tasks_df = get_tasks_for_today(today_str)
jobs_df = get_all_jobs()

completed_count = int(tasks_df["completed"].sum()) if not tasks_df.empty else 0
total_tasks = len(tasks_df)
completion_pct = int((completed_count / total_tasks) * 100) if total_tasks > 0 else 0
storage_badge = "MongoDB Atlas Synced" if USE_MONGO else "Local SQLite Mode"

# --- HERO HEADER ---
st.markdown(f"""
<div class="hero-banner">
    <div class="hero-title">🛡️ SECOPS & CAREER COMMAND CENTER</div>
    <div class="hero-sub">🟢 SYSTEM ONLINE  |  {datetime.now().strftime('%A, %d %B %Y')}  |  {storage_badge}</div>
</div>
""", unsafe_allow_html=True)

# --- GLASSMORPHISM KPI ROW ---
k1, k2, k3, k4 = st.columns(4)
with k1:
    st.markdown(f"""
    <div class="kpi-card">
        <div class="kpi-label">Daily Mission Readiness</div>
        <div class="kpi-value kpi-accent">{completion_pct}%</div>
    </div>""", unsafe_allow_html=True)
with k2:
    st.markdown(f"""
    <div class="kpi-card">
        <div class="kpi-label">Tasks Completed</div>
        <div class="kpi-value">{completed_count} / {total_tasks}</div>
    </div>""", unsafe_allow_html=True)
with k3:
    st.markdown(f"""
    <div class="kpi-card">
        <div class="kpi-label">Tracked Applications</div>
        <div class="kpi-value kpi-accent">{len(jobs_df)}</div>
    </div>""", unsafe_allow_html=True)
with k4:
    st.markdown("""
    <div class="kpi-card">
        <div class="kpi-label">Target Focus</div>
        <div class="kpi-value" style="font-size:1.25rem; padding-top:6px;">SOC • VAPT • Python</div>
    </div>""", unsafe_allow_html=True)

st.write("")

# --- NAVIGATION TABS ---
tab_tasks, tab_jobs, tab_intel, tab_matcher = st.tabs([
    "✅ Daily Missions & Analytics",
    "💼 LinkedIn & Job Pipeline",
    "🌐 Live Threat & World Intel",
    "🎯 Skill Radar & Matcher"
])

# ==========================================
# TAB 1: DAILY MISSIONS + VISUAL GAUGE
# ==========================================
with tab_tasks:
    if "show_progress_history" not in st.session_state:
        st.session_state.show_progress_history = False

    history_label = (
        "📜 Hide Progress History"
        if st.session_state.show_progress_history
        else "📜 Progress History"
    )
    if st.button(history_label, key="toggle_progress_history"):
        st.session_state.show_progress_history = not st.session_state.show_progress_history

    if st.session_state.show_progress_history:
        st.subheader("📅 Daily Progress History")
        history_df = load_progress_history()

        if history_df.empty:
            st.info("No daily progress history is available yet.")
        else:
            history_df["progress"] = (
                history_df["completed_tasks"] / history_df["total_tasks"] * 100
            ).round().astype(int).astype(str) + "%"
            history_df = history_df.rename(columns={
                "task_date": "Date",
                "completed_tasks": "Completed",
                "total_tasks": "Total Tasks",
                "progress": "Progress"
            })
            st.dataframe(history_df, hide_index=True, width="stretch")

            selected_date = st.selectbox(
                "View missions for",
                history_df["Date"].tolist(),
                key="progress_history_date"
            )
            day_tasks_df = load_missions_for_date(selected_date)
            day_tasks_df["Status"] = day_tasks_df["completed"].map({
                1: "✅ Complete",
                0: "⬜ Pending"
            })
            st.dataframe(
                day_tasks_df[["Category", "Mission", "Status"]],
                hide_index=True,
                width="stretch"
            )

    col_list, col_chart = st.columns([3, 2])

    with col_list:
        st.subheader("🎯 Today's Assigned Missions")
        for _, row in tasks_df.iterrows():
            checked = st.checkbox(
                f"[{row['category']}] {row['task_desc']}",
                value=bool(row["completed"]),
                key=f"task_{row['id']}"
            )
            if int(checked) != int(row["completed"]):
                update_task_status(row["id"], int(checked))
                load_progress_history.clear()
                load_missions_for_date.clear()
                st.rerun()

        with st.expander("➕ Assign Custom Mission"):
            new_cat = st.selectbox("Category", ["Job Hunt", "Recon & Labs", "Interview Prep", "DevOps / ML"])
            new_desc = st.text_input("Task Description")
            if st.button("Add Mission", type="primary") and new_desc.strip():
                insert_custom_mission(today_str, new_cat, new_desc.strip())
                load_progress_history.clear()
                load_missions_for_date.clear()
                st.rerun()

    with col_chart:
        st.subheader("📊 Execution Gauge")
        fig_gauge = go.Figure(go.Indicator(
            mode="gauge+number",
            value=completion_pct,
            number={'suffix': "%", 'font': {'color': '#00F5D4', 'size': 42}},
            gauge={
                'axis': {'range': [0, 100], 'tickcolor': "#64748B"},
                'bar': {'color': "#00F5D4"},
                'bgcolor': "rgba(17, 24, 39, 0.8)",
                'borderwidth': 1,
                'bordercolor': "#334155",
                'steps': [
                    {'range': [0, 40], 'color': 'rgba(239, 68, 68, 0.2)'},
                    {'range': [40, 80], 'color': 'rgba(56, 189, 248, 0.2)'},
                    {'range': [80, 100], 'color': 'rgba(0, 245, 212, 0.25)'}
                ]
            }
        ))
        fig_gauge.update_layout(
            height=260,
            margin=dict(l=20, r=20, t=20, b=10),
            paper_bgcolor="rgba(0,0,0,0)",
            font={'color': "#E2E8F0"}
        )
        st.plotly_chart(fig_gauge, width="stretch")

# ==========================================
# TAB 2: LINKEDIN LAUNCHERS + PIPELINE CHART
# ==========================================
with tab_jobs:
    st.subheader("⚡ One-Tap 24-Hour LinkedIn Search Launchers")
    role_queries = [
        ("SOC Analyst / Cybersecurity Analyst", "Cybersecurity Analyst OR SOC Analyst", "India"),
        ("Cybersecurity Internship (India)", "Cybersecurity Intern OR Security Intern", "India"),
        ("VAPT / Penetration Tester", "VAPT OR Penetration Tester", "India"),
        ("Python Security Developer", "Python Security Developer", "India"),
        ("Tamil Nadu / Chennai / Coimbatore", "Cybersecurity", "Tamil Nadu, India")
    ]

    cols = st.columns(len(role_queries))
    for idx, (label, keywords, location) in enumerate(role_queries):
        linkedin_url = f"https://www.linkedin.com/jobs/search/?keywords={urllib.parse.quote(keywords)}&location={urllib.parse.quote(location)}&f_TPR=r86400"
        with cols[idx]:
            st.link_button(f"🔗 {label}", linkedin_url, width="stretch")

    st.divider()
    c_feed, c_pipe = st.columns([3, 2])

    with c_feed:
        st.subheader("🌐 Live Security Openings Feed")
        remotive_jobs = fetch_rss("https://remotive.com/remote-jobs/feed/cyber-security", limit=5)
        if remotive_jobs:
            for job in remotive_jobs:
                st.markdown(f"""
                <div class="feed-card">
                    <span class="badge">LIVE OPENING</span>
                    <a href="{job['link']}" target="_blank">{job['title']} ↗</a>
                    <div class="feed-meta">Posted: {job['published']}</div>
                </div>
                """, unsafe_allow_html=True)
        else:
            st.info("Use the LinkedIn 24-hour buttons above for live India listings.")

    with c_pipe:
        st.subheader("📈 Application Funnel")
        if not jobs_df.empty:
            status_counts = jobs_df["status"].value_counts().reset_index()
            status_counts.columns = ["Status", "Count"]
            fig_pie = px.pie(
                status_counts,
                values="Count",
                names="Status",
                hole=0.55,
                color_discrete_sequence=["#00F5D4", "#38BDF8", "#818CF8", "#F472B6", "#34D399"]
            )
            fig_pie.update_layout(
                height=260,
                margin=dict(l=10, r=10, t=10, b=10),
                paper_bgcolor="rgba(0,0,0,0)",
                font={'color': "#E2E8F0"}
            )
            st.plotly_chart(fig_pie, width="stretch")
        else:
            st.info("Log your first application below to generate your pipeline chart.")

    st.subheader("🗂️ Application & LinkedIn URL Tracker")
    with st.form("add_job_form", clear_on_submit=True):
        f1, f2, f3, f4 = st.columns([2, 2, 3, 1.5])
        role_in = f1.text_input("Role Title")
        comp_in = f2.text_input("Company")
        url_in = f3.text_input("LinkedIn URL")
        status_in = f4.selectbox("Status", ["Saved", "Applied", "Follow-Up", "Interview", "Offer"])
        if st.form_submit_button("💾 Save Application", type="primary") and role_in and comp_in:
            insert_job(today_str, role_in, comp_in, url_in, status_in)
            st.rerun()

    if not jobs_df.empty:
        st.markdown("#### 📋 Saved Applications (Edit Status or Delete)")
        edit_df = jobs_df[["id", "date_added", "role", "company", "status", "url"]].copy()
        edit_df["Delete"] = False

        edited_df = st.data_editor(
            edit_df,
            column_config={
                "id": None,
                "date_added": st.column_config.TextColumn("Date", disabled=True),
                "role": st.column_config.TextColumn("Role"),
                "company": st.column_config.TextColumn("Company"),
                "status": st.column_config.SelectboxColumn(
                    "Status",
                    options=["Saved", "Applied", "Follow-Up", "Interview", "Offer"]
                ),
                "url": st.column_config.LinkColumn("LinkedIn Link"),
                "Delete": st.column_config.CheckboxColumn("🗑️ Delete?", default=False)
            },
            width="stretch",
            hide_index=True,
            key="job_tracker_editor"
        )

        col_save, col_del = st.columns([1, 1])

        with col_del:
            if st.button("🗑️ Delete Selected Rows", type="secondary", width="stretch"):
                ids_to_delete = edited_df[edited_df["Delete"] == True]["id"].tolist()
                if ids_to_delete:
                    delete_jobs(ids_to_delete)
                    st.rerun()
                else:
                    st.warning("Tick the 'Delete?' checkbox on the row(s) you want to remove first.")

        with col_save:
            if st.button("✅ Save Status / Table Changes", type="primary", width="stretch"):
                for _, row in edited_df.iterrows():
                    if not row["Delete"]:
                        update_job(row["id"], row["role"], row["company"], row["url"], row["status"])
                st.success("Tracker updated!")
                st.rerun()

# ==========================================
# TAB 3: CYBER & WORLD INTELLIGENCE CARDS
# ==========================================
with tab_intel:
    col_cyber, col_world = st.columns(2)

    with col_cyber:
        st.subheader("🚨 Cybersecurity & Threat Advisories")
        thn_news = fetch_rss("https://feeds.feedburner.com/TheHackersNews", limit=6)
        for item in thn_news:
            st.markdown(f"""
            <div class="feed-card">
                <span class="badge">THREAT INTEL</span>
                <a href="{item['link']}" target="_blank">{item['title']} ↗</a>
                <div class="feed-meta">{item['published']}</div>
            </div>
            """, unsafe_allow_html=True)

    with col_world:
        st.subheader("🌍 Global & Tech Headlines")
        world_news = fetch_rss("https://feeds.bbci.co.uk/news/world/rss.xml", limit=6)
        for item in world_news:
            st.markdown(f"""
            <div class="feed-card" style="border-left-color: #38BDF8;">
                <span class="badge" style="color:#38BDF8; border-color:rgba(56,189,248,0.4); background:rgba(56,189,248,0.12);">WORLD NEWS</span>
                <a href="{item['link']}" target="_blank">{item['title']} ↗</a>
                <div class="feed-meta">{item['published']}</div>
            </div>
            """, unsafe_allow_html=True)

# ==========================================
# TAB 4: SKILL RADAR & RESUME MATCHER
# ==========================================
with tab_matcher:
    c_radar, c_match = st.columns([2, 3])

    with c_radar:
        st.subheader("🕸️ Your SecOps Skill Profile")
        categories = ["Network Sec (Nmap/Wireshark)", "Python & Scapy", "AppSec (OWASP)", "Threat Modeling (STRIDE)", "SIEM & Log Analysis"]
        scores = [85, 80, 70, 75, 72]

        fig_radar = go.Figure(go.Scatterpolar(
            r=scores + [scores[0]],
            theta=categories + [categories[0]],
            fill='toself',
            fillcolor='rgba(0, 245, 212, 0.2)',
            line=dict(color='#00F5D4', width=2)
        ))
        fig_radar.update_layout(
            polar=dict(
                bgcolor="rgba(17, 24, 39, 0.6)",
                radialaxis=dict(visible=True, range=[0, 100], gridcolor="#334155", tickfont={'size': 10}),
                angularaxis=dict(gridcolor="#334155", tickfont={'size': 11, 'color': '#E2E8F0'})
            ),
            showlegend=False,
            height=330,
            margin=dict(l=40, r=40, t=20, b=20),
            paper_bgcolor="rgba(0,0,0,0)"
        )
        st.plotly_chart(fig_radar, width="stretch")

    with c_match:
        st.subheader("🎯 Job Description Keyword Scanner")
        my_skills = {
            "python", "scapy", "nmap", "wireshark", "siem", "linux", "kali",
            "tcp", "dhcp", "owasp", "stride", "threat modeling", "log analysis",
            "incident response", "vulnerability", "network security", "git", "sql"
        }
        jd_text = st.text_area("Paste any LinkedIn Job Description here:", height=190)
        if st.button("⚡ Scan Match Score", type="primary") and jd_text.strip():
            jd_lower = jd_text.lower()
            matched = sorted([s for s in my_skills if s in jd_lower])
            target_keywords = [
                "soc", "vapt", "burp suite", "metasploit", "splunk", "wazuh",
                "iso 27001", "grc", "active directory", "aws", "docker", "firewall", "ids", "ips"
            ]
            missing = sorted([k for k in target_keywords if k in jd_lower and k not in my_skills])

            st.success(f"**Matched Core Skills ({len(matched)}):** {', '.join(matched) if matched else 'None detected'}")
            if missing:
                st.warning(f"**Keywords in JD to Highlight or Study ({len(missing)}):** {', '.join(missing)}")
            else:
                st.info("Strong keyword alignment across standard security terms!")