"""NagrikMitra — Streamlit Frontend.

Three-panel layout:
- Left Sidebar: Location, language, quick actions
- Center: Chat interface with voice support
- Right: Scheme cards, eligibility results, grievance tracker
"""

import streamlit as st
import requests
import json
import base64
import uuid
import os
import sys
import socket
import threading
import time
from datetime import datetime

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

# ─── PAGE CONFIG ──────────────────────────────────────────────────────

st.set_page_config(
    page_title="NagrikMitra — Citizen Service Assistant",
    page_icon="🏛️",
    layout="wide",
    initial_sidebar_state="expanded",
)

API_BASE = os.getenv("API_BASE_URL", "http://127.0.0.1:8000")


def _is_port_open(host: str, port: int) -> bool:
    """Best-effort check for a listening TCP socket."""
    try:
        with socket.create_connection((host, port), timeout=0.5):
            return True
    except OSError:
        return False


@st.cache_resource(show_spinner=False)
def ensure_embedded_backend():
    """Start FastAPI backend in-process for Streamlit-hosted deployments."""
    if os.getenv("START_EMBEDDED_BACKEND", "1") != "1":
        return False
    if _is_port_open("127.0.0.1", 8000):
        return True

    def _serve():
        import uvicorn
        from app.main import app as fastapi_app

        config = uvicorn.Config(
            app=fastapi_app,
            host="127.0.0.1",
            port=8000,
            log_level=os.getenv("BACKEND_LOG_LEVEL", "warning"),
            reload=False,
        )
        server = uvicorn.Server(config)
        server.run()

    thread = threading.Thread(target=_serve, daemon=True)
    thread.start()

    deadline = time.time() + 10
    while time.time() < deadline:
        if _is_port_open("127.0.0.1", 8000):
            return True
        time.sleep(0.2)
    return False


if API_BASE.startswith("http://127.0.0.1") or API_BASE.startswith("http://localhost"):
    ensure_embedded_backend()

# ─── CUSTOM CSS ──────────────────────────────────────────────────────

st.markdown("""
<style>
    /* Main theme colors - Government of India inspired */
    :root {
        --primary: #1a237e;
        --primary-light: #534bae;
        --accent: #ff6f00;
        --accent-light: #ffa040;
        --bg-light: #f5f5f5;
        --success: #2e7d32;
        --warning: #f57f17;
    }

    /* Header styling */
    .main-header {
        background: linear-gradient(135deg, #1a237e 0%, #283593 50%, #303f9f 100%);
        color: white;
        padding: 1.2rem 2rem;
        border-radius: 12px;
        margin-bottom: 1.5rem;
        text-align: center;
        box-shadow: 0 4px 15px rgba(26, 35, 126, 0.3);
    }
    .main-header h1 {
        margin: 0;
        font-size: 1.8rem;
        font-weight: 700;
    }
    .main-header p {
        margin: 0.3rem 0 0 0;
        opacity: 0.9;
        font-size: 0.95rem;
    }

    /* Chat message bubbles */
    .chat-user {
        background: linear-gradient(135deg, #e3f2fd, #bbdefb);
        border-left: 4px solid #1a237e;
        padding: 1rem 1.2rem;
        border-radius: 0 12px 12px 12px;
        margin: 0.8rem 0;
        max-width: 85%;
        margin-left: auto;
    }
    .chat-bot {
        background: linear-gradient(135deg, #fff3e0, #ffe0b2);
        border-left: 4px solid #ff6f00;
        padding: 1rem 1.2rem;
        border-radius: 12px 0 12px 12px;
        margin: 0.8rem 0;
        max-width: 85%;
    }

    /* Scheme cards */
    .scheme-card {
        background: white;
        border: 1px solid #e0e0e0;
        border-radius: 12px;
        padding: 1.2rem;
        margin: 0.8rem 0;
        box-shadow: 0 2px 8px rgba(0,0,0,0.08);
        transition: transform 0.2s, box-shadow 0.2s;
    }
    .scheme-card:hover {
        transform: translateY(-2px);
        box-shadow: 0 4px 12px rgba(0,0,0,0.15);
    }
    .scheme-card h4 {
        color: #1a237e;
        margin: 0 0 0.5rem 0;
    }
    .scheme-badge {
        display: inline-block;
        padding: 0.2rem 0.6rem;
        border-radius: 20px;
        font-size: 0.75rem;
        font-weight: 600;
        margin-right: 0.3rem;
    }
    .badge-category {
        background: #e8eaf6;
        color: #1a237e;
    }
    .badge-central {
        background: #e8f5e9;
        color: #2e7d32;
    }
    .badge-state {
        background: #fff3e0;
        color: #e65100;
    }

    /* Status indicators */
    .status-submitted { color: #1565c0; font-weight: 600; }
    .status-in_review { color: #f57f17; font-weight: 600; }
    .status-resolved { color: #2e7d32; font-weight: 600; }

    /* Quick action buttons */
    .stButton > button {
        border-radius: 8px !important;
        font-weight: 500 !important;
        transition: all 0.2s !important;
    }

    /* Pipeline info badge */
    .pipeline-info {
        display: flex;
        gap: 0.5rem;
        flex-wrap: wrap;
        margin-top: 0.5rem;
        font-size: 0.75rem;
    }
    .info-chip {
        display: inline-block;
        padding: 0.15rem 0.5rem;
        border-radius: 12px;
        background: #f5f5f5;
        color: #616161;
        border: 1px solid #e0e0e0;
    }

    /* Hide Streamlit branding */
    #MainMenu {visibility: hidden;}
    footer {visibility: hidden;}

    /* Sidebar styling */
    [data-testid="stSidebar"] {
        background: linear-gradient(180deg, #f8f9ff 0%, #eef0ff 100%);
    }
</style>
""", unsafe_allow_html=True)

