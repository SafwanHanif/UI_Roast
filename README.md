# UI Roast

Upload a UI screenshot. Get 3 roasts (mild, medium, savage) in Pashto and Urdu with voice.

## Run

    pip install -r requirements.txt
    cp .env.example .env      # then paste your Google AI Studio key
    uvicorn main:app --reload

Open http://127.0.0.1:8000

## How it works

- Frontend: HTML, CSS, JavaScript (brutalist style), served from /static
- POST /api/roast: image goes to Gemini vision, returns 3 roasts as JSON
- POST /api/speak: text goes to Gemini TTS, returns WAV audio
