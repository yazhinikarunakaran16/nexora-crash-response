"""Nexora - Crash Response System (Road Safety Hackathon 2027, Theme 03). Streamlit prototype."""
import json
import math
import random
from datetime import datetime
from urllib.parse import quote

import folium
import pandas as pd
import requests
import streamlit as st
import streamlit.components.v1 as components
from streamlit_folium import st_folium

from detect import detect, severity, make_test_traces, sample_trace
from assistant import render_assistant, AI_TAB

try:
    from streamlit_js_eval import get_geolocation   # live browser GPS (optional)
    HAS_GPS = True
except Exception:
    HAS_GPS = False

st.set_page_config(page_title="Nexora", page_icon="🚨", layout="wide")

# Colours are semi-transparent so the card works in both light and dark theme.
st.markdown("""
<style>
.block-container {max-width: 900px; padding-top: 1.5rem;}
.hero {background: rgba(128,128,128,.12); border: 1px solid rgba(128,128,128,.3);
       border-radius: 20px; padding: 28px 20px; text-align: center; margin-bottom: 14px;}
.hero .logo {width: 64px; height: 64px; margin: 0 auto 10px; border-radius: 16px; font-size: 32px;
             line-height: 64px; background: linear-gradient(135deg,#E02424,#F97316);}
.hero h1 {margin: 0; font-size: 2.2rem; color: inherit;}
.hero p {margin: 6px 0 0; opacity: .75; font-size: .95rem;}
div.stButton > button[kind="primary"] {background: linear-gradient(90deg,#B91C1C,#E02424); border: none;
       color: #fff; border-radius: 14px; padding: 14px 0; font-weight: 700; letter-spacing: .5px;}
</style>
""", unsafe_allow_html=True)

CENTER = (20.2961, 85.8245)  # Bhubaneswar
try:
    ADMIN_PW = st.secrets["ADMIN_PASSWORD"]
except Exception:
    ADMIN_PW = "admin123"  # DEMO ONLY. Change it in Streamlit secrets. Not real security.

# National helplines (please verify before the final submission)
HELPLINES = [("112", "National emergency number"), ("108", "Ambulance"), ("100", "Police"),
             ("101", "Fire"), ("1033", "National Highways helpline (NHAI)")]

