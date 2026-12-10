import os
import requests
import feedparser
import urllib.parse

BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "YOUR_TELEGRAM_BOT_TOKEN")
CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "YOUR_TELEGRAM_CHAT_ID")

KEYWORDS = ["soc", "cyber", "security", "vapt", "penetration", "analyst", "intern", "python"]

def send_telegram(message):
    if BOT_TOKEN.startswith("YOUR_") or CHAT_ID.startswith("YOUR_"):
        raise RuntimeError("TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID must be configured")

    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
    payload = {
        "chat_id": CHAT_ID,
        "text": message,
        "parse_mode": "Markdown",
        "disable_web_page_preview": True
    }
    response = requests.post(url, json=payload, timeout=15)
    response.raise_for_status()

def check_and_notify():
    linkedin_soc = "https://www.linkedin.com/jobs/search/?keywords=" + urllib.parse.quote("SOC Analyst OR Cybersecurity Intern") + "&location=India&f_TPR=r86400"
    linkedin_vapt = "https://www.linkedin.com/jobs/search/?keywords=" + urllib.parse.quote("VAPT OR Penetration Tester") + "&location=India&f_TPR=r86400"

    msg_lines = [
        "🛡️ *Daily Cybersecurity Job & Intel Alert*\n",
        f"🔗 [Fresh 24h LinkedIn SOC/Intern Roles (India)]({linkedin_soc})",
        f"🔗 [Fresh 24h LinkedIn VAPT Roles (India)]({linkedin_vapt})\n",
        "🚨 *Top Threat Headlines:*"
    ]

    feed = feedparser.parse("https://feeds.feedburner.com/TheHackersNews")
    for entry in feed.entries[:3]:
        msg_lines.append(f"• [{entry.title}]({entry.link})")

    job_feed = feedparser.parse("https://remotive.com/remote-jobs/feed/cyber-security")
    matched_jobs = []
    for entry in job_feed.entries[:10]:
        if any(k in entry.title.lower() for k in KEYWORDS):
            matched_jobs.append(f"• [{entry.title}]({entry.link})")

    if matched_jobs:
        msg_lines.append("\n💼 *New Security Openings:*")
        msg_lines.extend(matched_jobs[:3])

    send_telegram("\n".join(msg_lines))

if __name__ == "__main__":
    check_and_notify()
