import streamlit as st
import os
import feedparser
import pandas as pd
import plotly.graph_objects as go
import plotly.express as px
from pymongo import MongoClient
from streamlit.errors import StreamlitSecretNotFoundError
from datetime import datetime
import certifi

# --- PAGE CONFIG ---
st.set_page_config(
    page_title="Anish Venkatesan | SecOps & Security Engineering Portfolio",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="collapsed"
)

# --- CUSTOM CYBER-HUD CSS ---
st.markdown("""
<style>
    .stApp {
        background: radial-gradient(circle at top right, #0f172a 0%, #090d16 60%);
    }
    .hero-banner {
        background: linear-gradient(135deg, rgba(0, 245, 212, 0.12) 0%, rgba(59, 130, 246, 0.12) 100%);
        border: 1px solid rgba(0, 245, 212, 0.3);
        border-radius: 16px;
        padding: 22px 26px;
        margin-bottom: 20px;
        box-shadow: 0 4px 25px rgba(0, 245, 212, 0.08);
    }
    .hero-title {
        font-size: 1.85rem;
        font-weight: 800;
        background: linear-gradient(90deg, #00F5D4, #38BDF8);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        margin: 0;
    }
    .hero-sub {
        color: #94A3B8;
        font-size: 0.92rem;
        margin-top: 6px;
    }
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
        font-size: 0.78rem;
        text-transform: uppercase;
        letter-spacing: 1px;
    }
    .kpi-value {
        color: #F8FAFC;
        font-size: 1.55rem;
        font-weight: 700;
        margin-top: 4px;
    }
    .kpi-accent {
        color: #00F5D4;
    }
    .project-card {
        background: rgba(17, 24, 39, 0.78);
        border: 1px solid rgba(0, 245, 212, 0.28);
        border-radius: 14px;
        padding: 18px 20px;
        margin-bottom: 14px;
    }
    .project-title {
        color: #F8FAFC;
        font-size: 1.15rem;
        font-weight: 700;
        margin-bottom: 6px;
    }
    .project-desc {
        color: #CBD5E1;
        font-size: 0.9rem;
        line-height: 1.5;
        margin-bottom: 10px;
    }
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
        padding: 2px 9px;
        font-size: 0.72rem;
        font-weight: 700;
        border-radius: 999px;
        background: rgba(0, 245, 212, 0.15);
        color: #00F5D4;
        border: 1px solid rgba(0, 245, 212, 0.4);
        margin-right: 6px;
        margin-bottom: 4px;
    }
    .badge-blue {
        background: rgba(56, 189, 248, 0.12);
        color: #38BDF8;
        border: 1px solid rgba(56, 189, 248, 0.4);
    }
</style>
""", unsafe_allow_html=True)


# --- READ-ONLY MONGODB CONNECTION ---
@st.cache_resource
def init_mongo_readonly():
    try:
        mongo_uri = st.secrets["MONGO_URI"]
    except (KeyError, StreamlitSecretNotFoundError):
        mongo_uri = os.getenv("MONGO_URI")

    if not mongo_uri:
        return None

    mongo_uri = mongo_uri.strip().strip('"').strip("'")
    try:
        client = MongoClient(
            mongo_uri,
            tls=True,
            tlsCAFile=certifi.where(),
            serverSelectionTimeoutMS=5000
        )
        client.admin.command("ping")
        return client["cyber_command_center"]
    except Exception:
        return None


@st.cache_data(ttl=120)
def get_public_telemetry():
    db = init_mongo_readonly()
    if db is None:
        return {"total_missions": 0, "completed_missions": 0, "active_days": 0, "live": False}

    missions_col = db["missions"]
    total = missions_col.count_documents({})
    completed = missions_col.count_documents({"completed": 1})
    active_days = len(missions_col.distinct("task_date"))
    return {
        "total_missions": total,
        "completed_missions": completed,
        "active_days": active_days,
        "live": True
    }