# ---------------- translations (review with native speakers!) ----------------
TEXT = {
    "English": {
        "code": "en-IN",
        "title": "Nexora",
        "caption": "Detect the crash. Alert the nearest trauma-ready hospital. Road Safety Hackathon 2027 · Theme 03",
        "warning": "Prototype: hospital data is SAMPLE, alerts are simulated, traces are synthetic, "
                   "severity thresholds are not clinically validated.",
        "sos": "🆘 EMERGENCY - ONE TAP",
        "sos_help": "Sends an alert for your location to the nearest trauma-ready hospital (simulated).",
        "controls": "Controls", "language": "Language",
        "offline": "Offline Mode (SMS fallback)", "simulate": "Simulate Crash",
        "clear": "Clear crash", "replay": "Replay Trace",
        "find_loc": "Find my location", "search_place": "Search place or address",
        "search_btn": "Search", "not_found": "Place not found (check internet or spelling).",
        "manual": "Enter coordinates manually", "use_coords": "Use these coordinates",
        "my_loc": "My location",
        "severity": "Severity", "hospital": "Selected hospital", "distance": "Distance", "eta": "ETA",
        "tab_map": "Map", "tab_help": "Nearby Help", "tab_alerts": "Alerts", "tab_hosp": "Hospitals",
        "tab_tests": "Detection Tests",
        "search_hosp": "Search hospital by name", "only_trauma": "Show only trauma-ready",
        "admin_pw": "Admin password", "admin_info": "Enter the admin password to manage data.",
        "admin_wrong": "Wrong password.",
        "call": "📞 Call", "whatsapp": "💬 WhatsApp", "maps": "🗺️ Maps",
        "speak_all": "🔊 Read everything",
        "eta_say": "Estimated road time is {m} minutes.",
        "eta_none": "Road time is not available.",
        "speech_none": "No crash yet. Press the emergency button, or use simulate crash, or click the map.",
        "speech_full": "Nexora. Alert at {time}. Severity {sev}. Source: {src}. "
                       "Nearest trauma ready hospital is {h}, {d} kilometres away. {eta} "
                       "Steps: crash detected. Alert sent. Hospital notified. Ambulance dispatched. "
                       "These steps are simulated. In a real emergency call 108 or 112 now. "
                       "This is a prototype with sample hospital data.",
    },
    "தமிழ்": {
        "code": "ta-IN",
        "title": "Nexora",
        "caption": "விபத்தைக் கண்டறி. அருகிலுள்ள அதிர்ச்சி சிகிச்சை மருத்துவமனைக்கு எச்சரி. சாலை பாதுகாப்பு ஹேக்கத்தான் 2027 · தீம் 03",
        "warning": "முன்மாதிரி: மருத்துவமனை தரவு மாதிரி (SAMPLE), எச்சரிக்கைகள் உருவகம், தரவுகள் செயற்கை, "
                   "தீவிர வரம்புகள் மருத்துவ ரீதியாக சரிபார்க்கப்படவில்லை.",
        "sos": "🆘 அவசரம் - ஒரு தட்டு",
        "sos_help": "உங்கள் இடத்திற்கான எச்சரிக்கையை அருகிலுள்ள அதிர்ச்சி சிகிச்சை மருத்துவமனைக்கு அனுப்புகிறது (உருவகம்).",
        "controls": "கட்டுப்பாடுகள்", "language": "மொழி",
        "offline": "ஆஃப்லைன் முறை (SMS)", "simulate": "விபத்தை உருவகப்படுத்து",
        "clear": "அழி", "replay": "தரவை இயக்கு",
        "find_loc": "என் இடத்தைக் கண்டுபிடி", "search_place": "இடம் அல்லது முகவரி தேடு",
        "search_btn": "தேடு", "not_found": "இடம் கிடைக்கவில்லை (இணையம் / எழுத்துப்பிழை பார்க்கவும்).",
        "manual": "ஆயத்தொலைவுகளை உள்ளிடு", "use_coords": "இவற்றைப் பயன்படுத்து",
        "my_loc": "என் இடம்",
        "severity": "தீவிரம்", "hospital": "தேர்ந்த மருத்துவமனை", "distance": "தூரம்", "eta": "வருகை நேரம்",
        "tab_map": "வரைபடம்", "tab_help": "அருகிலுள்ள உதவி", "tab_alerts": "எச்சரிக்கைகள்",
        "tab_hosp": "மருத்துவமனைகள்", "tab_tests": "கண்டறிதல் சோதனை",
        "search_hosp": "பெயரால் மருத்துவமனை தேடு", "only_trauma": "அதிர்ச்சி சிகிச்சை உள்ளவை மட்டும்",
        "admin_pw": "நிர்வாகி கடவுச்சொல்", "admin_info": "தரவை நிர்வகிக்க கடவுச்சொல்லை உள்ளிடவும்.",
        "admin_wrong": "தவறான கடவுச்சொல்.",
        "call": "📞 அழை", "whatsapp": "💬 WhatsApp", "maps": "🗺️ வழி",
        "speak_all": "🔊 எல்லாவற்றையும் படி",
        "eta_say": "சாலை வழியே சுமார் {m} நிமிடங்கள் ஆகும்.",
        "eta_none": "சாலை நேரம் கிடைக்கவில்லை.",
        "speech_none": "இன்னும் விபத்து இல்லை. அவசர பொத்தானை அழுத்துங்கள், அல்லது வரைபடத்தில் தட்டுங்கள்.",
        "speech_full": "நெக்சோரா. நேரம் {time}. தீவிரம் {sev}. மூலம் {src}. "
                       "அருகிலுள்ள அதிர்ச்சி சிகிச்சை மருத்துவமனை {h}, {d} கிலோமீட்டர் தொலைவில் உள்ளது. {eta} "
                       "படிகள்: விபத்து கண்டறியப்பட்டது. எச்சரிக்கை அனுப்பப்பட்டது. மருத்துவமனைக்குத் தெரிவிக்கப்பட்டது. ஆம்புலன்ஸ் அனுப்பப்பட்டது. "
                       "இவை உருவகம் மட்டுமே. உண்மையான அவசரத்தில் உடனே 108 அல்லது 112 அழையுங்கள். "
                       "இது மாதிரி மருத்துவமனை தரவுடன் கூடிய முன்மாதிரி.",
    },
    "हिन्दी": {
        "code": "hi-IN",
        "title": "Nexora",
        "caption": "दुर्घटना पहचानें। निकटतम ट्रॉमा-तैयार अस्पताल को अलर्ट करें। रोड सेफ्टी हैकाथॉन 2027 · थीम 03",
        "warning": "प्रोटोटाइप: अस्पताल डेटा नमूना (SAMPLE) है, अलर्ट सिम्युलेटेड हैं, ट्रेस सिंथेटिक हैं, "
                   "गंभीरता सीमाएँ चिकित्सकीय रूप से सत्यापित नहीं हैं।",
        "sos": "🆘 आपातकाल - एक टैप",
        "sos_help": "आपकी लोकेशन का अलर्ट निकटतम ट्रॉमा-तैयार अस्पताल को भेजता है (सिम्युलेटेड)।",
        "controls": "नियंत्रण", "language": "भाषा",
        "offline": "ऑफ़लाइन मोड (SMS)", "simulate": "दुर्घटना सिम्युलेट करें",
        "clear": "साफ़ करें", "replay": "ट्रेस चलाएँ",
        "find_loc": "मेरी लोकेशन खोजें", "search_place": "स्थान या पता खोजें",
        "search_btn": "खोजें", "not_found": "स्थान नहीं मिला (इंटरनेट या स्पेलिंग जाँचें)।",
        "manual": "निर्देशांक स्वयं दर्ज करें", "use_coords": "ये निर्देशांक उपयोग करें",
        "my_loc": "मेरी लोकेशन",
        "severity": "गंभीरता", "hospital": "चुना गया अस्पताल", "distance": "दूरी", "eta": "पहुँचने का समय",
        "tab_map": "नक्शा", "tab_help": "नज़दीकी मदद", "tab_alerts": "अलर्ट", "tab_hosp": "अस्पताल",
        "tab_tests": "डिटेक्शन टेस्ट",
        "search_hosp": "नाम से अस्पताल खोजें", "only_trauma": "केवल ट्रॉमा-तैयार दिखाएँ",
        "admin_pw": "एडमिन पासवर्ड", "admin_info": "डेटा प्रबंधित करने के लिए पासवर्ड दर्ज करें।",
        "admin_wrong": "गलत पासवर्ड।",
        "call": "📞 कॉल", "whatsapp": "💬 WhatsApp", "maps": "🗺️ मैप",
        "speak_all": "🔊 सब कुछ सुनें",
        "eta_say": "सड़क से अनुमानित समय {m} मिनट है।",
        "eta_none": "सड़क का समय उपलब्ध नहीं है।",
        "speech_none": "अभी कोई दुर्घटना नहीं है। आपातकाल बटन दबाएँ, या नक्शे पर क्लिक करें।",
        "speech_full": "नेक्सोरा। समय {time}। गंभीरता {sev}। स्रोत {src}। "
                       "निकटतम ट्रॉमा अस्पताल {h}, {d} किलोमीटर दूर है। {eta} "
                       "चरण: दुर्घटना पहचानी गई। अलर्ट भेजा गया। अस्पताल को सूचित किया गया। एम्बुलेंस भेजी गई। "
                       "ये चरण सिम्युलेटेड हैं। असली आपातकाल में तुरंत 108 या 112 पर कॉल करें। "
                       "यह नमूना अस्पताल डेटा वाला प्रोटोटाइप है।",
    },
}