# ─── SESSION STATE ───────────────────────────────────────────────────

if "session_id" not in st.session_state:
    st.session_state.session_id = uuid.uuid4().hex[:16]
if "chat_history" not in st.session_state:
    st.session_state.chat_history = []
if "grievance_tickets" not in st.session_state:
    st.session_state.grievance_tickets = []
if "selected_schemes" not in st.session_state:
    st.session_state.selected_schemes = []

# ─── LANGUAGE MAP ────────────────────────────────────────────────────

LANGUAGES = {
    "Auto-Detect": "",
    "English": "en-IN",
    "Hindi (हिन्दी)": "hi-IN",
    "Tamil (தமிழ்)": "ta-IN",
    "Telugu (తెలుగు)": "te-IN",
    "Bengali (বাংলা)": "bn-IN",
    "Marathi (मराठी)": "mr-IN",
    "Gujarati (ગુજરાતી)": "gu-IN",
    "Kannada (ಕನ್ನಡ)": "kn-IN",
    "Malayalam (മലയാളം)": "ml-IN",
    "Odia (ଓଡ଼ିଆ)": "od-IN",
    "Punjabi (ਪੰਜਾਬੀ)": "pa-IN",
}

STATES = [
    "", "Andhra Pradesh", "Arunachal Pradesh", "Assam", "Bihar", "Chhattisgarh",
    "Delhi", "Goa", "Gujarat", "Haryana", "Himachal Pradesh", "Jharkhand",
    "Karnataka", "Kerala", "Madhya Pradesh", "Maharashtra", "Manipur",
    "Meghalaya", "Mizoram", "Nagaland", "Odisha", "Punjab", "Rajasthan",
    "Sikkim", "Tamil Nadu", "Telangana", "Tripura", "Uttar Pradesh",
    "Uttarakhand", "West Bengal",
]

CATEGORIES = [
    "All", "Agriculture", "Education", "Health", "Housing", "Employment",
    "Women & Child", "Social Security", "Financial Inclusion",
    "Rural Development", "Skill Development",
]


# ─── SIDEBAR ─────────────────────────────────────────────────────────

