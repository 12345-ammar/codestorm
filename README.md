# AI PDF Chatbot — Deployment Package

This project has a FastAPI backend and a Streamlit frontend.

## 1. Before deploying

1. Revoke the Gemini API key that was hard-coded in the original notebook.
2. Create a new Gemini API key.
3. Never upload `.env` or `secrets.toml` containing real keys to GitHub.

## 2. Run locally

### Backend
Open a terminal in `backend/`:

```bash
python -m venv venv
# Windows:
venv\Scripts\activate
# macOS/Linux:
# source venv/bin/activate

pip install -r requirements.txt
```

Create `backend/.env` using `.env.example` and add your new key:

```env
GEMINI_API_KEY=your_new_key
```

Start API:

```bash
uvicorn main:app --reload
```

API docs: http://127.0.0.1:8000/docs

### Frontend
Open another terminal in `frontend/`:

```bash
pip install -r requirements.txt
```

Run:

```bash
streamlit run app.py
```

By default the frontend connects to `http://127.0.0.1:8000`.

## 3. Deploy backend on Render

1. Push this project to a GitHub repository.
2. In Render, create a new **Web Service** and connect the repository.
3. Set **Root Directory** to `backend`.
4. Build command: `pip install -r requirements.txt`
5. Start command: `uvicorn main:app --host 0.0.0.0 --port $PORT`
6. Add environment variable `GEMINI_API_KEY` with your new key.
7. Deploy and test `https://YOUR-SERVICE.onrender.com/health`.

The first deployment can take time because sentence-transformers downloads a model.
Use a Render instance with enough RAM for PyTorch and the embedding model. Free instances may run out of memory or sleep.

## 4. Deploy frontend on Streamlit Community Cloud

1. Create a Streamlit Community Cloud app connected to the same GitHub repository.
2. Set **Main file path** to `frontend/app.py`.
3. In app Settings → Secrets, add:

```toml
BACKEND_URL = "https://YOUR-SERVICE.onrender.com"
```

4. Deploy.

## 5. Important limitations in this starter version

- The vector index is held in backend memory. If Render restarts or redeploys, upload the PDF again.
- This starter version has one shared in-memory document index. It is suitable for a class demo or single-user project, not multiple users uploading private PDFs concurrently.
- For production multi-user use, add per-user sessions, authentication, persistent storage, file-size limits, and restricted CORS origins.
- The original notebook built FAISS from `document`; this app correctly builds it from `chunks`.
