import io

import requests
import streamlit as st
from gtts import gTTS

# ---------------------------------------------------------------
# Page setup
# ---------------------------------------------------------------
st.set_page_config(page_title="Language Translator", page_icon="🌐", layout="centered")

# ---------------------------------------------------------------
# Languages shown in the dropdowns: display name -> language code
# ---------------------------------------------------------------
LANGUAGES = {
    "English": "en",
    "Urdu": "ur",
    "Arabic": "ar",
    "Spanish": "es",
    "French": "fr",
    "German": "de",
    "Chinese (Simplified)": "zh-Hans",import csv
import io
import uuid
from datetime import datetime, timedelta, timezone

import requests
import streamlit as st
from gtts import gTTS
from gtts.lang import tts_langs

import db

st.set_page_config(page_title="Language Translator", page_icon="🌐", layout="centered")

API = "https://api.cognitive.microsofttranslator.com"
AUTO = "Auto-detect"
MAX_CHARS = 2000    # protects your Azure quota on a public app
MAX_TARGETS = 5
TIMEOUT = 15        # seconds

# Used only if the full language list cannot be downloaded
FALLBACK_LANGUAGES = {
    "English": "en", "Urdu": "ur", "Arabic": "ar", "Spanish": "es",
    "French": "fr", "German": "de", "Chinese (Simplified)": "zh-Hans",
    "Hindi": "hi", "Japanese": "ja", "Korean": "ko", "Portuguese": "pt",
    "Russian": "ru", "Turkish": "tr", "Italian": "it",
}

# Azure codes that gTTS spells differently
TTS_ALIASES = {
    "zh-Hans": "zh-CN", "zh-Hant": "zh-TW", "he": "iw", "nb": "no",
    "fil": "tl", "pt-pt": "pt-PT", "fr-ca": "fr-CA",
}


@st.cache_data(ttl=86400, show_spinner=False)
def download_languages() -> dict:
    """All languages Azure can translate: display name -> code."""
    response = requests.get(
        f"{API}/languages",
        params={"api-version": "3.0", "scope": "translation"},
        headers={"Accept-Language": "en"},
        timeout=TIMEOUT,
    )
    response.raise_for_status()
    items = response.json()["translation"]
    return dict(sorted((info["name"], code) for code, info in items.items()))


def load_languages() -> dict:
    try:
        return download_languages()
    except (requests.RequestException, KeyError, ValueError):
        return FALLBACK_LANGUAGES


def translate(text: str, from_code: str, to_codes: list):
    """Translate into several languages. Returns (translations, detected_code)."""
    params = {"api-version": "3.0", "to": to_codes}
    if from_code:  # empty string means "auto-detect"
        params["from"] = from_code
    headers = {
        "Ocp-Apim-Subscription-Key": st.secrets["AZURE_TRANSLATOR_KEY"],
        "Ocp-Apim-Subscription-Region": st.secrets["AZURE_TRANSLATOR_REGION"],
        "Content-Type": "application/json",
    }
    response = requests.post(
        f"{API}/translate", params=params, headers=headers,
        json=[{"text": text}], timeout=TIMEOUT,
    )
    response.raise_for_status()
    result = response.json()[0]
    detected = result.get("detectedLanguage", {}).get("language")
    return [t["text"] for t in result["translations"]], detected


def text_to_speech(text: str, lang_code: str):
    """Return MP3 bytes, or None if audio is not available."""
    code = TTS_ALIASES.get(lang_code, lang_code.split("-")[0])
    if code not in tts_langs():
        return None
    try:
        buffer = io.BytesIO()
        gTTS(text=text, lang=code, timeout=TIMEOUT).write_to_fp(buffer)
        return buffer.getvalue()
    except Exception:  # audio is a bonus, never break the translation
        return None


def to_csv(rows: list) -> bytes:
    def safe(value):
        # Stops spreadsheet apps from running text as a formula
        return "'" + value if value.startswith(("=", "+", "-", "@")) else value

    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=list(rows[0]))
    writer.writeheader()
    writer.writerows({k: safe(v) for k, v in row.items()} for row in rows)
    return buffer.getvalue().encode("utf-8-sig")  # so Excel shows Urdu correctly


# ---------------------------------------------------------------
# State
# ---------------------------------------------------------------
languages = load_languages()
names_by_code = {code: name for name, code in languages.items()}
state = st.session_state
state.setdefault("session_id", str(uuid.uuid4()))
state.setdefault("history", [])
state.setdefault("result", None)
state.setdefault("source_lang", AUTO)
state.setdefault("target_langs", ["Urdu"])
state.setdefault("input_text", "")


def swap():
    """Runs before the page redraws, so it may change widget values."""
    result = state.result
    source = state.source_lang
    if source == AUTO:
        source = result and result["source"]
    if not source or not state.target_langs:
        return
    target = state.target_langs[0]
    if result and result["items"]:
        state.input_text = result["items"][0]["text"][:MAX_CHARS]
    state.source_lang = target
    state.target_langs = [source]
    state.result = None


# ---------------------------------------------------------------
# UI
# ---------------------------------------------------------------
st.title("🌐 Language Translator")
st.caption(f"Translate text into {len(languages)} languages using Azure AI Translator")

translate_tab, history_tab = st.tabs(["Translate", "History"])

