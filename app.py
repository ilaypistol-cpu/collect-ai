import streamlit as st
import pandas as pd
import requests
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from datetime import datetime, date
from openai import OpenAI

st.set_page_config(page_title="CollectAI — Autonomous B2B Collections", layout="wide")

if "sent_log" not in st.session_state:
    st.session_state.sent_log = []
if "invoice_states" not in st.session_state:
    st.session_state.invoice_states = {}
if "morning_invoices" not in st.session_state:
    st.session_state.morning_invoices = None

with st.sidebar:
    lang = st.selectbox("🌐 Language / שפה", ["English", "עברית"], index=0)

is_he = (lang == "עברית")

if is_he:
    st.markdown("""
    <style>
        html, body, [class*="css"], .stApp, .main, section[data-testid="stSidebar"] {
            direction: rtl !important;
            text-align: right !important;
        }
        div[data-testid="stMetricValue"], div[data-testid="stMetricLabel"], label, p, h1, h2, h3, .stMarkdown {
            text-align: right !important;
            direction: rtl !important;
        }
        input, textarea, select, div[data-baseweb="select"], div[data-baseweb="input"] {
            direction: rtl !important;
            text-align: right !important;
        }
    </style>
    """, unsafe_allow_html=True)
else:
    st.markdown("""
    <style>
        html, body, [class*="css"], .stApp, .main, section[data-testid="stSidebar"] {
            direction: ltr !important;
            text-align: left !important;
        }
    </style>
    """, unsafe_allow_html=True)

T = {
    "mode_header": "🤖 מצב פעולת הסוכן" if is_he else "🤖 Agent Operation Mode",
    "mode_label": "בחר מצב:" if is_he else "Select Mode:",
    "modes": ["אישור ידני (גלגלי עזר)", "Auto-Pilot (אוטומטי מלא)"] if is_he else ["Manual Approval (Co-Pilot)", "Full Auto-Pilot (Autonomous)"],
    "channel_label": "ערוצי שליחה:" if is_he else "Dispatch Channels:",
    "channels": ["WhatsApp + Email", "WhatsApp Only", "Email Only"],
    "manager_phone": "וואטסאפ מנהל להתראות חריגים:" if is_he else "Manager WhatsApp (Escalations):",
    "manager_email": "אימייל מנהל להתראות חריגים:" if is_he else "Manager Email (Escalations):",
    "erp_header": "🧾 חיבור API לחשבונית ירוקה (Morning)" if is_he else "🧾 Morning (Green Invoice) Live API",
    "erp_id": "Morning API Key ID:",
    "erp_secret": "Morning API Secret:",
    "erp_sync_btn": "🔄 סנכרן חשבוניות פתוחות עכשיו" if is_he else "🔄 Sync Overdue Invoices Now",
    "wa_settings": "📲 חיבור WhatsApp API" if is_he else "📲 WhatsApp API Connection",
    "email_settings": "📧 חיבור Email אוטומטי (Gmail SMTP)" if is_he else "📧 Auto-Email (Gmail SMTP)",
    "sender_email": "מייל שולח (Gmail):" if is_he else "Sender Gmail Address:",
    "sender_pass": "סיסמת אפליקציה (App Password):" if is_he else "Gmail App Password:",
    "ai_settings": "🧠 הגדרות AI וקבצים" if is_he else "🧠 AI & CSV Fallback",
    "api_label": "OpenAI API Key (אופציונלי):" if is_he else "OpenAI API Key (Optional):",
    "tone_label": "טון דיבור:" if is_he else "Agent Tone:",
    "tones": ["ידידותי ואישי", "עסקי ומכבד", "אסרטיבי"] if is_he else ["Friendly & Personal", "Professional & Polite", "Assertive"],
    "upload_label": "או העלה קובץ CSV ידנית:" if is_he else "Or Upload CSV Manually:",
    "title": "💸 סוכן גבייה AI — מערכת אוטונומית" if is_he else "💸 CollectAI — Autonomous B2B Collections",
    "subtitle": "סנכרון חי מול חשבונית ירוקה, שליחה אוטומטית בוואטסאפ ובמייל, ועצירה חכמה בהתנגדויות" if is_he else "Live Morning API sync, automated WhatsApp & Email follow-ups, and smart dispute escalation",
    "metric_total": "סך כסף תקוע בחוץ" if is_he else "Total Overdue Balance",
    "metric_count": "חשבוניות פתוחות" if is_he else "Overdue Invoices",
    "metric_status": "סטטוס מנוע" if is_he else "Engine Status",
    "status_ready": "מחובר ומוכן 🟢" if is_he else "Connected & Ready 🟢",
    "status_wait": "ממתין לחיבור 🟡" if is_he else "Standby 🟡",
    "currency": "₪" if is_he else "$",
    "amount_lbl": "סכום" if is_he else "Amount",
    "late_lbl": "איחור" if is_he else "Overdue",
    "days_lbl": "ימים" if is_he else "days",
    "phone_lbl": "וואטסאפ לקוח:" if is_he else "Client WhatsApp:",
    "email_lbl": "אימייל לקוח:" if is_he else "Client Email:",
    "msg_lbl": "הודעת הסוכן (ניתנת לעריכה):" if is_he else "Agent Message (Editable):",
    "send_one": "🚀 אשר ושלח ברקע ל-" if is_he else "🚀 Approve & Auto-Send to ",
    "send_all": "⚡ הפעל סבב גבייה אוטומטי לכל החשבוניות הפתוחות" if is_he else "⚡ Run Autonomous Collection Cycle Now",
    "already_sent": "נשלח ללקוח ✅ (מוגן מכפילויות)" if is_he else "Dispatched ✅ (Duplicate protection active)",
    "paused_state": "⛔ הגבייה הוקפאה — הועבר לטיפול אישי של המנהל" if is_he else "⛔ Collection Paused — Escalated to Manager",
    "resume_btn": "🔓 שחרר הקפאה והחזר לסוכן" if is_he else "🔓 Resume Agent Collection",
    "sim_title": "📥 סימולציית תגובת לקוח נכנסת (Webhook):" if is_he else "📥 Simulate Incoming Client Reply (Webhook):",
    "log_title": "📜 יומן פעילות אוטומטי (Audit Log)" if is_he else "📜 Autonomous Activity Log",
}

