# ZWS Ai — Android source project

A small Persian-first Android chatbot UI built with Python + Kivy. The interface uses a dark navy background with purple and blue accents.

## What is included
- Chat screen and message bubbles
- Local conversation history
- Settings for an OpenAI-compatible chat-completions endpoint
- Model ID and API-key configuration
- Background network request so the UI remains responsive

## Connect a free model
This starter uses an OpenRouter-compatible endpoint by default:
- API URL: `https://openrouter.ai/api/v1/chat/completions`
- Suggested model ID: `google/gemma-3-4b-it:free`

Free model availability, rate limits, and access rules can change. Create an account and obtain your own API key from the provider. The app does not include a key.

You can also use another provider that supports the OpenAI Chat Completions request format by changing the API URL and model ID in Settings.

## Run locally
Use Python 3.10+ and install dependencies:

```bash
pip install -r requirements.txt
python main.py
```

## Build an Android APK
Buildozer is most straightforward on Linux or WSL (not directly on standard Windows):

```bash
pip install buildozer
buildozer android debug
```

The APK is normally created in the `bin/` directory. For a release build, configure signing before distribution.

## Important security note
This starter stores the API key locally in the app's private data directory. This is acceptable for a personal prototype, but a key embedded in a distributed app can be extracted. Do not publish an APK containing a personal API key. For a public app, put provider calls behind your own authenticated backend.

## Project structure
```text
ZWS_Ai/
  main.py
  buildozer.spec
  requirements.txt
  README.md
```

## Current limitations
- This is a functional starter, not a finished production app.
- No streaming token animation, voice, image upload, or account sync yet.
- Some providers return a different response format; this code expects OpenAI-compatible `choices[0].message.content`.