with translate_tab:
    col1, col2, col3 = st.columns([5, 1, 5], vertical_alignment="bottom")
    with col1:
        st.selectbox("From", [AUTO] + list(languages), key="source_lang")
    with col2:
        can_swap = state.source_lang != AUTO or bool(state.result and state.result["source"])
        st.button("⇄", on_click=swap, disabled=not can_swap, help="Swap languages")
    with col3:
        st.multiselect("To", list(languages), key="target_langs", max_selections=MAX_TARGETS)

    st.text_area("Enter text to translate", height=150, max_chars=MAX_CHARS,
                 key="input_text", placeholder="Type or paste text here...")

    if st.button("Translate", type="primary"):
        text = state.input_text.strip()
        targets = list(state.target_langs)
        if not text:
            st.warning("Please enter some text to translate.")
        elif not targets:
            st.warning("Please choose at least one target language.")
        else:
            state.result = None
            with st.spinner("Translating..."):
                try:
                    from_code = "" if state.source_lang == AUTO else languages[state.source_lang]
                    outputs, detected = translate(text, from_code, [languages[t] for t in targets])
                    source = names_by_code.get(detected) if detected else None
                    state.result = {
                        "source": source or (None if detected else state.source_lang),
                        "detected": bool(detected),
                        "items": [
                            {"lang": lang, "text": out,
                             "audio": text_to_speech(out, languages[lang])}
                            for lang, out in zip(targets, outputs)
                        ],
                    }
                    rows = [
                        {"from_lang": source or detected or state.source_lang,
                         "to_lang": lang, "source_text": text, "translated_text": out}
                        for lang, out in zip(targets, outputs)
                    ]
                    stamp = datetime.now(timezone(timedelta(hours=5))).strftime("%Y-%m-%d %H:%M PKT")
                    state.history = [{"time": stamp, **row} for row in rows] + state.history
                    if db.is_configured():
                        try:
                            db.save(state.session_id, rows)
                        except Exception as e:
                            print(f"Database error: {type(e).__name__}: {e}")
                            st.toast("Translated, but could not save to the database.")
                    # Redraw so the swap button and History tab are up to date
                    st.rerun()
                except requests.exceptions.HTTPError as e:
                    st.error(f"Translation failed (error {e.response.status_code}). Please try again.")
                except requests.exceptions.RequestException:
                    st.error("Could not reach the translation service. Please try again.")
                except KeyError:
                    st.error("Azure keys are missing from Streamlit Secrets.")

    if state.result:
        if state.result["detected"] and state.result["source"]:
            st.info(f"Detected language: {state.result['source']}")
        for item in state.result["items"]:
            st.subheader(item["lang"])
            st.code(item["text"], language=None, wrap_lines=True)
            if item["audio"]:
                st.audio(item["audio"], format="audio/mp3")

with history_tab:
    if not state.history:
        st.write("No translations yet.")
    else:
        st.download_button("Download CSV", to_csv(state.history),
                           file_name="translations.csv", mime="text/csv")
        for row in state.history[:20]:
            with st.container(border=True):
                st.caption(f"{row['time']} · {row['from_lang']} → {row['to_lang']}")
                st.text(row["source_text"])
                st.text(row["translated_text"])
        if len(state.history) > 20:
            st.caption("Showing the latest 20. The CSV has all of this session.")

    "Hindi": "hi",
    "Japanese": "ja",
    "Korean": "ko",
    "Portuguese": "pt",
    "Russian": "ru",
    "Turkish": "tr",
    "Italian": "it",
}


def translate(text: str, from_code: str, to_code: str) -> str:
    """Call the Azure Translator API and return the translated text.

    The key and region come from st.secrets, which Streamlit loads from
    .streamlit/secrets.toml locally, or from the Secrets manager when
    deployed — never from this file, so it's safe to publish on GitHub.
    """
    key = st.secrets["AZURE_TRANSLATOR_KEY"]
    region = st.secrets["AZURE_TRANSLATOR_REGION"]

    endpoint = "https://api.cognitive.microsofttranslator.com/translate"
    params = {"api-version": "3.0", "to": to_code}
    if from_code:  # empty string means "auto-detect", so we omit "from"
        params["from"] = from_code

    headers = {
        "Ocp-Apim-Subscription-Key": key,
        "Ocp-Apim-Subscription-Region": region,
        "Content-Type": "application/json",
    }

    response = requests.post(endpoint, params=params, headers=headers, json=[{"text": text}])
    response.raise_for_status()
    return response.json()[0]["translations"][0]["text"]


def text_to_speech(text: str, lang_code: str) -> bytes:
    """Convert text to speech and return MP3 audio bytes."""
    # gTTS only wants the base language (e.g. "zh" not "zh-Hans")
    short_code = lang_code.split("-")[0]
    tts = gTTS(text=text, lang=short_code)
    buffer = io.BytesIO()
    tts.write_to_fp(buffer)
    return buffer.getvalue()


# ---------------------------------------------------------------
# UI
# ---------------------------------------------------------------
st.title("🌐 Language Translator")
st.caption("Translate text instantly using Azure AI Translator")

col1, col2 = st.columns(2)
with col1:
    source_lang = st.selectbox("From", ["Auto-detect"] + list(LANGUAGES.keys()))
with col2:
    target_lang = st.selectbox("To", list(LANGUAGES.keys()), index=1)

input_text = st.text_area("Enter text to translate", height=150, placeholder="Type or paste text here...")

if st.button("Translate", type="primary"):
    if not input_text.strip():
        st.warning("Please enter some text to translate.")
    else:
        from_code = "" if source_lang == "Auto-detect" else LANGUAGES[source_lang]
        to_code = LANGUAGES[target_lang]

        with st.spinner("Translating..."):
            try:
                translated_text = translate(input_text, from_code, to_code)

                st.subheader("Translation")
                # st.code shows a built-in copy-to-clipboard icon — no extra code needed
                st.code(translated_text, language=None)

                audio_bytes = text_to_speech(translated_text, to_code)
                st.audio(audio_bytes, format="audio/mp3")

            except requests.exceptions.HTTPError as e:
                st.error(f"Translation failed: {e}")
            except Exception as e:
                st.error(f"Something went wrong: {e}")
