# Language Translator

A web app that translates text between languages using the Azure AI Translator API, built with Python and Streamlit.

## How it works

Enter text, pick a source and target language, and click Translate. The app sends the text to Azure's Translator API and displays the result, with an option to listen to it via text-to-speech.

The Azure API key is never stored in the code — it's read from Streamlit secrets, kept separately from the repo.
