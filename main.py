import base64
import io
import json
import os
import wave

import httpx
from dotenv import load_dotenv
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

load_dotenv()

API_KEY = os.getenv("GOOGLE_API_KEY")
BASE = "https://generativelanguage.googleapis.com/v1beta/models"
VISION_MODEL = "gemini-3.5-flash-lite"
TTS_MODEL = "gemini-2.5-flash-preview-tts"
VOICE = "Fenrir"
MAX_BYTES = 5 * 1024 * 1024
ALLOWED = {"image/png", "image/jpeg", "image/webp"}

app = FastAPI(title="UI Roast")

ROAST_PROMPT = """You are a sarcastic senior UI/UX designer.
Look at the uploaded design and roast it. Mention real things you can see:
colors, spacing, fonts, alignment, hierarchy, contrast, buttons, clutter.

Write exactly 3 roasts with rising intensity:
1. Mild: a gentle jab
2. Medium: clearly mocking
3. Savage: brutal but funny

Rules:
- Roast the design only. Never attack a person, gender, religion, ethnicity or tribe.
- No swearing.
- Each roast is 2 short sentences.
- Write each roast in Peshawari Pashto dialect (Roman/Latin script, the way people in Peshawar actually speak it, casual and street-style) and Roman Urdu (Latin script).
  Also give a short English version.
- Keep it natural and spoken, the way a friend would say it out loud.

Return only JSON in this shape:
{"roasts":[{"level":"Mild","pashto":"...","urdu":"...","english":"..."},
{"level":"Medium","pashto":"...","urdu":"...","english":"..."},
{"level":"Savage","pashto":"...","urdu":"...","english":"..."}]}"""

TTS_STYLE = {
    "ps": "Read this Peshawari Pashto text out loud in a playful, sarcastic tone, in the Peshawari dialect: ",
    "ur": "Read this Roman Urdu text out loud in a playful, sarcastic tone: ",
}


class SpeakRequest(BaseModel):
    text: str
    lang: str  # "ps" or "ur"


def need_key():
    if not API_KEY:
        raise HTTPException(500, "GOOGLE_API_KEY is missing. Add it to your .env file.")


@app.post("/api/roast")
async def roast(file: UploadFile = File(...), level: str = Form("Mild")):
    need_key()
    if level not in {"Mild", "Medium", "Savage"}:
        raise HTTPException(400, "level must be Mild, Medium or Savage.")
    if file.content_type not in ALLOWED:
        raise HTTPException(400, "Upload a PNG, JPG or WEBP image.")
    data = await file.read()
    if len(data) > MAX_BYTES:
        raise HTTPException(400, "Image is larger than 5 MB.")

    body = {
        "contents": [
            {
                "parts": [
                    {"text": ROAST_PROMPT},
                    {
                        "inline_data": {
                            "mime_type": file.content_type,
                            "data": base64.b64encode(data).decode(),
                        }
                    },
                ]
            }
        ],
        "generationConfig": {"temperature": 1.0},
    }
    async with httpx.AsyncClient(timeout=60) as client:
        r = await client.post(
            f"{BASE}/{VISION_MODEL}:generateContent",
            headers={"x-goog-api-key": API_KEY},
            json=body,
        )
    if r.status_code != 200:
        raise HTTPException(502, f"Gemini error: {r.text[:300]}")

    try:
        raw = r.json()["candidates"][0]["content"]["parts"][0]["text"]
        # strip markdown code fences if model wraps JSON in ```json ... ```
        raw = raw.strip().lstrip("```json").lstrip("```").rstrip("```").strip()
        roasts = json.loads(raw)["roasts"]
        roast = next((x for x in roasts if x["level"] == level), roasts[0])
    except (KeyError, IndexError, json.JSONDecodeError):
        raise HTTPException(502, "Could not read the roast from the model. Try again.")
    return {"roast": roast}


@app.post("/api/speak")
async def speak(req: SpeakRequest):
    need_key()
    if req.lang not in TTS_STYLE:
        raise HTTPException(400, "lang must be 'ps' or 'ur'.")
    if not req.text.strip() or len(req.text) > 600:
        raise HTTPException(400, "Text is empty or too long.")

    body = {
        "contents": [{"parts": [{"text": TTS_STYLE[req.lang] + req.text}]}],
        "generationConfig": {
            "responseModalities": ["AUDIO"],
            "speechConfig": {
                "voiceConfig": {"prebuiltVoiceConfig": {"voiceName": VOICE}}
            },
        },
    }
    async with httpx.AsyncClient(timeout=90) as client:
        r = await client.post(
            f"{BASE}/{TTS_MODEL}:generateContent",
            headers={"x-goog-api-key": API_KEY},
            json=body,
        )
    if r.status_code != 200:
        raise HTTPException(502, f"TTS error: {r.text[:300]}")

    try:
        part = r.json()["candidates"][0]["content"]["parts"][0]
        pcm = base64.b64decode(part.get("inlineData", part.get("inline_data", {})).get("data", ""))
        if not pcm:
            raise KeyError
    except (KeyError, IndexError):
        raise HTTPException(502, "No audio came back.")

    # Gemini returns raw 24 kHz 16-bit mono PCM. Wrap it as WAV for the browser.
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(24000)
        w.writeframes(pcm)
    return Response(buf.getvalue(), media_type="audio/wav")


@app.get("/")
def index():
    return FileResponse("static/index.html")


app.mount("/static", StaticFiles(directory="static"), name="static")
