# ⚡ SL Code Arena

A LeetCode-style Python coding platform built for Sri Lankan A/L Computer Science students.
AI-generated problems with local context, time limits, scoring, and a live leaderboard.

---

## Features

- 🤖 **AI-generated problems** via Google Gemini — each problem is unique with Sri Lankan context
- 📊 **Three difficulty tiers** — Easy (5 min), Medium (10 min), Hard (15 min)
- ⏱ **Countdown timer** — score bonus for faster solves
- ✅ **Auto-graded** — code runs against hidden test cases in a secure subprocess
- 🏆 **Leaderboard** — persistent session leaderboard with rank badges
- 🐍 **Python 3 only** — ideal for A/L CS students

---

## Quick Start

### 1. Prerequisites

- Python 3.10+
- A [Google Gemini API key](https://aistudio.google.com/app/apikey)

### 2. Install Backend Dependencies

```bash
cd backend
pip install -r requirements.txt
```

### 3. Set Your Gemini API Key

**Linux / macOS:**
```bash
export GEMINI_API_KEY="your_key_here"
```

**Windows (PowerShell):**
```powershell
$env:GEMINI_API_KEY="your_key_here"
```

Or edit `backend/main.py` line 16 and replace `"YOUR_GEMINI_API_KEY_HERE"` directly.

### 4. Start the Backend

```bash
cd backend
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

You should see:
```
INFO:     Uvicorn running on http://0.0.0.0:8000
```

### 5. Open the Frontend

Just open `frontend/index.html` in your browser. No build step needed.

---

## Scoring System

| Difficulty | Base Score | Time Bonus | Max Score |
|------------|-----------|------------|-----------|
| Easy       | 10 pts    | up to +5   | 15 pts    |
| Medium     | 25 pts    | up to +12  | 37 pts    |
| Hard       | 50 pts    | up to +25  | 75 pts    |

Time bonus formula: `bonus = base × 0.5 × (1 - time_taken / time_limit)`

---

## Project Structure

```
sl-code-arena/
├── backend/
│   ├── main.py          # FastAPI app
│   └── requirements.txt
├── frontend/
│   └── index.html       # Single-page frontend
└── README.md
```

---

## Production Notes

- **Code execution** runs in a subprocess with a 10-second timeout
- The leaderboard is **in-memory** — swap for a real database (SQLite, PostgreSQL) for persistence
- For deployment, add authentication and a proper code sandbox (e.g. Docker containers or AWS Lambda)
- CORS is open (`allow_origins=["*"]`) — restrict this in production

---

## Tech Stack

| Layer     | Tech                        |
|-----------|-----------------------------|
| Backend   | FastAPI + Uvicorn           |
| AI        | Google Gemini 1.5 Flash     |
| Frontend  | Vanilla HTML/CSS/JS         |
| Execution | Python subprocess sandbox   |
