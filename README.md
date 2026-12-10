# 🛡️ SecOps & Career Command Center

A responsive Python + Streamlit dashboard for cybersecurity job tracking, automated daily study missions, live threat intelligence, and Telegram job alerts.

## Folder Structure
```text
cyber_command_center/
├── app.py                  # Main responsive Streamlit dashboard (Laptop & Mobile)
├── alert_worker.py         # Automated Telegram alert script for LinkedIn openings & CVEs
├── requirements.txt        # Python dependencies
├── README.md               # Setup & deployment guide
└── .github/
    └── workflows/
        └── daily_alerts.yml # Scheduled GitHub Actions workflow (9 AM & 6 PM IST)
```

## Quick Start (Laptop & Mobile)
1. Open terminal inside `cyber_command_center/`:
   ```bash
   python -m venv venv
   # Windows: venv\Scripts\activate
   # Linux/Kali: source venv/bin/activate
   pip install -r requirements.txt
   ```
2. Launch the dashboard:
   ```bash
   streamlit run app.py
   ```
3. Open the **Network URL** shown in your terminal on your phone's browser (while on the same Wi-Fi) to use it as a mobile app.

## Setting Up Automated Phone Notifications (Telegram)
1. Message `@BotFather` on Telegram -> `/newbot` -> copy your **Bot Token**.
2. Message `@userinfobot` on Telegram -> copy your **Chat ID**.
3. Push this folder to GitHub and add `TELEGRAM_BOT_TOKEN` and `TELEGRAM_CHAT_ID` under **Settings -> Secrets and variables -> Actions**.

## Optional MongoDB Connection
The dashboard continues to use SQLite by default. To initialize the MongoDB
collections as well, configure `MONGO_URI` as a Streamlit secret in
`.streamlit/secrets.toml`:

```toml
MONGO_URI = "your-mongodb-connection-string"
```

For hosted deployments, add `MONGO_URI` to the app's Streamlit secrets. Do not
commit the secrets file or connection string.