with st.sidebar:
    st.markdown("### ⚙️ Settings")

    # Location
    selected_state = st.selectbox("📍 Your State", STATES, index=0)
    district = st.text_input("🏘️ District (optional)")

    # Language
    selected_language = st.selectbox("🌐 Language", list(LANGUAGES.keys()), index=0)

    st.markdown("---")
    st.markdown("### ⚡ Quick Actions")

    col1, col2 = st.columns(2)
    with col1:
        if st.button("📋 Browse Schemes", use_container_width=True):
            st.session_state.show_schemes = True
        if st.button("📝 File Grievance", use_container_width=True):
            st.session_state.show_grievance_form = True
    with col2:
        if st.button("✅ Check Eligibility", use_container_width=True):
            st.session_state.show_eligibility = True
        if st.button("🔍 Track Grievance", use_container_width=True):
            st.session_state.show_grievance_track = True

    st.markdown("---")
    st.markdown("### 📊 API Usage")
    try:
        usage_resp = requests.get(f"{API_BASE}/api/token-usage", timeout=3)
        if usage_resp.status_code == 200:
            usage = usage_resp.json()
            st.metric("Total API Calls", usage.get("total_api_calls", 0))
            col_a, col_b = st.columns(2)
            with col_a:
                st.metric("Chat Tokens", usage.get("chat_tokens", 0))
                st.metric("STT Calls", usage.get("stt_calls", 0))
            with col_b:
                st.metric("Translate", usage.get("translate_calls", 0))
                st.metric("TTS Calls", usage.get("tts_calls", 0))
    except Exception:
        st.caption("Backend not connected")

    st.markdown("---")
    st.caption("NagrikMitra v1.0 | Powered by Sarvam AI")


# ─── MAIN CONTENT ────────────────────────────────────────────────────

# Header
st.markdown("""
<div class="main-header">
    <h1>🏛️ NagrikMitra</h1>
    <p>AI-Powered Unified Multilingual Citizen Service Assistant</p>
    <p style="font-size: 0.8rem; opacity: 0.7;">Powered by Sarvam AI | 11 Indian Languages Supported</p>
</div>
""", unsafe_allow_html=True)

# Main layout: Chat (left) + Info Panel (right)
chat_col, info_col = st.columns([3, 2])

# ─── CHAT INTERFACE ──────────────────────────────────────────────────

