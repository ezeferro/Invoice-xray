# Invoice X-Ray 🔍
> 100% local credit card bill analyzer — no cloud, no data leaks.

## Stack
- **Frontend**: Plain HTML/CSS/JS (no build step)
- **Backend**: Python + FastAPI
- **PDF parsing**: pdfplumber
- **LLM**: Ollama (runs locally on your machine)

---

## 1. Install Ollama

```bash
# macOS / Linux
curl -fsSL https://ollama.com/install.sh | sh

# Windows: download installer from https://ollama.com/download
```

Start Ollama:
```bash
ollama serve
```

Pull a model (pick one):
```bash
# Recommended: best balance of speed and accuracy
ollama pull llama3.1:8b

# Faster, lighter (less accurate on structured JSON):
ollama pull llama3.2

# Larger, more accurate (needs more RAM):
ollama pull llama3.1:70b
```

> **RAM guide**: 8b model needs ~6GB RAM, 70b needs ~40GB RAM.

---

## 2. Set up the Python backend

```bash
cd backend

# Create virtual environment
python3 -m venv venv
source venv/bin/activate   # Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Run the backend
uvicorn main:app --reload --port 8000
```

The API will be at: http://localhost:8000

---

## 3. Open the frontend

Open `frontend/index.html` directly in your browser:
```bash
open frontend/index.html        # macOS
xdg-open frontend/index.html   # Linux
start frontend/index.html       # Windows
```

Or let the backend serve it (already configured):
```
http://localhost:8000
```

---

## Configuration

To change the model or Ollama URL, set environment variables before starting the backend:

```bash
OLLAMA_MODEL=llama3.2 uvicorn main:app --reload
OLLAMA_URL=http://192.168.1.10:11434 uvicorn main:app --reload
```

---

## API Endpoints

| Endpoint | Method | Description |
|---|---|---|
| `GET /health` | GET | Check Ollama connection + available models |
| `GET /config` | GET | Current model and Ollama URL |
| `POST /analyze` | POST | Upload PDF → returns invoice JSON |

---

## Troubleshooting

**"Backend offline"** → Run `uvicorn main:app --reload` in the `backend/` folder.

**"Ollama not running"** → Run `ollama serve` in a terminal.

**"Model returned invalid JSON"** → Switch to a larger model: `OLLAMA_MODEL=llama3.1:8b`

**Scanned PDF (image-based)** → pdfplumber can't read image PDFs. You'll need OCR support (future feature). Try a PDF exported from your bank's website, not a scanned photo.

**Slow response** → Normal for local LLMs. 8b model takes ~20-60s depending on your hardware.

---

## Roadmap

- [ ] v1.1 — Chat with your invoice (ask questions about charges)
- [ ] v1.2 — Batch mode: upload multiple months, see trends
- [ ] v1.3 — Price change highlights (↑ red / ↓ green with % diff)
- [ ] v1.4 — OCR support for scanned PDFs
