## Streamlit Cloud Deployment

1. Push this repository to GitHub.
2. In Streamlit Community Cloud, click **New app**.
3. Select this repo and set:
   - Main file path: `frontend/streamlit_app.py`
   - Python version: `3.12` (or latest available)
4. Add app secrets in Streamlit:

```toml
SARVAM_API_KEY="your_sarvam_key"
TAVILY_API_KEY="your_tavily_key"
START_EMBEDDED_BACKEND="1"
BACKEND_LOG_LEVEL="info"
```

5. Deploy.

Notes:
- The Streamlit app now auto-starts the FastAPI backend on `127.0.0.1:8000` inside the same app container.
- If you host backend separately, set:
  - `API_BASE_URL="https://your-backend-domain"`
  - `START_EMBEDDED_BACKEND="0"`