with chat_col:
    st.markdown("### 💬 Chat with NagrikMitra")

    # Display chat history
    chat_container = st.container(height=450)
    with chat_container:
        if not st.session_state.chat_history:
            st.markdown("""
            <div class="chat-bot">
                <strong>NagrikMitra:</strong><br>
                🙏 Namaste! I'm NagrikMitra, your AI-powered government services assistant.<br><br>
                I can help you with:<br>
                • 📋 Government scheme information<br>
                • ✅ Eligibility checks<br>
                • 📝 Filing & tracking grievances<br>
                • 📄 Document processing<br><br>
                Ask me anything in your preferred language!
            </div>
            """, unsafe_allow_html=True)

        for msg_idx, msg in enumerate(st.session_state.chat_history):
            if msg["role"] == "user":
                with st.chat_message("user"):
                    st.markdown(msg["content"])
            else:
                with st.chat_message("assistant"):
                    st.markdown(msg["content"])

                    if msg.get("meta"):
                        meta = msg["meta"]
                        chips = []
                        if meta.get("detected_language"):
                            chips.append(f'<span class="info-chip">🌐 {meta["detected_language"]}</span>')
                        if meta.get("intent"):
                            chips.append(f'<span class="info-chip">🎯 {meta["intent"]}</span>')
                        if meta.get("from_cache"):
                            chips.append(f'<span class="info-chip">⚡ Cached</span>')
                        if meta.get("pii_detected"):
                            chips.append(f'<span class="info-chip">🔒 PII Masked</span>')
                        if chips:
                            st.markdown(f'<div class="pipeline-info">{"".join(chips)}</div>', unsafe_allow_html=True)

                # Feedback + Listen buttons
                fb_col1, fb_col2, fb_col3, fb_col4 = st.columns([1, 1, 1, 5])
                with fb_col1:
                    if st.button("👍", key=f"up_{msg_idx}"):
                        try:
                            requests.post(f"{API_BASE}/api/feedback", json={
                                "session_id": st.session_state.session_id,
                                "message_index": msg_idx,
                                "rating": 5,
                            }, timeout=3)
                            st.toast("Thanks for the feedback!")
                        except Exception:
                            pass
                with fb_col2:
                    if st.button("👎", key=f"down_{msg_idx}"):
                        try:
                            requests.post(f"{API_BASE}/api/feedback", json={
                                "session_id": st.session_state.session_id,
                                "message_index": msg_idx,
                                "rating": 1,
                            }, timeout=3)
                            st.toast("Thanks, we'll improve!")
                        except Exception:
                            pass
                with fb_col3:
                    if st.button("🔊", key=f"listen_{msg_idx}"):
                        lang = msg.get("meta", {}).get("detected_language", "hi-IN") or "hi-IN"
                        try:
                            tts_resp = requests.post(
                                f"{API_BASE}/api/tts",
                                data={
                                    "text": msg["content"][:500],
                                    "language_code": lang,
                                },
                                timeout=30,
                            )
                            if tts_resp.status_code == 200:
                                st.audio(tts_resp.content, format="audio/wav", autoplay=True)
                            else:
                                st.toast("TTS failed, please try again.")
                        except Exception:
                            st.toast("Could not connect to TTS service.")

    # Input area
    user_input = st.chat_input("Type your message... (in any Indian language)")

    # Voice input with backward-compatible fallback for older Streamlit versions
    audio_bytes = None
    if hasattr(st, "audio_input"):
        recorded_audio = st.audio_input("🎤 Record your voice")
        if recorded_audio:
            audio_bytes = recorded_audio.getvalue()
    else:
        st.caption("Live microphone input is unavailable in this Streamlit version. Upload an audio file instead.")
        uploaded_audio = st.file_uploader(
            "🎤 Upload voice clip (WAV/MP3/M4A)",
            type=["wav", "mp3", "m4a"],
            key="voice_upload",
        )
        if uploaded_audio:
            audio_bytes = uploaded_audio.getvalue()

    if audio_bytes:
        audio_id = hash(audio_bytes)
        if audio_id != st.session_state.get("last_audio_id"):
            st.session_state.last_audio_id = audio_id
            with st.spinner("🎧 Processing voice..."):
                try:
                    files = {"audio": ("recording.wav", audio_bytes, "audio/wav")}
                    data = {
                        "session_id": st.session_state.session_id,
                        "state": selected_state or "",
                        "language_preference": LANGUAGES.get(selected_language, "hi-IN"),
                    }
                    response = requests.post(
                        f"{API_BASE}/api/voice",
                        files=files,
                        data=data,
                        timeout=60,
                    )
                    if response.status_code == 200:
                        result = response.json()
                        st.session_state.chat_history.append({
                            "role": "user",
                            "content": f"🎤 {result['transcribed_text']}",
                        })
                        st.session_state.chat_history.append({
                            "role": "assistant",
                            "content": result["response_text"],
                            "meta": {
                                "detected_language": result.get("detected_language", ""),
                                "intent": result.get("intent", ""),
                            },
                        })
                        if result.get("audio_base64"):
                            audio_bytes = base64.b64decode(result["audio_base64"])
                            st.audio(audio_bytes, format="audio/wav", autoplay=True)
                        st.rerun()
                    else:
                        st.error(f"Voice processing failed: {response.text}")
                except requests.exceptions.ConnectionError:
                    st.error("Cannot connect to backend server.")
                except Exception as e:
                    st.error(f"Voice processing error: {e}")

    # Process text input
    if user_input:
        st.session_state.chat_history.append({"role": "user", "content": user_input})

        try:
            response = requests.post(
                f"{API_BASE}/api/chat",
                json={
                    "message": user_input,
                    "session_id": st.session_state.session_id,
                    "state": selected_state or None,
                    "district": district or None,
                    "language_preference": LANGUAGES.get(selected_language, ""),
                },
                timeout=30,
            )
            if response.status_code == 200:
                data = response.json()
                st.session_state.chat_history.append({
                    "role": "assistant",
                    "content": data["response"],
                    "meta": {
                        "detected_language": data.get("detected_language", ""),
                        "intent": data.get("intent", ""),
                        "from_cache": data.get("from_cache", False),
                        "pii_detected": data.get("pii_detected", False),
                        "schemes_referenced": data.get("schemes_referenced", []),
                    },
                })
                # Update scheme cards if schemes were referenced
                if data.get("schemes_referenced"):
                    st.session_state.selected_schemes = data["schemes_referenced"]
            else:
                st.session_state.chat_history.append({
                    "role": "assistant",
                    "content": "Sorry, I encountered an error. Please try again.",
                })
        except requests.exceptions.ConnectionError:
            st.session_state.chat_history.append({
                "role": "assistant",
                "content": "Cannot connect to the backend server. Please ensure it's running.",
            })
        except Exception as e:
            st.session_state.chat_history.append({
                "role": "assistant",
                "content": f"Error: {str(e)}",
            })
        st.rerun()

    # Document upload
    st.markdown("---")
    with st.expander("📄 Upload Document for OCR"):
        uploaded_file = st.file_uploader(
            "Upload a document (PDF, JPG, PNG)",
            type=["pdf", "jpg", "jpeg", "png"],
        )
        if uploaded_file and st.button("Process Document"):
            with st.spinner("Processing document with Sarvam OCR..."):
                try:
                    files = {"file": (uploaded_file.name, uploaded_file.getvalue())}
                    data = {"session_id": st.session_state.session_id}
                    response = requests.post(
                        f"{API_BASE}/api/document",
                        files=files,
                        data=data,
                        timeout=30,
                    )
                    if response.status_code == 200:
                        result = response.json()
                        st.success(f"Language detected: {result['language_detected']}")
                        st.text_area("Extracted Text", result["extracted_text"], height=200)
                        if result.get("summary"):
                            st.info(f"**Summary:** {result['summary']}")
                except Exception as e:
                    st.error(f"Document processing failed: {e}")


