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
    "Chinese (Simplified)": "zh-Hans",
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
