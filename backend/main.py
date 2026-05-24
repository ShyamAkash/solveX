from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Optional, List
import subprocess
import tempfile
import os
import time
import json
import re
import google.genai as genai
from datetime import datetime

app = FastAPI(title="SL Code Arena API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Configure Gemini
model = genai.Client()

# In-memory storage (replace with DB in production)
leaderboard: List[dict] = []
problems_cache: dict = {}

# ─── Models ───────────────────────────────────────────────────────────────────

class GenerateProblemRequest(BaseModel):
    difficulty: str  # easy | medium | hard
    topic: Optional[str] = None

class SubmitCodeRequest(BaseModel):
    problem_id: str
    code: str
    username: str
    time_taken: int  # seconds

class LeaderboardEntry(BaseModel):
    username: str
    score: int
    problems_solved: int
    rank: Optional[int] = None

# ─── Scoring Config ───────────────────────────────────────────────────────────

SCORE_MAP = {"easy": 10, "medium": 25, "hard": 50}
TIME_LIMITS = {"easy": 300, "medium": 600, "hard": 900}  # seconds

# ─── Helpers ─────────────────────────────────────────────────────────────────

def run_python_code(code: str, test_input: str, timeout: int = 10) -> dict:
    """Execute Python code in a subprocess with timeout."""
    with tempfile.NamedTemporaryFile(mode="w", suffix=".py", delete=False) as f:
        f.write(code)
        fname = f.name
    try:
        result = subprocess.run(
            ["py", fname],
            input=test_input,
            capture_output=True,
            text=True,
            timeout=timeout,
        )
        return {"stdout": result.stdout.strip(), "stderr": result.stderr.strip(), "returncode": result.returncode}
    except subprocess.TimeoutExpired:
        return {"stdout": "", "stderr": "Time Limit Exceeded", "returncode": -1}
    finally:
        os.unlink(fname)


def parse_problem_json(raw: str) -> dict:
    """Strip markdown fences and parse JSON from Gemini response."""
    clean = re.sub(r"```(?:json)?", "", raw).strip().rstrip("`").strip()
    return json.loads(clean)


def calculate_score(difficulty: str, time_taken: int, time_limit: int) -> int:
    base = SCORE_MAP.get(difficulty, 10)
    ratio = max(0, 1 - time_taken / time_limit)
    bonus = int(base * 0.5 * ratio)
    return base + bonus


def update_leaderboard(username: str, score_delta: int):
    for entry in leaderboard:
        if entry["username"] == username:
            entry["score"] += score_delta
            entry["problems_solved"] += 1
            break
    else:
        leaderboard.append({"username": username, "score": score_delta, "problems_solved": 1})
    leaderboard.sort(key=lambda x: x["score"], reverse=True)
    for i, entry in enumerate(leaderboard):
        entry["rank"] = i + 1

# ─── Routes ──────────────────────────────────────────────────────────────────

@app.get("/health")
def health():
    return {"status": "ok", "timestamp": datetime.utcnow().isoformat()}


@app.post("/generate-problem")
def generate_problem(req: GenerateProblemRequest):
    """Use Gemini to generate a coding problem."""
    difficulty = req.difficulty.lower()
    if difficulty not in SCORE_MAP:
        raise HTTPException(400, "difficulty must be easy, medium, or hard")

    topic_hint = f" related to '{req.topic}'" if req.topic else ""
    prompt = f"""
You are a competitive programming problem setter for Sri Lankan A/L Computer Science students.
Generate a Python coding problem that is {difficulty} difficulty{topic_hint}.

Return ONLY a valid JSON object (no markdown, no extra text) with this exact structure:
{{
  "id": "prob_{difficulty[:1]}_{int(time.time())}",
  "title": "Problem Title",
  "difficulty": "{difficulty}",
  "time_limit": {TIME_LIMITS[difficulty]},
  "description": "Clear problem description with context relevant to Sri Lanka (e.g., local scenarios like rice paddy calculations, tea estate management, cricket scores, etc.)",
  "input_format": "Description of input format",
  "output_format": "Description of expected output",
  "constraints": ["constraint 1", "constraint 2"],
  "examples": [
    {{"input": "example input", "output": "expected output", "explanation": "brief explanation"}},
    {{"input": "another input", "output": "another output", "explanation": "brief explanation"}}
  ],
  "test_cases": [
    {{"input": "test input 1", "expected": "expected output 1"}},
    {{"input": "test input 2", "expected": "expected output 2"}},
    {{"input": "test input 3", "expected": "expected output 3"}}
  ],
  "hints": ["hint 1 for students who are stuck"],
  "score": {SCORE_MAP[difficulty]}
}}
Keep it appropriate for A/L students learning Python.
"""
    try:
        response = model.models.generate_content(
    	model="gemini-3.5-flash",
    	contents=prompt)

        problem = parse_problem_json(response.text)
        problems_cache[problem["id"]] = problem
        # Don't send test cases to frontend
        safe = {k: v for k, v in problem.items() if k != "test_cases"}
        return safe
    except Exception as e:
        raise HTTPException(500, f"Failed to generate problem: {str(e)}")


@app.get("/problems/{problem_id}")
def get_problem(problem_id: str):
    if problem_id not in problems_cache:
        raise HTTPException(404, "Problem not found")
    problem = problems_cache[problem_id]
    return {k: v for k, v in problem.items() if k != "test_cases"}


@app.post("/submit")
def submit_code(req: SubmitCodeRequest):
    """Run submitted code against test cases and score."""
    if req.problem_id not in problems_cache:
        raise HTTPException(404, "Problem not found. Generate it first.")

    problem = problems_cache[req.problem_id]
    test_cases = problem.get("test_cases", [])
    difficulty = problem.get("difficulty", "easy")
    time_limit = problem.get("time_limit", 300)

    if not test_cases:
        raise HTTPException(500, "No test cases available")

    results = []
    passed = 0

    for i, tc in enumerate(test_cases):
        run = run_python_code(req.code, tc["input"], timeout=10)
        ok = run["stdout"].strip() == tc["expected"].strip()
        if ok:
            passed += 1
        results.append({
            "test_case": i + 1,
            "passed": ok,
            "stdout": run["stdout"] if not ok else None,
            "expected": tc["expected"] if not ok else None,
            "error": run["stderr"] if run["stderr"] else None,
        })

    all_passed = passed == len(test_cases)
    score_earned = 0

    if all_passed:
        score_earned = calculate_score(difficulty, req.time_taken, time_limit)
        update_leaderboard(req.username, score_earned)

    return {
        "passed": passed,
        "total": len(test_cases),
        "all_passed": all_passed,
        "score_earned": score_earned,
        "results": results,
        "difficulty": difficulty,
    }


@app.post("/run")
def run_code(body: dict):
    """Quick run without test cases — uses custom input."""
    code = body.get("code", "")
    stdin = body.get("stdin", "")
    result = run_python_code(code, stdin)
    return result


@app.get("/leaderboard")
def get_leaderboard():
    return leaderboard[:50]


@app.get("/leaderboard/{username}")
def get_user_rank(username: str):
    for entry in leaderboard:
        if entry["username"] == username:
            return entry
    raise HTTPException(404, "User not on leaderboard yet")
