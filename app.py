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
        msg = MIMEMultipart("alternative")
        msg["Subject"] = subject
        msg["From"] = clean_user
        msg["To"] = to_email.strip()

        direction = "rtl" if rtl else "ltr"
        align = "right" if rtl else "left"
        html_body = body.replace("\n", "<br>")
        html_content = f"""
        <div dir="{direction}" style="direction: {direction}; text-align: {align}; font-family: Arial, sans-serif; font-size: 15px; line-height: 1.6;">
            {html_body}
        </div>
        """

        msg.attach(MIMEText(body, "plain", "utf-8"))
        msg.attach(MIMEText(html_content, "html", "utf-8"))

        with smtplib.SMTP("smtp.gmail.com", 587, timeout=15) as server:
            server.ehlo()
            server.starttls()
            server.ehlo()
            server.login(clean_user, clean_pass)
            server.send_message(msg)
        return True, "Email sent"
    except Exception as e:
        return False, str(e)

def dispatch_multi_channel(inv, phone_val, email_val, msg_text):
    results = []
    if "WhatsApp" in channel_choice:
        ok, info = send_background_whatsapp(green_url, green_id, green_token, phone_val, msg_text)
        results.append(("WhatsApp", ok, info))
    if "Email" in channel_choice:
        subj = f"תזכורת לגבי חשבונית {inv['id']} - {inv['client']}" if is_he else f"Friendly reminder: Invoice {inv['id']} - {inv['client']}"
        ok, info = send_background_email(smtp_user, smtp_pass, email_val, subj, msg_text, rtl=is_he)
        results.append(("Email", ok, info))
    return results

if st.session_state.morning_invoices is not None:
    invoices = st.session_state.morning_invoices
elif uploaded_file is not None:
    df = pd.read_csv(uploaded_file)
    invoices = df.to_dict(orient="records")
else:
    if is_he:
        invoices = [
            {"id": "INV-1042", "client": "רשת קפה אורבן", "contact": "דני", "phone": "0500000000", "email": "dani@urbancoffee.co.il", "amount": 6500, "days_late": 4, "service": "ניהול קמפיינים - נובמבר"},
            {"id": "INV-1038", "client": "אלפא נדל״ן בע״מ", "contact": "רונית", "phone": "0520000000", "email": "ronit@alpha-re.co.il", "amount": 12000, "days_late": 16, "service": "ריטיינר שיווק 360"},
        ]
    else:
        invoices = [
            {"id": "INV-1042", "client": "Urban Coffee Group", "contact": "Daniel", "phone": "972500000000", "email": "daniel@urbancoffee.com", "amount": 4500, "days_late": 4, "service": "Paid Ads Management - Nov"},
            {"id": "INV-1038", "client": "Alpha Real Estate LLC", "contact": "Sarah", "phone": "972520000000", "email": "sarah@alpharealestate.com", "amount": 8200, "days_late": 16, "service": "360 Growth Retainer"},
        ]

total_open = sum(inv["amount"] for inv in invoices)
col1, col2, col3 = st.columns(3)
col1.metric(T["metric_total"], f"{T['currency']}{total_open:,.0f}")
col2.metric(T["metric_count"], f"{len(invoices)}")
is_connected = bool(green_token or (smtp_user and smtp_pass))
col3.metric(T["metric_status"], T["status_ready"] if is_connected else T["status_wait"])

st.divider()

def generate_ai_message(inv, selected_tone):
    if api_key:
        try:
            client = OpenAI(api_key=api_key)
            target_lang = "Hebrew" if is_he else "English"
            prompt = f"Write a short, polite, human-sounding follow-up message in {target_lang} on behalf of a digital marketing agency to {inv['contact']} at {inv['client']} regarding invoice {inv['id']} for {T['currency']}{inv['amount']:,.0f} ({inv['service']}), which is {inv['days_late']} days overdue. Tone: {selected_tone}."
            res = client.chat.completions.create(model="gpt-4o-mini", messages=[{"role": "user", "content": prompt}])
            return res.choices[0].message.content.strip()
        except Exception as e:
            return f"AI Error: {e}"
    if is_he:
        return f"היי {inv['contact']}, מה נשמע? 🙂 תזכורת קטנה לגבי חשבונית {inv['id']} על סך ₪{inv['amount']:,.0f} ({inv['service']}) שעברה את מועד התשלום לפני {inv['days_late']} ימים. הכל תקין עם הקמפיינים והחשבונית או שצריך שאעביר שוב להנהלת חשבונות?"
    return f"Hi {inv['contact']}, hope you're having a great week! 🙂 Quick friendly nudge regarding invoice {inv['id']} for ${inv['amount']:,.0f} ({inv['service']}), which is {inv['days_late']} days past due. Just wanted to check if everything looks good on your end?"

