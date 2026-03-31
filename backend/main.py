from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
import pdfplumber
import httpx
import json
import re
import io
import os

app = FastAPI(title="Invoice X-Ray API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "llama3.1:8b")

SYSTEM_PROMPT = """You are an expert financial analyst specializing in credit card billing transparency.
You will receive raw text extracted from a credit card invoice (in English or Spanish).

Your job: extract ALL charges, explain each one clearly, flag suspicious or unknown items, and compute the total.

Respond ONLY with a valid JSON object. No markdown, no backticks, no extra text. Structure:
{
  "currency": "ARS" or "USD" or detected currency symbol,
  "total_due": number,
  "due_date": "string or null",
  "billing_period": "string or null",
  "card_last4": "string or null",
  "summary": "2-3 sentence plain-language summary in the same language as the document",
  "categories": [
    { "name": "category name", "total": number, "count": number }
  ],
  "charges": [
    {
      "name": "charge name / merchant",
      "amount": number,
      "date": "string or null",
      "category": "Shopping | Dining | Tax | Fee | Subscription | Refund | Interest | Unknown | Other",
      "description": "Plain-language explanation of what this charge is. Be specific about taxes, fees, surcharges.",
      "status": "normal | suspicious | unknown",
      "flag": "If suspicious or unknown: explain exactly WHY. null otherwise."
    }
  ]
}

Rules:
- amount is always a number. Negative = credit or refund.
- Include EVERY line item: taxes, fees, interest, surcharges — no exceptions.
- 'suspicious' = seems wrong, duplicated, or unusually high.
- 'unknown' = unclear merchant name, unexplained code, or no obvious reason.
- Never group or skip charges. Full transparency always.
"""


def extract_pdf_text(pdf_bytes: bytes) -> str:
    text_parts = []
    with pdfplumber.open(io.BytesIO(pdf_bytes)) as pdf:
        for i, page in enumerate(pdf.pages):
            page_text = page.extract_text()
            if page_text:
                text_parts.append(f"--- PAGE {i+1} ---\n{page_text}")
            # Also try to extract tables
            tables = page.extract_tables()
            for table in tables:
                for row in table:
                    if row:
                        cleaned = " | ".join(str(cell or "").strip() for cell in row)
                        if cleaned.strip(" |"):
                            text_parts.append(cleaned)
    return "\n".join(text_parts)


def clean_json_response(raw: str) -> dict:
    # Strip markdown fences if model disobeys
    clean = re.sub(r"```json|```", "", raw).strip()
    # Find the first { to last }
    start = clean.find("{")
    end = clean.rfind("}") + 1
    if start == -1 or end == 0:
        raise ValueError("No JSON object found in model response")
    return json.loads(clean[start:end])


@app.get("/health")
async def health():
    # Check Ollama is reachable
    try:
        async with httpx.AsyncClient(timeout=5) as client:
            r = await client.get(f"{OLLAMA_URL}/api/tags")
            models = [m["name"] for m in r.json().get("models", [])]
        return {"status": "ok", "ollama": "connected", "available_models": models}
    except Exception as e:
        return {"status": "ok", "ollama": "unreachable", "error": str(e)}


@app.get("/config")
async def get_config():
    return {"model": OLLAMA_MODEL, "ollama_url": OLLAMA_URL}


@app.post("/analyze")
async def analyze_invoice(file: UploadFile = File(...)):
    if not file.filename.endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are supported.")

    pdf_bytes = await file.read()
    if len(pdf_bytes) > 20 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="File too large (max 20MB).")

    # Extract text
    try:
        pdf_text = extract_pdf_text(pdf_bytes)
    except Exception as e:
        raise HTTPException(status_code=422, detail=f"Could not read PDF: {str(e)}")

    if not pdf_text.strip():
        raise HTTPException(status_code=422, detail="PDF appears to be empty or image-only (scanned). Try a text-based PDF.")

    # Call Ollama
    payload = {
        "model": OLLAMA_MODEL,
        "system": SYSTEM_PROMPT,
        "prompt": f"Analyze this credit card invoice and return only JSON:\n\n{pdf_text}",
        "stream": False,
        "options": {
            "temperature": 0.1,
            "num_predict": 4096,
        }
    }

    try:
        async with httpx.AsyncClient(timeout=120) as client:
            response = await client.post(f"{OLLAMA_URL}/api/generate", json=payload)
            response.raise_for_status()
    except httpx.ConnectError:
        raise HTTPException(
            status_code=503,
            detail="Cannot connect to Ollama. Make sure it's running: `ollama serve`"
        )
    except httpx.TimeoutException:
        raise HTTPException(status_code=504, detail="Ollama took too long to respond. Try a smaller/faster model.")
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Ollama error: {str(e)}")

    raw_text = response.json().get("response", "")

    try:
        invoice_data = clean_json_response(raw_text)
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Model returned invalid JSON. Try a larger model. Raw: {raw_text[:300]}"
        )

    return invoice_data


# Serve frontend
frontend_path = os.path.join(os.path.dirname(__file__), "..", "frontend")
if os.path.exists(frontend_path):
    app.mount("/", StaticFiles(directory=frontend_path, html=True), name="frontend")