@st.cache_data(ttl=120)
def get_public_applications():
    db = init_mongo_readonly()
    if db is None:
        return pd.DataFrame(columns=["Date", "Role", "Company", "Status", "Job Link"])

    apps_col = db["applications"]
    docs = list(apps_col.find({}, {"_id": 0}).sort("_id", -1))
    if not docs:
        return pd.DataFrame(columns=["Date", "Role", "Company", "Status", "Job Link"])

    df = pd.DataFrame(docs)
    for col in ["date_added", "role", "company", "status", "url"]:
        if col not in df.columns:
            df[col] = ""

    return df[["date_added", "role", "company", "status", "url"]].rename(columns={
        "date_added": "Date",
        "role": "Role",
        "company": "Company",
        "status": "Status",
        "url": "Job Link"
    })


@st.cache_data(ttl=1800)
def fetch_rss(url, limit=5):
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


telemetry = get_public_telemetry()
apps_df = get_public_applications()

readiness_rate = (
    int((telemetry["completed_missions"] / telemetry["total_missions"]) * 100)
    if telemetry["total_missions"] > 0 else 100
)

# --- HERO HEADER ---
st.markdown("""
<div class="hero-banner">
    <div class="hero-title">🛡️ ANISH VENKATESAN — SECOPS & SECURITY ENGINEERING PORTAL</div>
    <div class="hero-sub">
        VISITOR VIEW (READ-ONLY)  |  MCA Candidate @ SNS College of Technology  | 
        EC-Council Network Defense Essentials (NDE)  |  Open to SOC, VAPT & Python Security Roles
    </div>
</div>
""", unsafe_allow_html=True)

# --- PUBLIC KPI METRICS ---
k1, k2, k3, k4 = st.columns(4)
with k1:
    st.markdown("""
    <div class="kpi-card">
        <div class="kpi-label">Certification</div>
        <div class="kpi-value kpi-accent" style="font-size:1.25rem; padding-top:6px;">EC-Council NDE</div>
    </div>""", unsafe_allow_html=True)
with k2:
    st.markdown(f"""
    <div class="kpi-card">
        <div class="kpi-label">Tracked Applications</div>
        <div class="kpi-value">{len(apps_df)}</div>
    </div>""", unsafe_allow_html=True)
with k3:
    st.markdown(f"""
    <div class="kpi-card">
        <div class="kpi-label">Security Lab Consistency</div>
        <div class="kpi-value kpi-accent">{readiness_rate}%</div>
    </div>""", unsafe_allow_html=True)
with k4:
    st.markdown(f"""
    <div class="kpi-card">
        <div class="kpi-label">Labs & Missions Logged</div>
        <div class="kpi-value">{telemetry['completed_missions']}</div>
    </div>""", unsafe_allow_html=True)

st.write("")

# --- VISITOR NAVIGATION TABS ---
tab_projects, tab_apps, tab_skills, tab_intel, tab_contact = st.tabs([
    "🚀 Security Engineering Projects",
    "💼 Saved Applications (Live)",
    "🕸️ Technical Stack & Skill Radar",
    "🌐 Live Threat Intel Feed",
    "🤝 Recruiter & Hire Me Hub"
])

