# Deploy Skylark BI Agent

## Option A — Streamlit Community Cloud (recommended, free permanent URL)

Gives you a public link like `https://skylark-bi-agent.streamlit.app`.

### 1. Push to GitHub

```powershell
cd c:\Users\Tejas\skylark-bi-agent
git add app.py src/ requirements.txt runtime.txt .streamlit/config.toml .streamlit/secrets.toml.example run.ps1 run.bat scripts/
git commit -m "Prepare Streamlit Cloud deployment"
git remote add origin https://github.com/YOUR_USERNAME/skylark-bi-agent.git
git push -u origin main
```

Never commit `.env` or `.streamlit/secrets.toml` (already in `.gitignore`).

### 2. Deploy on Streamlit Cloud

1. Go to [share.streamlit.io](https://share.streamlit.io) and sign in with GitHub.
2. Click **New app**.
3. Set **Repository** to your repo, **Branch** to `main`, **Main file path** to `app.py`.
4. Open **Advanced settings → Secrets** and paste the contents of `.streamlit/secrets.toml.example`, filling in your real keys:

```toml
GROQ_API_KEY = "gsk_..."
MONDAY_API_KEY = "eyJ..."
MONDAY_DEALS_BOARD_ID = 5030220426
MONDAY_WO_BOARD_ID = 5030220425
LLM_PROVIDER = "groq"
LLM_MODEL = "llama-3.3-70b-versatile"
```

5. Click **Deploy**. First build takes 2–5 minutes.

Your live URL appears in the dashboard (e.g. `https://skylark-bi-agent-YOURNAME.streamlit.app`).

When secrets are configured on Cloud, the app auto-connects — no manual **Connect** click needed.

---

## Option B — ngrok (instant temporary URL for demos)

Use this to share localhost in minutes without GitHub.

1. Start the app locally: `.\run.ps1`
2. Install [ngrok](https://ngrok.com/download) and run:

```powershell
ngrok http 8501
```

3. Copy the `https://….ngrok-free.app` URL from the ngrok terminal.

The tunnel closes when you stop ngrok or close the Streamlit terminal.

---

## Option C — Other hosts

Railway, Render, and Fly.io can run Streamlit with a `streamlit run app.py --server.port $PORT --server.address 0.0.0.0` start command. Streamlit Community Cloud is simplest for this project.