# ─── INFO PANEL ──────────────────────────────────────────────────────

with info_col:
    tab1, tab2, tab3, tab4 = st.tabs(["📋 Schemes", "✅ Eligibility", "📝 Grievance", "📊 Analytics"])

    # ── Schemes Tab ─────────────────────────────────────────────
    with tab1:
        st.markdown("#### Government Schemes")

        scheme_cat = st.selectbox("Filter by category", CATEGORIES, key="scheme_cat")
        try:
            params = {}
            if selected_state:
                params["state"] = selected_state
            if scheme_cat and scheme_cat != "All":
                params["category"] = scheme_cat
            resp = requests.get(f"{API_BASE}/api/schemes", params=params, timeout=5)
            if resp.status_code == 200:
                schemes = resp.json()
                if not schemes:
                    st.info("No schemes found. Try changing filters.")
                for scheme in schemes[:10]:
                    badge_type = "badge-central" if scheme.get("is_central") else "badge-state"
                    badge_label = "Central" if scheme.get("is_central") else "State"
                    st.markdown(f"""
                    <div class="scheme-card">
                        <h4>{scheme['name_en']}</h4>
                        <p style="color: #666; font-size: 0.85rem;">{scheme.get('name_hi', '')}</p>
                        <span class="scheme-badge badge-category">{scheme.get('category', '')}</span>
                        <span class="scheme-badge {badge_type}">{badge_label}</span>
                        <p style="margin-top: 0.5rem; font-size: 0.9rem;">{scheme.get('description_en', '')[:150]}...</p>
                        <p style="color: #2e7d32; font-weight: 600;">💰 {scheme.get('benefits', '')[:100]}</p>
                    </div>
                    """, unsafe_allow_html=True)
        except Exception:
            st.info("Connect to backend to browse schemes")

    # ── Eligibility Tab ─────────────────────────────────────────
    with tab2:
        st.markdown("#### Check Your Eligibility")

        with st.form("eligibility_form"):
            elig_age = st.number_input("Your Age", min_value=0, max_value=120, value=30)
            elig_income = st.number_input("Annual Income (₹)", min_value=0, value=200000, step=50000)
            elig_gender = st.selectbox("Gender", ["male", "female"])
            elig_occupation = st.text_input("Occupation (e.g., farmer, student)")
            elig_state = st.selectbox("State", STATES[1:], key="elig_state")

            if st.form_submit_button("Check Eligibility", type="primary"):
                try:
                    resp = requests.post(
                        f"{API_BASE}/api/eligibility",
                        json={
                            "age": elig_age,
                            "income": elig_income,
                            "gender": elig_gender,
                            "state": elig_state,
                            "occupation": elig_occupation,
                        },
                        timeout=10,
                    )
                    if resp.status_code == 200:
                        results = resp.json()
                        if results:
                            st.success(f"Found {len(results)} matching schemes!")
                            for r in results:
                                icon = "✅" if r["eligible"] else "❌"
                                st.markdown(f"""
                                **{icon} {r['scheme_name']}**
                                - Match Score: {'⭐' * int(r['match_score'] * 5)}
                                - {', '.join(r['reasons'][:3])}
                                """)
                                if r.get("missing_criteria"):
                                    st.caption(f"ℹ️ Missing: {', '.join(r['missing_criteria'])}")
                        else:
                            st.warning("No matching schemes found with current criteria")
                except Exception as e:
                    st.error(f"Error: {e}")

    # ── Grievance Tab ───────────────────────────────────────────
    with tab3:
        st.markdown("#### File / Track Grievance")

        grv_tab1, grv_tab2 = st.tabs(["File New", "Track Status"])

        with grv_tab1:
            with st.form("grievance_form"):
                grv_subject = st.text_input("Subject")
                grv_desc = st.text_area("Description", height=100)
                grv_cat = st.selectbox("Category", [
                    "Public Services", "Infrastructure", "Healthcare",
                    "Education", "Corruption", "Other",
                ])
                grv_state = st.selectbox("State", STATES[1:], key="grv_state")
                grv_district = st.text_input("District", key="grv_district")

                if st.form_submit_button("Submit Grievance", type="primary"):
                    if grv_subject and grv_desc:
                        try:
                            resp = requests.post(
                                f"{API_BASE}/api/grievance",
                                json={
                                    "subject": grv_subject,
                                    "description": grv_desc,
                                    "category": grv_cat,
                                    "state": grv_state,
                                    "district": grv_district,
                                },
                                timeout=10,
                            )
                            if resp.status_code == 200:
                                ticket = resp.json()
                                st.success(f"Grievance filed! Ticket ID: **{ticket['ticket_id']}**")
                                st.session_state.grievance_tickets.append(ticket["ticket_id"])
                        except Exception as e:
                            st.error(f"Error: {e}")
                    else:
                        st.warning("Please fill in subject and description")

        with grv_tab2:
            track_id = st.text_input("Enter Ticket ID (e.g., GRV-20260415-ABC123)")
            if track_id and st.button("Check Status"):
                try:
                    resp = requests.get(f"{API_BASE}/api/grievance/{track_id}", timeout=5)
                    if resp.status_code == 200:
                        ticket = resp.json()
                        status = ticket.get("status", "unknown")
                        status_class = f"status-{status}"
                        st.markdown(f"""
                        **Ticket:** {ticket['ticket_id']}
                        **Subject:** {ticket['subject']}
                        **Status:** <span class="{status_class}">{status.upper()}</span>
                        **Filed:** {ticket.get('created_at', 'N/A')[:10]}
                        """, unsafe_allow_html=True)
                    elif resp.status_code == 404:
                        st.warning("Ticket not found")
                except Exception as e:
                    st.error(f"Error: {e}")

            # Show previously filed tickets
            if st.session_state.grievance_tickets:
                st.markdown("**Your Tickets:**")
                for tid in st.session_state.grievance_tickets:
                    st.code(tid)

    # ── Analytics Tab ───────────────────────────────────────────
    with tab4:
        st.markdown("#### Feedback Analytics")
        try:
            resp = requests.get(f"{API_BASE}/api/analytics", timeout=5)
            if resp.status_code == 200:
                analytics = resp.json()
                col1, col2 = st.columns(2)
                with col1:
                    st.metric("Total Interactions", analytics["total_interactions"])
                    st.metric("Avg Rating", f"{analytics['average_rating']:.1f}/5")
                with col2:
                    st.metric("Feedback Count", analytics["total_feedback"])

                # Rating distribution
                if analytics["total_feedback"] > 0:
                    st.markdown("**Rating Distribution:**")
                    for rating in range(5, 0, -1):
                        count = analytics["rating_distribution"].get(str(rating), 0)
                        bar = "█" * count + "░" * (10 - min(count, 10))
                        st.text(f"{'⭐' * rating} {bar} ({count})")

                # Language distribution
                if analytics.get("language_distribution"):
                    st.markdown("**Languages Used:**")
                    for lang, count in analytics["language_distribution"].items():
                        st.text(f"{lang}: {count}")

                # Intent distribution
                if analytics.get("top_intents"):
                    st.markdown("**Top Intents:**")
                    for intent, count in analytics["top_intents"].items():
                        st.text(f"{intent}: {count}")
            else:
                st.info("No analytics data yet")
        except Exception:
            st.info("Connect to backend for analytics")