def fetch_morning_overdue_invoices(key_id, key_secret):
    base = "https://api.greeninvoice.co.il/api/v1"
    try:
        auth_res = requests.post(f"{base}/account/token", json={"id": key_id, "secret": key_secret}, timeout=10)
        if auth_res.status_code != 200:
            return None, f"Auth failed ({auth_res.status_code}): {auth_res.text}"
        jwt_token = auth_res.json().get("token")
        headers = {"Authorization": f"Bearer {jwt_token}"}
        search_payload = {"page": 1, "pageSize": 50, "type": [300, 305, 320], "status": [0]}
        docs_res = requests.post(f"{base}/documents/search", json=search_payload, headers=headers, timeout=10)
        if docs_res.status_code != 200:
            return None, f"Search failed ({docs_res.status_code}): {docs_res.text}"
        items = docs_res.json().get("items", [])
        parsed = []
        today = date.today()
        for doc in items:
            due_str = doc.get("dueDate") or doc.get("documentDate")
            days_late = 0
            if due_str:
                try:
                    due_dt = datetime.strptime(due_str[:10], "%Y-%m-%d").date()
                    days_late = max(0, (today - due_dt).days)
                except Exception:
                    days_late = 1
            client_obj = doc.get("client", {})
            emails = client_obj.get("emails", [])
            parsed.append({
                "id": str(doc.get("number", doc.get("id", "INV"))),
                "client": client_obj.get("name", "לקוח"),
                "contact": client_obj.get("name", "לקוח").split()[0],
                "phone": client_obj.get("phone", ""),
                "email": emails[0] if emails else "",
                "amount": float(doc.get("amount", 0)),
                "days_late": days_late,
                "service": doc.get("description") or "שירותי סוכנות / ריטיינר"
            })
        return parsed, None
    except Exception as e:
        return None, str(e)

with st.sidebar:
    st.header(T["mode_header"])
    op_mode = st.radio(T["mode_label"], T["modes"])
    is_autopilot = (op_mode == T["modes"][1])
    channel_choice = st.selectbox(T["channel_label"], T["channels"])
    mgr_phone = st.text_input(T["manager_phone"], placeholder="0501234567")
    mgr_email = st.text_input(T["manager_email"], placeholder="manager@agency.com")
    st.divider()
    st.header(T["erp_header"])
    morning_id = st.text_input(T["erp_id"], placeholder="Morning API Key ID...")
    morning_secret = st.text_input(T["erp_secret"], type="password", placeholder="Morning Secret...")
    if st.button(T["erp_sync_btn"]):
        if not morning_id or not morning_secret:
            st.warning("נא להזין מפתחות Morning למעלה" if is_he else "Enter Morning API keys above")
        else:
            fetched, err = fetch_morning_overdue_invoices(morning_id, morning_secret)
            if err:
                st.error(err)
            else:
                st.session_state.morning_invoices = fetched
                st.success(f"סונכרנו {len(fetched)} חשבוניות פתוחות!" if is_he else f"Synced {len(fetched)} open invoices!")
    st.divider()
    st.header(T["wa_settings"])
    green_url = st.text_input("API URL:", value="https://7107.api.greenapi.com")
    green_id = st.text_input("Instance ID:", value="710722820952")
    green_token = st.text_input("API Token Instance:", type="password")
    st.divider()
    st.header(T["email_settings"])
    smtp_user = st.text_input(T["sender_email"], placeholder="agency@gmail.com")
    smtp_pass = st.text_input(T["sender_pass"], type="password", placeholder="16-char app password")
    st.divider()
    st.header(T["ai_settings"])
    api_key = st.text_input(T["api_label"], type="password", placeholder="sk-...")
    tone = st.selectbox(T["tone_label"], T["tones"])
    uploaded_file = st.file_uploader(T["upload_label"], type=["csv"])

st.title(T["title"])
st.caption(T["subtitle"])

def send_background_whatsapp(base_url, id_inst, token, phone_raw, text):
    if not token:
        return False, "Missing WhatsApp Token"
    clean_phone = "".join(filter(str.isdigit, str(phone_raw)))
    if clean_phone.startswith("0"):
        clean_phone = "972" + clean_phone[1:]
    endpoint = f"{base_url.rstrip('/')}/waInstance{id_inst}/sendMessage/{token}"
    payload = {"chatId": f"{clean_phone}@c.us", "message": text}
    try:
        res = requests.post(endpoint, json=payload, timeout=10)
        return (res.status_code == 200), res.text
    except Exception as e:
        return False, str(e)

def send_background_email(user, app_pass, to_email, subject, body, rtl=False):
    if not user or not app_pass:
        return False, "Missing Gmail SMTP credentials"
    clean_pass = app_pass.replace(" ", "").strip()
    clean_user = user.strip()
    try:
        msg