# ---------------- session state ----------------
ss = st.session_state
ss.setdefault("lang", "English")
if ss.lang not in TEXT:
    ss.lang = "English"
ss.setdefault("crash", None)
ss.setdefault("last_click", None)
ss.setdefault("replay", None)
ss.setdefault("seed", 2027)
ss.setdefault("route_cache", {})
ss.setdefault("log", [])
ss.setdefault("my_loc", {"lat": 20.2913, "lng": 85.8294, "label": "Default (Bhubaneswar, SAMPLE)"})
if "hospitals" not in ss:
    with open("data/hospitals.json", encoding="utf-8") as f:
        ss.hospitals = json.load(f)
try:
    with open("data/services.json", encoding="utf-8") as f:
        SERVICES = json.load(f)
except Exception:
    SERVICES = []


def t(key):
    return TEXT[ss.lang].get(key, TEXT["English"][key])


# ---------------- helpers ----------------
def haversine(lat1, lng1, lat2, lng2):
    """Straight-line distance in km."""
    r, rad = 6371, math.pi / 180
    dlat, dlng = (lat2 - lat1) * rad, (lng2 - lng1) * rad
    a = math.sin(dlat / 2) ** 2 + math.cos(lat1 * rad) * math.cos(lat2 * rad) * math.sin(dlng / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def nearest_trauma(lat, lng):
    best, best_d = None, 1e9
    for h in ss.hospitals:
        if h.get("trauma"):
            d = haversine(lat, lng, h["lat"], h["lng"])
            if d < best_d:
                best, best_d = h, d
    return best, best_d


def get_route(h_lat, h_lng, c_lat, c_lng):
    """Driving route from the public OSRM demo server. Only successful results are cached."""
    key = (h_lat, h_lng, round(c_lat, 5), round(c_lng, 5))
    if key in ss.route_cache:
        return ss.route_cache[key]
    url = (f"https://router.project-osrm.org/route/v1/driving/"
           f"{h_lng},{h_lat};{c_lng},{c_lat}?overview=full&geometries=geojson")
    try:
        r = requests.get(url, timeout=6).json()
        route = r["routes"][0]
        coords = [(lat, lng) for lng, lat in route["geometry"]["coordinates"]]
        result = {"km": route["distance"] / 1000, "min": route["duration"] / 60, "coords": coords}
        ss.route_cache[key] = result
        return result
    except Exception:
        return None


def geocode(q):
    """Place search using OpenStreetMap Nominatim (free, needs internet, light use only)."""
    try:
        r = requests.get("https://nominatim.openstreetmap.org/search",
                         params={"q": q, "format": "json", "limit": 1, "countrycodes": "in"},
                         headers={"User-Agent": "nexora-hackathon-prototype"}, timeout=6).json()
        if r:
            return float(r[0]["lat"]), float(r[0]["lon"]), r[0]["display_name"]
    except Exception:
        pass
    return None


def place_crash(lat, lng, peak, source):
    """peak=None means a manual SOS (severity unknown)."""
    sev = severity(peak) if peak is not None else "Unknown"
    now = datetime.now().strftime("%H:%M:%S")
    ss.crash = {"lat": lat, "lng": lng, "peak": peak, "severity": sev, "time": now, "source": source}
    h, d = nearest_trauma(lat, lng)
    ss.log.append({"time": now, "source": source, "severity": sev, "lat": round(lat, 5),
                   "lng": round(lng, 5), "hospital": h["name"] if h else "none",
                   "straight_km": round(d, 2) if h else None})


def peak_txt(c):
    return f"peak {c['peak']:.2f} g" if c["peak"] is not None else "manual SOS, no sensor data"


def all_services():
    """Hospitals (from hospitals.json / admin edits) + police, fire, ambulance bases (services.json)."""
    items = []
    for h in ss.hospitals:
        items.append({"name": h["name"], "category": "Trauma hospital" if h.get("trauma") else "Hospital / clinic",
                      "lat": h["lat"], "lng": h["lng"], "phone": h.get("phone"), "source": h.get("source", "")})
    items.extend(SERVICES)
    return items


def clean_phone(p):
    """Phone numbers may be missing (None / NaN). Return a clean string or None."""
    if isinstance(p, str) and p.strip():
        return "".join(ch for ch in p if ch.isdigit() or ch == "+")
    return None


def speak_widget(text, lang_code, label):
    """Browser text-to-speech. Needs a click (browsers block auto-play)."""
    html = f"""
    <button id="b" style="font-size:16px;padding:8px 16px;border-radius:8px;border:1px solid #ccc;cursor:pointer">{label}</button>
    <span id="m" style="font-family:sans-serif;font-size:13px;color:#d33;margin-left:8px"></span>
    <script>
    const text = {json.dumps(text)}; const lang = {json.dumps(lang_code)};
    document.getElementById('b').onclick = () => {{
      const s = window.speechSynthesis;
      if (!s) {{ document.getElementById('m').innerText = 'Speech not supported in this browser'; return; }}
      s.cancel();
      const u = new SpeechSynthesisUtterance(text); u.lang = lang;
      const has = s.getVoices().some(v => v.lang.toLowerCase().startsWith(lang.slice(0, 2)));
      document.getElementById('m').innerText = has ? '' : 'No voice installed for this language on this device';
      s.speak(u);
    }};
    </script>"""
    components.html(html, height=50)


# ---------------- sidebar ----------------
st.sidebar.markdown("### ⚙️ Settings")
ss.lang = st.sidebar.selectbox("🌐 Language / மொழி / भाषा", list(TEXT.keys()),
                               index=list(TEXT.keys()).index(ss.lang))
st.sidebar.title(t("controls"))
offline = st.sidebar.toggle(t("offline"), value=False)

if st.sidebar.button(t("simulate"), type="primary", use_container_width=True):
    place_crash(ss.my_loc["lat"], ss.my_loc["lng"], 5.1, "Simulate Crash button")
if st.sidebar.button(t("clear"), use_container_width=True):
    ss.crash, ss.last_click, ss.replay = None, None, None

st.sidebar.divider()
st.sidebar.subheader(t("find_loc"))

# Live GPS (browser asks permission; needs HTTPS or localhost)
use_gps = st.sidebar.checkbox("📍 Use live GPS")
if use_gps:
    if not HAS_GPS:
        st.sidebar.error("GPS package missing. Run: py -m pip install streamlit-js-eval")
    else:
        try:
            loc = get_geolocation()
        except Exception:
            loc = None
        if loc and "coords" in loc:
            la, ln = loc["coords"]["latitude"], loc["coords"]["longitude"]
            acc = loc["coords"].get("accuracy") or 0
            ss.my_loc = {"lat": la, "lng": ln, "label": f"Live GPS (accuracy about {acc:.0f} m)"}
        else:
            st.sidebar.info("Waiting for location permission. Click Allow in the browser prompt.")

q = st.sidebar.text_input(t("search_place"), key="place_q")
if st.sidebar.button(t("search_btn"), use_container_width=True):
    g = geocode(q) if q.strip() else None
    if g:
        ss.my_loc = {"lat": g[0], "lng": g[1], "label": g[2][:60]}
    else:
        st.sidebar.error(t("not_found"))
with st.sidebar.expander(t("manual")):
    mlat = st.number_input("Latitude", value=float(ss.my_loc["lat"]), format="%.5f")
    mlng = st.number_input("Longitude", value=float(ss.my_loc["lng"]), format="%.5f")
    if st.button(t("use_coords")):
        ss.my_loc = {"lat": mlat, "lng": mlng, "label": "Manual coordinates"}
st.sidebar.caption(f"📍 {t('my_loc')}: {ss.my_loc['label']} ({ss.my_loc['lat']:.4f}, {ss.my_loc['lng']:.4f})")

st.sidebar.divider()
st.sidebar.subheader("Detection (simulation)")
kind = st.sidebar.selectbox("Sample trace", ["Crash (serious)", "Speed breaker", "Phone drop", "Rough road"])
if st.sidebar.button(t("replay"), use_container_width=True):
    tr = sample_trace(kind)
    res = detect(tr)
    ss.replay = {"kind": kind, "trace": tr, "res": res}
    if res["crash"]:
        place_crash(ss.my_loc["lat"], ss.my_loc["lng"], res["peak"], f"Replay: {kind}")
if ss.replay:
    res = ss.replay["res"]
    msg = f"{ss.replay['kind']}: peak {res['peak']:.2f} g. {res['reason']}"
    (st.sidebar.error if res["crash"] else st.sidebar.success)(
        ("CRASH detected. " if res["crash"] else "Rejected. ") + msg)
    st.sidebar.line_chart(ss.replay["trace"], height=140)

# ---------------- header + one-tap SOS ----------------
st.markdown(f'<div class="hero"><div class="logo">🚨</div><h1>{t("title")}</h1>'
            f'<p>{t("caption")}</p></div>', unsafe_allow_html=True)
st.warning(t("warning"))

if st.button(t("sos"), type="primary", use_container_width=True):
    place_crash(ss.my_loc["lat"], ss.my_loc["lng"], None, "One-tap SOS")
st.caption(t("sos_help"))

# ---------------- compute selection / route ----------------
crash = ss.crash
hosp, dist, route = None, None, None
if crash:
    hosp, dist = nearest_trauma(crash["lat"], crash["lng"])
    if hosp is None:
        st.error("No trauma-ready hospital in the data. Add one in the Admin Panel (sidebar).")
        crash = None
    elif not offline:
        route = get_route(hosp["lat"], hosp["lng"], crash["lat"], crash["lng"])

c1, c2, c3, c4 = st.columns(4)
c1.metric(t("severity"), crash["severity"] if crash else "-")
c2.metric(t("hospital"), hosp["name"].replace("SAMPLE ", "").split(" (")[0] if crash else "-")
if crash:
    c3.metric(t("distance"), f"{route['km']:.1f} km (road)" if route else f"{dist:.1f} km (straight line)")
    c4.metric(t("eta"), f"~{route['min']:.0f} min" if route else "n/a")
    eta_part = t("eta_say").format(m=f"{route['min']:.0f}") if route else t("eta_none")
    speak_widget(t("speech_full").format(
        time=crash["time"], sev=crash["severity"], src=crash["source"],
        h=hosp["name"].replace("SAMPLE ", ""), d=f"{dist:.1f}", eta=eta_part),
        t("code"), t("speak_all"))
else:
    c3.metric(t("distance"), "-")
    c4.metric(t("eta"), "-")
    speak_widget(t("speech_none"), t("code"), t("speak_all"))

tab_map, tab_help, tab_alert, tab_hosp, tab_test, tab_ai = st.tabs(
    [t("tab_map"), t("tab_help"), t("tab_alerts"), t("tab_hosp"), t("tab_tests"), AI_TAB[ss.lang]])

# ---------------- MAP ----------------
with tab_map:
    center = (crash["lat"], crash["lng"]) if crash else (ss.my_loc["lat"], ss.my_loc["lng"])
    m = folium.Map(location=center, zoom_start=12, tiles="OpenStreetMap")
    for h in ss.hospitals:
        folium.CircleMarker([h["lat"], h["lng"]], radius=8,
                            color="green" if h.get("trauma") else "gray", fill=True,
                            tooltip=h["name"] + (" (trauma-ready)" if h.get("trauma") else " (non-trauma)")).add_to(m)
    folium.Marker([ss.my_loc["lat"], ss.my_loc["lng"]], tooltip=t("my_loc"),
                  icon=folium.Icon(color="blue", icon="user")).add_to(m)
    if crash:
        folium.Marker([crash["lat"], crash["lng"]], tooltip="CRASH",
                      icon=folium.Icon(color="red", icon="warning-sign")).add_to(m)
        folium.Marker([hosp["lat"], hosp["lng"]], tooltip="Selected: " + hosp["name"],
                      icon=folium.Icon(color="green", icon="plus-sign")).add_to(m)
        if route:
            folium.PolyLine(route["coords"], color="blue", weight=5, tooltip="OSRM driving route").add_to(m)
        else:
            folium.PolyLine([[hosp["lat"], hosp["lng"]], [crash["lat"], crash["lng"]]],
                            color="red", dash_array="8", tooltip="straight-line estimate").add_to(m)
        m.fit_bounds([[hosp["lat"], hosp["lng"]], [crash["lat"], crash["lng"]]], padding=(60, 60), max_zoom=14)
    st.caption("Green = trauma-ready (SAMPLE), grey = non-trauma, blue person = my location. "
               "Click an empty area to place a crash.")
    out = st_folium(m, height=520, use_container_width=True, key="map", returned_objects=["last_clicked"])
    click = out.get("last_clicked") if out else None
    if click and click != ss.last_click:
        ss.last_click = click
        place_crash(click["lat"], click["lng"], 5.1, "Map click")
        st.rerun()
    if crash and not route:
        st.info("Showing straight-line estimate (Offline Mode ON or OSRM unavailable).")

# ---------------- NEARBY HELP (GPS -> distance -> ranking -> call / WhatsApp / maps) ----------------
with tab_help:
    st.subheader("National helplines")
    st.caption("Please verify these numbers before relying on them. In a real emergency, call 112 or 108.")
    hcols = st.columns(len(HELPLINES))
    for col, (num, label) in zip(hcols, HELPLINES):
        col.link_button(f"📞 {num}", f"tel:{num}", use_container_width=True)
        col.caption(label)

    st.subheader("Nearest services")
    st.caption(f"From: {ss.my_loc['label']}. Ranked by straight-line distance. All local data is SAMPLE.")
    services = all_services()
    cats = ["All"] + sorted({s["category"] for s in services})
    f1, f2 = st.columns([2, 1])
    cat_sel = f1.selectbox("Category", cats)
    n_show = f2.slider("How many", 3, 15, 6)
    ranked = sorted(((haversine(ss.my_loc["lat"], ss.my_loc["lng"], s["lat"], s["lng"]), s)
                     for s in services if cat_sel == "All" or s["category"] == cat_sel),
                    key=lambda x: x[0])
    here = (f"https://www.openstreetmap.org/?mlat={ss.my_loc['lat']:.5f}&mlon={ss.my_loc['lng']:.5f}"
            f"#map=16/{ss.my_loc['lat']:.5f}/{ss.my_loc['lng']:.5f}")
    wa_text = f"EMERGENCY. I need help. My location: {here}. Time {datetime.now().strftime('%H:%M')}."
    for i, (d, s) in enumerate(ranked[:n_show]):
        with st.container(border=True):
            st.markdown(f"**{s['name']}**  \n{s['category']} · {d:.1f} km (straight line) · _{s.get('source', '')}_")
            b1, b2, b3 = st.columns(3)
            phone = clean_phone(s.get("phone"))
            if phone:
                b1.link_button(t("call"), f"tel:{phone}", use_container_width=True)
            else:
                b1.button(t("call"), disabled=True, key=f"nocall_{i}", use_container_width=True,
                          help="No phone number in the SAMPLE data")
            b2.link_button(t("whatsapp"), "https://wa.me/?text=" + quote(wa_text), use_container_width=True)
            b3.link_button(t("maps"),
                           f"https://www.google.com/maps/dir/?api=1&origin={ss.my_loc['lat']},{ss.my_loc['lng']}"
                           f"&destination={s['lat']},{s['lng']}", use_container_width=True)
    if not ranked:
        st.info("No services in this category.")
    st.caption("WhatsApp opens a chat picker with your location message ready. "
               "Nothing is sent automatically.")

# ---------------- ALERTS ----------------
with tab_alert:
    if not crash:
        st.info("No crash yet. Use the EMERGENCY button, Simulate Crash, Replay Trace or click the map.")
    else:
        st.subheader("Alert timeline (simulated)")
        st.write(f"**{crash['time']}** Crash detected ({crash['severity']}, {peak_txt(crash)}) via {crash['source']}")
        st.write(f"**{crash['time']}** Alert sent (simulated)")
        st.write(f"**{crash['time']}** Hospital notified: {hosp['name']} (simulated)")
        st.write(f"**{crash['time']}** Ambulance dispatched (simulated)")
        st.caption("Timestamps show when the simulation ran. No real alert is sent.")
        if offline:
            link = (f"https://www.openstreetmap.org/?mlat={crash['lat']:.5f}&mlon={crash['lng']:.5f}"
                    f"#map=16/{crash['lat']:.5f}/{crash['lng']:.5f}")
            body = f"CRASH ALERT {crash['time']}. Severity: {crash['severity']}. Location: {link}"
            st.success("Offline Mode ON: SMS fallback ready")
            st.code(body)
            st.link_button("Open SMS app (works on phone)", f"sms:?body={quote(body)}")
            st.caption("Prototype: this only PREPARES the SMS. The user must press Send in the phone's "
                       "Messages app, and no SMS gateway is connected, so hospitals do not actually "
                       "receive it. On a laptop, copy the text above and send it from a phone.")
    st.info("Severity thresholds (Minor < 4.5 g, Serious 4.5-5.9 g, Critical >= 6.0 g) are simulated assumptions. "
            "A manual SOS has Unknown severity.")

# ---------------- HOSPITALS (with search) ----------------
with tab_hosp:
    s1, s2 = st.columns([3, 1])
    name_q = s1.text_input(t("search_hosp"))
    only_t = s2.checkbox(t("only_trauma"))
    ref = (crash["lat"], crash["lng"]) if crash else (ss.my_loc["lat"], ss.my_loc["lng"])
    rows = [{"Name": h["name"], "Type": "Trauma-ready" if h.get("trauma") else "Non-trauma",
             "Distance (km, straight line)": round(haversine(ref[0], ref[1], h["lat"], h["lng"]), 2),
             "Source": h.get("source", "")} for h in ss.hospitals]
    df = pd.DataFrame(rows)
    if len(df):
        if name_q.strip():
            df = df[df["Name"].str.contains(name_q.strip(), case=False, na=False)]
        if only_t:
            df = df[df["Type"] == "Trauma-ready"]
        df = df.sort_values("Distance (km, straight line)")
    st.dataframe(df, use_container_width=True, hide_index=True)
    st.caption("Distances are from the crash (or my location if no crash). Data is SAMPLE unless replaced in Admin Panel.")

# ---------------- TESTS ----------------
with tab_test:
    st.subheader("Detection test on 40 SYNTHETIC traces")
    st.warning("Traces are synthetic and generated by the project authors, so these numbers show the "
               "logic works on simulated data only, not real-world accuracy.")
    if st.button("Re-run with fresh noise"):
        ss.seed = random.randint(1, 10**6)
    traces = make_test_traces(ss.seed)
    tp = fp = tn = fn = 0
    table = []
    for name, label, tr in traces:
        r = detect(tr)
        pred = r["crash"]
        tp += label and pred
        fn += label and not pred
        fp += (not label) and pred
        tn += (not label) and not pred
        table.append({"Trace": name, "Actual crash": label, "Detected": pred,
                      "Peak (g)": round(r["peak"], 2), "Result": "OK" if label == pred else "ERROR"})
    acc = (tp + tn) / len(traces)
    a, b, c, d = st.columns(4)
    a.metric("Accuracy", f"{acc*100:.1f}%")
    b.metric("False alarms", int(fp))
    c.metric("Missed crashes", int(fn))
    d.metric("Seed", ss.seed)
    st.write("Confusion matrix")
    st.dataframe(pd.DataFrame([[int(tp), int(fn)], [int(fp), int(tn)]],
                              index=["Actual crash", "Actual non-crash"],
                              columns=["Predicted crash", "Predicted non-crash"]))
    with st.expander("All 40 traces"):
        st.dataframe(pd.DataFrame(table), use_container_width=True, hide_index=True)

# ---------------- AI ASSISTANT ----------------
with tab_ai:
    render_assistant(ss.lang, t("code"), speak_widget)

with st.expander("How detection works"):
    st.write("A crash is a spike of at least 3.5 g, not preceded by free-fall (below 0.5 g), "
             "and followed by near-stillness (std <= 0.22 g, mean near 1 g).")
with st.expander("Limitations"):
    st.write("- Tested only on synthetic data\n- Sample hospital and service data (no real phone numbers)\n"
             "- Alerts are simulated\n"
             "- Live GPS depends on browser permission and device accuracy; the phone crash sensor is not in this version\n"
             "- Call / WhatsApp / Maps buttons only open other apps; nothing is sent automatically\n"
             "- National helpline numbers must be verified\n"
             "- Voice is browser text-to-speech triggered by a button, depends on device voices; no voice input\n"
             "- Translations not reviewed by native speakers\n"
             "- AI assistant: basic mode uses fixed steps, AI mode may be wrong, not medical advice; "
             "Tamil/Hindi text not reviewed by a professional\n"
             "- Admin panel uses a demo password and session-only storage\n"
             "- OSRM and place search use free public servers, not for production\n"
             "- Night, rain and no-network conditions not tested\n"
             "- SMS fallback only prepares a message (no auto-send, no SMS gateway)\n"
             "- Manual SOS has unknown severity\n"
             "- Severity thresholds are not clinically validated")

# ---------------- ADMIN PANEL (sidebar, placed last so the log is up to date) ----------------
with st.sidebar.expander("🔐 Admin Panel"):
    pw = st.text_input(t("admin_pw"), type="password")
    if not pw:
        st.info(t("admin_info"))
    elif pw != ADMIN_PW:
        st.error(t("admin_wrong"))
    else:
        st.success("Admin mode (demo password, not real security)")
        st.caption("Changes apply only to this browser session. Download the JSON to keep them. "
                   "You can add an optional 'phone' column.")

        st.markdown("**Hospital data**")
        edited = st.data_editor(pd.DataFrame(ss.hospitals), num_rows="dynamic",
                                use_container_width=True, key="hosp_editor")
        if st.button("Save hospital changes"):
            e = edited.dropna(subset=["name", "lat", "lng"]).copy()
            e["trauma"] = e["trauma"].fillna(False).astype(bool)
            e["source"] = e["source"].fillna("TODO: add source")
            ss.hospitals = e.to_dict("records")
            st.success(f"Saved {len(ss.hospitals)} hospitals for this session.")
        st.download_button("Download hospitals.json",
                           pd.DataFrame(ss.hospitals).to_json(orient="records", indent=2),
                           file_name="hospitals.json")
        up = st.file_uploader("Upload hospitals.json (name, lat, lng, trauma, source)", type="json")
        if up is not None and st.button("Load uploaded file"):
            try:
                data = json.load(up)
                assert all({"name", "lat", "lng", "trauma"} <= set(x) for x in data)
                ss.hospitals = data
                st.success(f"Loaded {len(data)} hospitals.")
            except Exception:
                st.error("Invalid file. Each entry needs name, lat, lng, trauma.")

        st.markdown("**Incident log (this session only)**")
        if ss.log:
            ldf = pd.DataFrame(ss.log)
            st.dataframe(ldf, use_container_width=True, hide_index=True)
            st.download_button("Download log (.csv)", ldf.to_csv(index=False), file_name="incident_log.csv")
            if st.button("Clear log"):
                ss.log = []
                st.rerun()
        else:
            st.caption("No incidents yet.")