# SMART-CHAT-API

Personal chat API backend with owner-managed API keys and Google Gemini integration. See deployment instructions below.

## Railway variables
- `SMART_ADMIN_TOKEN`: long private owner secret.
- `GEMINI_API_KEY`: your own Google AI Studio key.
- `GEMINI_MODEL`: `gemini-2.5-flash`.
- `DATABASE_PATH`: `/tmp/smart_chat.db` for temporary testing.

AI requests use your Gemini key. The API server and SMART API keys are managed by this repository; Gemini usage follows Google's quotas and terms.
