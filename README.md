# Language Translator (Python / Streamlit)

A simple web app that translates text using the Azure AI Translator API,
built entirely in Python with Streamlit.

## How the key stays hidden

`app.py` reads the Azure key through `st.secrets`, which Streamlit loads
from `.streamlit/secrets.toml`. That file is listed in `.gitignore`, so it
never gets pushed to GitHub. When deployed, the key lives in Streamlit
Cloud's Secrets manager instead — visible only to you, never in the code.

## Running it locally

1. Install dependencies:
   ```
   pip install -r requirements.txt
   ```
2. Copy `.streamlit/secrets.toml.example` to `.streamlit/secrets.toml` and
   fill in your real Azure key and region.
3. Run the app:
   ```
   streamlit run app.py
   ```

## Deploying (so anyone, including your professor, can test it live — no key needed on their end)

1. Push this folder to a GitHub repository (the `secrets.toml.example` file
   is fine to include; your real `secrets.toml` will be ignored automatically).
2. Go to [share.streamlit.io](https://share.streamlit.io) and sign in with GitHub.
3. Click **New app**, pick your repo, branch, and `app.py` as the main file.
4. Before or after deploying, open **Settings → Secrets** on the app and paste:
   ```
   AZURE_TRANSLATOR_KEY = "your-real-key"
   AZURE_TRANSLATOR_REGION = "your-real-region"
   ```
5. Deploy. Streamlit gives you a live URL like
   `https://your-app-name.streamlit.app` — share that as your demo link.
   Visitors just use the app; they never see or need a key.
