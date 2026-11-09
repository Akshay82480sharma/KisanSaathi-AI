# KisanSaathi AI backend

FastAPI scaffold for the KisanSaathi AI voice-first agricultural assistant. This milestone prepares the Gnani Prisma v2.5 speech-to-text test; it does not call Gnani until you run the test command yourself.

## PowerShell setup

Open PowerShell and run these commands from the project root:

```powershell
Set-Location -LiteralPath 'D:\AI\New folder'
python --version
python -m venv .\backend\.venv
.\backend\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r .\backend\requirements.txt
```

If PowerShell blocks virtual environment activation, run this in the same PowerShell window, then activate again:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\backend\.venv\Scripts\Activate.ps1
```

## Run the API

With the virtual environment active:

```powershell
Set-Location -LiteralPath 'D:\AI\New folder\backend'
uvicorn app.main:app --reload
```

Open `http://127.0.0.1:8000/` for the root response, `http://127.0.0.1:8000/health` for health, and `http://127.0.0.1:8000/docs` for the interactive API documentation. Stop the server with Ctrl+C.

## Prepare a real Hindi audio sample

Record or otherwise provide a genuine 5–10 second Hindi speech sample and save it as:

```text
D:\AI\New folder\backend\test_audio.wav
```

The sample file is intentionally not included. Use a WAV recording; do not create an empty or synthetic placeholder file.

## Configure credentials locally

The root `.env.example` contains only a placeholder. When you are ready to run the external integration test, make a local backend environment file and edit it on your computer:

```powershell
Set-Location -LiteralPath 'D:\AI\New folder\backend'
Copy-Item -LiteralPath '..\.env.example' -Destination '.env'
notepad .env
```

Replace `YOUR_API_KEY_ID_HERE` locally with your own Gnani API key ID. Do not share it in chat or commit `backend/.env`. The configured variables include Prisma v2.5 at `https://api.vachana.ai/stt/v3`, Timbre v2.5 at `https://api.vachana.ai/api/v1/tts/inference`, and the default language `hi-IN`.

## Run the Prisma v2.5 integration test

This command sends the local Hindi WAV sample to the configured Gnani STT URL using the `X-API-Key-ID` header, multipart field `audio_file`, and `language_code=hi-IN`. Run it only when you are ready to make that external request:

```powershell
Set-Location -LiteralPath 'D:\AI\New folder\backend'
.\.venv\Scripts\Activate.ps1
python test_gnani_stt.py
```

The script prints the returned success flag, transcript, and model. It fails clearly if the local API key or sample file has not been configured.