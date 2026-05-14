# 🧘 Serenova AI — Calm Assistant Backend

AI-powered stress relief chat and real-time voice meditation agent.  
Your personal meditation coach powered by **Google Gemini** and **ElevenLabs**.

---

## ✨ Features

| Feature | Description |
|---------|-------------|
| **AI Chat** | Text-based stress relief conversations with calming guidance |
| **Voice Agent** | Real-time voice meditation — speak and hear AI responses |
| **Guided Meditation** | AI-generated meditation sessions (1–30 minutes) |
| **Multi-Voice** | 4 voice presets — female/male, calm/deep tones |
| **JWT Auth** | Secure user registration and login |
| **Conversation History** | Persistent chat history for logged-in users |
| **WebSocket** | Real-time voice streaming for mobile apps |

---

## 🚀 Quick Start

### 1. Prerequisites

- **Python 3.10+**
- **ffmpeg** (required for Whisper speech-to-text)

Install ffmpeg:
```bash
# macOS
brew install ffmpeg

# Ubuntu/Debian
sudo apt install ffmpeg
```

### 2. Setup

```bash
cd serenova_backend

# Create virtual environment
python3 -m venv venv
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Configure API keys
cp .env.example .env
# Edit .env and add your GEMINI_API_KEY and ELEVENLABS_API_KEY
```

### 3. Run

```bash
python3 -m uvicorn main:app --reload --port 8000
```

Open **http://localhost:8000/docs** for the interactive API documentation.

---

## 🔑 API Keys Required

| Key | Get it from |
|-----|-------------|
| `GEMINI_API_KEY` | [Google AI Studio](https://aistudio.google.com/apikey) |
| `ELEVENLABS_API_KEY` | [ElevenLabs Settings](https://elevenlabs.io/app/settings/api-keys) |

---

## 📡 API Endpoints

### Chat
| Method | Path | Description |
|--------|------|-------------|
| `POST` | `/chat` | Text chat with AI coach |
| `GET` | `/conversations` | Get chat history (auth required) |

### Voice
| Method | Path | Description |
|--------|------|-------------|
| `POST` | `/voice-response` | Text → Speech (select voice) |
| `POST` | `/voice-chat` | Audio → AI → Audio |
| `WS` | `/voice` | Real-time voice streaming |
| `GET` | `/voices` | List voice presets |

### Meditation
| Method | Path | Description |
|--------|------|-------------|
| `POST` | `/meditation` | Generate meditation text |
| `POST` | `/meditation/audio` | Generate meditation as MP3 |

### Auth
| Method | Path | Description |
|--------|------|-------------|
| `POST` | `/auth/register` | Register account |
| `POST` | `/auth/login` | Login, get JWT |

### System
| Method | Path | Description |
|--------|------|-------------|
| `GET` | `/health` | Health check |

---

## 🎙️ Voice Presets

| Preset | Voice |
|--------|-------|
| `female_default` | Sarah — Warm & Soothing |
| `female_calm` | Gigi — Gentle & Calm |
| `male_deep` | Daniel — Deep & Reassuring |
| `male_soft` | Liam — Soft & Peaceful |

---

## 📱 Mobile Integration

### Text Chat
```json
POST /chat
{
  "message": "I feel anxious about work"
}
```

### Voice Response
```json
POST /voice-response
{
  "text": "Take a slow, deep breath...",
  "voice": "female_calm"
}
```

### WebSocket Voice
```javascript
const ws = new WebSocket("ws://localhost:8000/voice?voice=female_default");
ws.onopen = () => ws.send(audioBlob);
ws.onmessage = (event) => playAudio(event.data);
```

---

## 🐳 Docker Deployment

```bash
# Build and run with PostgreSQL + Redis
docker-compose up --build

# Or just the API with SQLite
docker build -t serenova-api .
docker run -p 8000:8000 --env-file .env serenova-api
```

---

## 📁 Project Structure

```
serenova_backend/
├── main.py              # FastAPI app + all endpoints
├── config.py            # Settings & voice presets
├── prompts.py           # AI system prompts
├── ai_chat_engine.py    # Gemini LLM integration
├── speech_to_text.py    # Whisper STT
├── text_to_speech.py    # ElevenLabs TTS
├── voice_agent.py       # STT → AI → TTS pipeline
├── models.py            # Pydantic schemas
├── database.py          # SQLAlchemy models
├── auth.py              # JWT authentication
├── requirements.txt     # Python dependencies
├── Dockerfile           # Container build
├── docker-compose.yml   # Full stack deployment
├── .env                 # API keys (create from .env.example)
└── .env.example         # Template
```
