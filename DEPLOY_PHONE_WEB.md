# Run Olmike Trade Verdict on Phone / Web

You have **3 easy options**. Easiest for phone = free Streamlit Cloud.

---

## Option A — Streamlit Community Cloud (recommended for phone)

1. Create a free account: https://share.streamlit.io  
2. Put this project on **GitHub** (free):
   - Create a new public repo
   - Upload the whole `Olmike_TradeVerdict_Standalone` folder contents
3. On Streamlit Cloud → **New app**
   - Repository: your repo
   - Branch: `main`
   - Main file path: `app/streamlit_app.py`
4. Deploy → you get a link like:
   `https://your-app-name.streamlit.app`
5. Open that link on your **phone browser** (Chrome/Safari).  
   Add to Home Screen for an app-like icon.

**No PC needed after deploy** — only phone + internet.

---

## Option B — Same Wi‑Fi as your PC (local network)

On your computer:
```bash
cd Olmike_TradeVerdict_Standalone
pip install -r requirements.txt
streamlit run app/streamlit_app.py --server.address 0.0.0.0 --server.port 8501
```

Find your PC’s LAN IP:
- Windows: `ipconfig` → IPv4 (e.g. 192.168.1.10)
- Mac/Linux: `ifconfig` or `ip addr`

On phone (same Wi‑Fi):
```text
http://192.168.1.10:8501
```

PC must stay on.

---

## Option C — Temporary public link from PC (ngrok)

1. Run Streamlit locally (as in README)
2. Install ngrok: https://ngrok.com  
3. Run:
```bash
ngrok http 8501
```
4. Open the `https://....ngrok.io` link on your phone (works on mobile data too).  
   Link expires when you stop ngrok / PC.

---

## Phone tips
- Use **portrait** mode; open the **sidebar (☰)** for Scan / settings
- Start with fewer symbols (5–8) so scans stay fast on mobile data
- Yahoo data needs internet

## Security
- Do not put broker passwords in this app (there are none)
- Public Streamlit apps are visible to anyone with the link — don’t paste private keys