# ==========================================
# TAB 1: FEATURED SECURITY PROJECTS
# ==========================================
with tab_projects:
    st.subheader("🛠️ Built & Deployed Cybersecurity Tools")

    col_p1, col_p2 = st.columns(2)

    with col_p1:
        st.markdown("""
        <div class="project-card">
            <span class="badge">LIVE CLOUD APP</span>
            <span class="badge badge-blue">INSIDER THREAT & ML</span>
            <div class="project-title">1. CorrelateX — Anomaly & Insider Threat Detection Engine</div>
            <div class="project-desc">
                Python and machine-learning security analytics platform designed to correlate user activity logs,
                detect anomalous access patterns, and surface insider threat Indicators of Compromise (IoCs).
            </div>
            <span class="badge">Python</span>
            <span class="badge">Machine Learning</span>
            <span class="badge">Log Correlation</span>
            <span class="badge">Streamlit</span>
        </div>
        """, unsafe_allow_html=True)
        st.link_button("🌐 Launch Live CorrelateX App ↗", "https://correlatex.streamlit.app", width="stretch")

        st.write("")

        st.markdown("""
        <div class="project-card">
            <span class="badge">NETWORK RECON</span>
            <span class="badge badge-blue">SOCKET PROGRAMMING</span>
            <div class="project-title">3. Multi-Threaded TCP Port Scanner & Service Enumerator</div>
            <div class="project-desc">
                Custom reconnaissance utility built in Python to scan target IP ranges, identify open TCP ports,
                grab service banners, and map exposed attack surfaces during vulnerability assessments.
            </div>
            <span class="badge">Python Sockets</span>
            <span class="badge">TCP/IP</span>
            <span class="badge">Reconnaissance</span>
            <span class="badge">Nmap Workflows</span>
        </div>
        """, unsafe_allow_html=True)

    with col_p2:
        st.markdown("""
        <div class="project-card">
            <span class="badge">PACKET ANALYSIS</span>
            <span class="badge badge-blue">SCAPY</span>
            <div class="project-title">2. Real-Time Network Packet Sniffer & Protocol Classifier</div>
            <div class="project-desc">
                Live network traffic capture tool engineered with Python and Scapy to inspect raw frames,
                classify IP, TCP, UDP, and ICMP packets in real time, and flag suspicious traffic behavior.
            </div>
            <span class="badge">Python</span>
            <span class="badge">Scapy</span>
            <span class="badge">Wireshark</span>
            <span class="badge">Packet Inspection</span>
        </div>
        """, unsafe_allow_html=True)

        st.write("")

        st.markdown("""
        <div class="project-card">
            <span class="badge">SECOPS AUTOMATION</span>
            <span class="badge badge-blue">MONGODB ATLAS</span>
            <div class="project-title">4. SecOps & Career Command Center (Dual-Portal Architecture)</div>
            <div class="project-desc">
                Full-stack security operations and career tracking dashboard backed by MongoDB Atlas,
                featuring automated GitHub Actions + Telegram threat/job alerts and role-based Admin/Visitor views.
            </div>
            <span class="badge">MongoDB Atlas</span>
            <span class="badge">GitHub Actions</span>
            <span class="badge">Telegram Bot API</span>
            <span class="badge">RSS Threat Intel</span>
        </div>
        """, unsafe_allow_html=True)

# ==========================================
# TAB 2: SAVED APPLICATIONS (READ-ONLY)
# ==========================================
with tab_apps:
    st.subheader("💼 Live Application & Opportunity Pipeline (Read-Only)")
    st.caption("Synced live from MongoDB Atlas. Visitors can inspect tracked roles and statuses; editing is restricted to the Admin Dashboard.")

    if apps_df.empty:
        st.info("No saved applications logged yet.")
    else:
        col_table, col_chart = st.columns([3, 2])

        with col_table:
            st.dataframe(
                apps_df,
                column_config={
                    "Date": st.column_config.TextColumn("Date Added"),
                    "Role": st.column_config.TextColumn("Role"),
                    "Company": st.column_config.TextColumn("Company"),
                    "Status": st.column_config.TextColumn("Status"),
                    "Job Link": st.column_config.LinkColumn("Job Posting", display_text="Open Link ↗")
                },
                hide_index=True,
                width="stretch"
            )

        with col_chart:
            status_counts = apps_df["Status"].value_counts().reset_index()
            status_counts.columns = ["Status", "Count"]
            fig_pie = px.pie(
                status_counts,
                values="Count",
                names="Status",
                hole=0.55,
                color_discrete_sequence=["#00F5D4", "#38BDF8", "#818CF8", "#F472B6", "#34D399"]
            )
            fig_pie.update_layout(
                height=280,
                margin=dict(l=10, r=10, t=10, b=10),
                paper_bgcolor="rgba(0,0,0,0)",
                font={'color': "#E2E8F0"}
            )
            st.plotly_chart(fig_pie, width="stretch")