if st.button(T["send_all"], type="primary"):
    any_sent = False
    for idx, inv in enumerate(invoices):
        inv_id = inv["id"]
        if st.session_state.invoice_states.get(inv_id, "open") in ["sent", "paused", "paid_link_sent"]:
            continue
        p_val = st.session_state.get(f"phone_{lang}_{idx}", inv["phone"])
        e_val = st.session_state.get(f"email_{lang}_{idx}", inv.get("email", ""))
        m_val = st.session_state.get(f"msg_{lang}_{idx}", generate_ai_message(inv, tone))
        res_list = dispatch_multi_channel(inv, p_val, e_val, m_val)
        for ch, ok, info in res_list:
            if ok:
                st.session_state.invoice_states[inv_id] = "sent"
                st.session_state.sent_log.append({
                    "Time": datetime.now().strftime("%H:%M:%S"),
                    "Invoice": inv_id,
                    "Client": inv["client"],
                    "Channel": ch,
                    "Action": "Dispatched",
                    "Mode": op_mode
                })
                any_sent = True
            else:
                st.error(f"❌ {inv['client']} ({ch}): {info}")
    if any_sent:
        st.rerun()

for i, inv in enumerate(invoices):
    inv_id = inv["id"]
    state = st.session_state.invoice_states.get(inv_id, "open")
    with st.container(border=True):
        c1, c2 = st.columns([2, 3])
        with c1:
            st.subheader(f"{inv['client']} ({inv_id})")
            st.write(f"**{T['amount_lbl']}:** {T['currency']}{inv['amount']:,.0f} | **{T['late_lbl']}:** {inv['days_late']} {T['days_lbl']}")
            phone_input = st.text_input(T["phone_lbl"], value=str(inv['phone']), key=f"phone_{lang}_{i}")
            email_input = st.text_input(T["email_lbl"], value=str(inv.get('email', '')), key=f"email_{lang}_{i}")
            if state in ["sent", "paid_link_sent"]:
                st.success(T["already_sent"])
            elif state == "paused":
                st.error(T["paused_state"])
                if st.button(T["resume_btn"], key=f"res_{lang}_{i}"):
                    st.session_state.invoice_states[inv_id] = "open"
                    st.session_state.sent_log.append({
                        "Time": datetime.now().strftime("%H:%M:%S"),
                        "Invoice": inv_id,
                        "Client": inv["client"],
                        "Channel": "System",
                        "Action": "Manager Resumed Collection",
                        "Mode": op_mode
                    })
                    st.rerun()
        with c2:
            msg_text = st.text_area(T["msg_lbl"], value=generate_ai_message(inv, tone), key=f"msg_{lang}_{i}", height=110)
            if state == "open" and not is_autopilot:
                if st.button(f"{T['send_one']}{inv['contact']}", key=f"btn_{lang}_{i}"):
                    res_list = dispatch_multi_channel(inv, phone_input, email_input, msg_text)
                    for ch, ok, info in res_list:
                        if ok:
                            st.session_state.invoice_states[inv_id] = "sent"
                            st.session_state.sent_log.append({
                                "Time": datetime.now().strftime("%H:%M:%S"),
                                "Invoice": inv_id,
                                "Client": inv["client"],
                                "Channel": ch,
                                "Action": "Dispatched",
                                "Mode": op_mode
                            })
                        else:
                            st.error(f"❌ ({ch}) {info}")
                    if st.session_state.invoice_states.get(inv_id) == "sent":
                        st.rerun()
            elif state == "open" and is_autopilot:
                st.info("⚡ ממתין להפעלת סבב Auto-Pilot למעלה." if is_he else "⚡ Queued for autonomous Auto-Pilot cycle above.")

            if state == "sent":
                st.markdown(f"**{T['sim_title']}**")
                replies = [
                    "בחר תגובת לקוח..." if is_he else "Select simulated reply...",
                    "אופס שכחתי! מעביר לכם היום" if is_he else "Oops forgot! Sending payment today",
                    "יש לנו בעיה עם תוצאות הקמפיין החודש" if is_he else "We have an issue with campaign results this month"
                ]
                chosen = st.selectbox("", replies, key=f"rep_{lang}_{i}", label_visibility="collapsed")
                if chosen == replies[1]:
                    pay_msg = (
                        f"היי {inv['contact']}, תודה רבה על המענה המהיר! 🙏\n"
                        f"מצורפים פרטי החשבונית לתשלום:\n"
                        f"• מספר חשבונית: {inv_id}\n"
                        f"• שירות: {inv['service']}\n"
                        f"• סכום לתשלום: ₪{inv['amount']:,.0f}\n"
                        f"• קישור מהיר לתשלום: https://pay.greeninvoice.co.il/demo-{inv_id}\n\n"
                        f"תודה והמשך יום מעולה!"
                        if is_he else
                        f"Hi {inv['contact']}, thanks for the quick update! 🙏\n"
                        f"Here are your invoice details for payment:\n"
                        f"• Invoice: {inv_id} ({inv['service']})\n"
                        f"• Amount due: ${inv['amount']:,.0f}\n"
                        f"• Quick payment link: https://pay.greeninvoice.co.il/demo-{inv_id}\n\n"
                        f"Thanks again!"
                    )
                    res_list = dispatch_multi_channel(inv, phone_input, email_input, pay_msg)
                    st.session_state.invoice_states[inv_id] = "paid_link_sent"
                    st.session_state.sent_log.append({
                        "Time": datetime.now().strftime("%H:%M:%S"),
                        "Invoice": inv_id,
                        "Client": inv["client"],
                        "Channel": "Auto-Reply (Email/WA)",
                        "Action": "Sent Invoice & Payment Link",
                        "Mode": op_mode
                    })
                    st.rerun()
                elif chosen == replies[2]:
                    st.session_state.invoice_states[inv_id] = "paused"
                    st.session_state.sent_log.append({
                        "Time": datetime.now().strftime("%H:%M:%S"),
                        "Invoice": inv_id,
                        "Client": inv["client"],
                        "Channel": "Webhook Escalation",
                        "Action": "DISPUTE DETECTED -> Paused & Alerted Manager",
                        "Mode": op_mode
                    })
                    alert_txt = (
                        f"🚨 התראת סוכן גבייה: הלקוח {inv['contact']} ({inv['client']}) עצר תשלום על חשבונית {inv_id} (₪{inv['amount']:,.0f}) בגלל טענה על תוצאות הקמפיין. הגבייה הוקפאה אוטומטית לטיפולך האישי."
                        if is_he else
                        f"🚨 CollectAI Escalation: {inv['contact']} ({inv['client']}) paused payment on invoice {inv_id} (${inv['amount']:,.0f}) due to a campaign dispute. Collection locked for your review."
                    )
                    if mgr_phone and green_token:
                        send_background_whatsapp(green_url, green_id, green_token, mgr_phone, alert_txt)
                    if mgr_email and smtp_user and smtp_pass:
                        alert_subj = f"🚨 התראת גבייה דחופה: תלונת לקוח ({inv['client']} - {inv_id})" if is_he else f"🚨 Urgent Collection Escalation: {inv['client']} ({inv_id})"
                        send_background_email(smtp_user, smtp_pass, mgr_email, alert_subj, alert_txt, rtl=is_he)
                    st.rerun()
            elif state == "paid_link_sent":
                st.success("💰 הסוכן שלח אוטומטית ללקוח מייל/וואטסאפ עם פרטי החשבונית ולינק לתשלום!" if is_he else "💰 Agent auto-sent invoice & payment link via Email/WhatsApp!")
            elif state == "paused":
                st.warning("🔒 הסוכן נעול והתראה נשלחה למנהל (במייל ובוואטסאפ) עד לשחרור ההקפאה." if is_he else "🔒 Agent locked & manager alerted via Email/WhatsApp until resumed.")

if st.session_state.sent_log:
    st.divider()
    st.subheader(T["log_title"])
    st.dataframe(pd.DataFrame(st.session_state.sent_log), use_container_width=True)