# ==========================================
# TAB 3: TECHNICAL STACK & SKILL RADAR
# ==========================================
with tab_skills:
    c_radar, c_domains = st.columns([2, 3])

    with c_radar:
        st.subheader("🕸️ SecOps Competency Radar")
        categories = [
            "Network Sec (Nmap/Wireshark)",
            "Python & Scapy Automation",
            "AppSec (OWASP Top 10)",
            "Threat Modeling (STRIDE)",
            "SIEM & IoC Log Analysis"
        ]
        scores = [85, 82, 74, 78, 76]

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
            height=340,
            margin=dict(l=45, r=45, t=20, b=20),
            paper_bgcolor="rgba(0,0,0,0)"
        )
        st.plotly_chart(fig_radar, width="stretch")

    with c_domains:
        st.subheader("🧰 Core Domains & Tooling")
        st.markdown("""
        * **Defensive Security & SOC Operations:** SIEM log monitoring, atomic/computed/behavioral IoC detection, incident triage, Wireshark PCAP analysis, Linux `auth.log` & Sysmon inspection.
        * **Vulnerability Assessment & Penetration Testing (VAPT):** OWASP Top 10 web testing, Nmap NSE enumeration, STRIDE threat modeling, Data Flow Diagrams (DFDs), Kali Linux recon workflows.
        * **Security Engineering & Automation:** Python scripting, Scapy packet manipulation, MongoDB Atlas persistence, GitHub Actions CI/CD cron workers, Telegram Bot API alerting.
        * **Education & Credentials:**
          * **Master of Computer Applications (MCA)** — SNS College of Technology, Coimbatore
          * **Certified Network Defense Essentials (NDE)** — EC-Council
          * **Hands-On Labs:** Hack The Box Academy & Cisco Networking Academy
        """)

# ==========================================
# TAB 4: LIVE THREAT INTEL FEED
# ==========================================
with tab_intel:
    st.subheader("🚨 Live Cybersecurity Advisories (The Hacker News)")
    thn_news = fetch_rss("https://feeds.feedburner.com/TheHackersNews", limit=6)
    if thn_news:
        for item in thn_news:
            st.markdown(f"""
            <div class="feed-card">
                <span class="badge">LIVE THREAT INTEL</span>
                <a href="{item['link']}" target="_blank">{item['title']} ↗</a>
                <div class="feed-meta">{item['published']}</div>
            </div>
            """, unsafe_allow_html=True)
    else:
        st.info("Live threat advisory feed temporarily unavailable.")

# ==========================================
# TAB 5: RECRUITER & HIRE ME HUB
# ==========================================
with tab_contact:
    st.subheader("🤝 Connect With Anish Venkatesan")
    st.markdown("""
    Available for **SOC Analyst**, **Vulnerability Assessment & Penetration Testing (VAPT)**, and **Python Security Engineering** internships or full-time entry-level roles across **Coimbatore, Chennai, Bengaluru, and Remote (India)**.
    """)

    c1, c2, c3 = st.columns(3)
    with c1:
        st.link_button("🚀 Explore CorrelateX Live", "https://correlatex.streamlit.app", width="stretch")
    with c2:
        st.link_button("💻 GitHub Repositories", "https://github.com", width="stretch")
    with c3:
        st.link_button("💼 LinkedIn Profile", "https://www.linkedin.com", width="stretch")

    st.info("🔒 **Admin Access Notice:** Adding, editing, or deleting applications and daily missions is restricted to the authenticated Admin Command Center.")