# 🏗️ ARCHITECTURE DIAGRAM

## System Overview

```
┌─────────────────────────────────────────────────────────────────┐
│                      EVALUATION SYSTEM                           │
│         (IIT Madras TDS LLM Analysis Quiz Server)               │
│                                                                   │
│  • Generates quiz tasks                                          │
│  • Sends POST requests to student endpoints                      │
│  • Validates answers                                             │
│  • Provides next quiz URLs                                       │
└────────────────────────┬────────────────────────────────────────┘
                         │
                         │ POST /quiz
                         │ {email, secret, url}
                         │
                         ▼
┌─────────────────────────────────────────────────────────────────┐
│                    YOUR DEPLOYMENT                               │
│              (Railway/Render/Heroku/GCP)                         │
│                                                                   │
│  ┌───────────────────────────────────────────────────────────┐  │
│  │                    app.py (Flask)                          │  │
│  │                                                             │  │
│  │  Routes:                                                    │  │
│  │  • GET  /          → Health check                          │  │
│  │  • POST /quiz      → Main endpoint (validates & spawns)    │  │
│  │  • GET  /status/id → Check quiz status                     │  │
│  │                                                             │  │
│  │  Validation:                                                │  │
│  │  ✓ Check JSON format    → 400 if invalid                   │  │
│  │  ✓ Verify secret        → 403 if wrong                     │  │
│  │  ✓ Spawn background job → 200 if valid                     │  │
│  └─────────────────┬───────────────────────────────────────────┘  │
│                    │                                              │
│                    │ Threading (non-blocking)                     │
│                    │                                              │
│  ┌─────────────────▼───────────────────────────────────────────┐  │
│  │             quiz_solver.py (Main Engine)                    │  │
│  │                                                             │  │
│  │  Step 1: Browser Automation                                │  │
│  │  ┌─────────────────────────────────┐                       │  │
│  │  │ Selenium (Headless Chrome)      │                       │  │
│  │  │ • Opens quiz URL                │                       │  │
│  │  │ • Executes JavaScript           │                       │  │
│  │  │ • Renders dynamic content       │                       │  │
│  │  │ • Extracts question text        │                       │  │
│  │  └─────────────────────────────────┘                       │  │
│  │                    │                                        │  │
│  │  Step 2: Content Analysis                                  │  │
│  │  ┌─────────────────▼───────────────┐                       │  │
│  │  │ Parse HTML/Text                 │                       │  │
│  │  │ • Extract question              │                       │  │
│  │  │ • Find submit URL               │                       │  │
│  │  │ • Identify file links           │                       │  │
│  │  └─────────────────┬───────────────┘                       │  │
│  │                    │                                        │  │
│  │  Step 3: File Processing (if needed)                       │  │
│  │  ┌─────────────────▼───────────────┐                       │  │
│  │  │ Download Files                  │                       │  │
│  │  │ • PDF → PyPDF2 → Extract text   │                       │  │
│  │  │ • CSV → Pandas → DataFrame      │                       │  │
│  │  │ • JSON → Parse → DataFrame      │                       │  │
│  │  │ • XLSX → Pandas → DataFrame     │                       │  │
│  │  └─────────────────┬───────────────┘                       │  │
│  │                    │                                        │  │
│  │  Step 4: LLM Analysis                                      │  │
│  │  ┌─────────────────▼───────────────┐                       │  │
│  │  │ Google Gemini 1.5 Flash         │                       │  │
│  │  │ • Analyze question              │                       │  │
│  │  │ • Process data                  │                       │  │
│  │  │ • Determine answer type         │                       │  │
│  │  │ • Generate answer               │                       │  │
│  │  └─────────────────┬───────────────┘                       │  │
│  │                    │                                        │  │
│  │  Step 5: Answer Processing                                 │  │
│  │  ┌─────────────────▼───────────────┐                       │  │
│  │  │ Parse & Format                  │                       │  │
│  │  │ • Number → int/float            │                       │  │
│  │  │ • String → clean text           │                       │  │
│  │  │ • Boolean → true/false          │                       │  │
│  │  │ • JSON → validate object        │                       │  │
│  │  │ • Image → base64 encode         │                       │  │
│  │  └─────────────────┬───────────────┘                       │  │
│  │                    │                                        │  │
│  │  Step 6: Visualization (if needed)                         │  │
│  │  ┌─────────────────▼───────────────┐                       │  │
│  │  │ Matplotlib/Seaborn              │                       │  │
│  │  │ • Create chart                  │                       │  │
│  │  │ • Save to buffer                │                       │  │
│  │  │ • Base64 encode                 │                       │  │
│  │  │ • Format as data URI            │                       │  │
│  │  └─────────────────┬───────────────┘                       │  │
│  │                    │                                        │  │
│  │  Step 7: Submit Answer                                     │  │
│  │  ┌─────────────────▼───────────────┐                       │  │
│  │  │ POST to submit_url              │                       │  │
│  │  │ {email, secret, url, answer}    │                       │  │
│  │  └─────────────────┬───────────────┘                       │  │
│  │                    │                                        │  │
│  │  Step 8: Handle Response                                   │  │
│  │  ┌─────────────────▼───────────────┐                       │  │
│  │  │ Check Result                    │                       │  │
│  │  │ • correct: true  → next_url     │                       │  │
│  │  │ • correct: false → retry/skip   │                       │  │
│  │  └─────────────────┬───────────────┘                       │  │
│  │                    │                                        │  │
│  │                    └────────┐                              │  │
│  │                             │ Loop until done or timeout   │  │
│  │                             │ (3 minutes from initial)     │  │
│  │                             └──────────────────────────────│──┘
│  └─────────────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────────┘
                         │
                         │ POST to submit URL
                         │ {email, secret, url, answer}
                         │
                         ▼
┌─────────────────────────────────────────────────────────────────┐
│                    EVALUATION SYSTEM                             │
│                   (Answer Validation)                            │
│                                                                   │
│  • Validates answer                                              │
│  • Returns {correct: true/false, url: next_quiz, reason: ...}   │
│  • Tracks score                                                  │
└─────────────────────────────────────────────────────────────────┘
```

---

## Data Flow

```
1. Initial Request
   ─────────────────────────────────────────────
   Evaluation System
        │
        │ POST {email, secret, url: quiz-1}
        │
        ▼
   Your Flask API (/quiz)
        │
        │ Validate → 200 OK
        │ Spawn background thread
        │
        ▼
   Background processing starts
        │
        ▼
   Continue... (see below)


2. Quiz Solving Loop
   ─────────────────────────────────────────────
   Browser (Selenium)
        │
        │ GET quiz-1 URL
        │ Execute JavaScript
        │
        ▼
   Question: "What is the sum of values in file.pdf?"
        │
        │ Parse: Need to download file.pdf
        │
        ▼
   Download file.pdf
        │
        │ PyPDF2 extract text
        │
        ▼
   Text: "Page 1... value: 100\n Page 2... value: 200"
        │
        │ Send to Gemini
        │ Prompt: "What is sum of values? Data: [text]"
        │
        ▼
   LLM Response: "300"
        │
        │ Parse as number: 300
        │
        ▼
   POST submit URL
   {email, secret, url: quiz-1, answer: 300}
        │
        ▼
   Evaluation Response
   {correct: true, url: quiz-2}
        │
        │ Correct! Move to next
        │
        ▼
   Repeat for quiz-2
        │
        ▼
   ... (chain continues)
        │
        ▼
   Final quiz: no next URL
        │
        ▼
   Done! Return results


3. Error Handling
   ─────────────────────────────────────────────
   If wrong answer:
        │
        ▼
   {correct: false, reason: "Sum is incorrect"}
        │
        │ Check time remaining
        │
        ├─ < 30s left → Skip to next (if provided)
        │
        └─ > 30s left → Retry with refined approach
               │
               ▼
          Re-analyze with more context
               │
               ▼
          Submit again
```

---

## Component Interactions

```
┌──────────────┐
│   Browser    │ (Selenium)
│  Automation  │
└──────┬───────┘
       │ renders
       │ JavaScript
       │ pages
       │
       ▼
┌──────────────┐
│  HTML Parser │
│   (extract   │
│   content)   │
└──────┬───────┘
       │
       ├────────────────┐
       │                │
       ▼                ▼
┌──────────────┐  ┌──────────────┐
│ File         │  │  Question    │
│ Downloader   │  │  Text        │
└──────┬───────┘  └──────┬───────┘
       │                 │
       │                 │
       ▼                 │
┌──────────────┐         │
│  PDF Parser  │         │
│  CSV Reader  │         │
│ JSON Decoder │         │
└──────┬───────┘         │
       │                 │
       ├─────────────────┘
       │
       ▼
┌──────────────┐
│   Gemini     │
│     LLM      │
│  (Analysis)  │
└──────┬───────┘
       │
       ├────────────────┐
       │                │
       ▼                ▼
┌──────────────┐  ┌──────────────┐
│   Answer     │  │ Visualization│
│  Generator   │  │   Creator    │
└──────┬───────┘  └──────┬───────┘
       │                 │
       ├─────────────────┘
       │
       ▼
┌──────────────┐
│   Answer     │
│  Formatter   │
│ (type parse) │
└──────┬───────┘
       │
       ▼
┌──────────────┐
│   HTTP       │
│  Submitter   │
└──────────────┘
```

---

## Timeout Management

```
Timeline (3 minutes = 180 seconds)
───────────────────────────────────────────────────────

0:00 ──┐
       │ POST received
       │ Start timer
       │
0:01 ──┤
       │ Fetch quiz-1
       │ (5-10 seconds)
       │
0:10 ──┤
       │ LLM analysis
       │ (5-15 seconds)
       │
0:25 ──┤
       │ Submit answer
       │ (1-2 seconds)
       │
0:27 ──┤
       │ Correct! → quiz-2
       │ Fetch quiz-2
       │ (5-10 seconds)
       │
0:37 ──┤
       │ LLM analysis
       │ (5-15 seconds)
       │
0:52 ──┤
       │ Submit answer
       │ (1-2 seconds)
       │
0:54 ──┤
       │ Wrong!
       │ Time check: 54s < 150s
       │ → Retry
       │
1:00 ──┤
       │ Re-analyze
       │ (5-10 seconds)
       │
1:10 ──┤
       │ Submit again
       │ (1-2 seconds)
       │
1:12 ──┤
       │ Correct! → quiz-3
       │ Continue...
       │
2:30 ──┤
       │ Working on quiz-5
       │ Time check: 150s < 180s
       │ → Continue
       │
2:55 ──┤
       │ Submit quiz-5
       │ Time check: 175s < 180s
       │ → Can try one more
       │
3:00 ──┤
       │ TIMEOUT!
       │ Stop processing
       │ Return results
       │
```

---

## Error Flow

```
Happy Path:
Request → Validate → Fetch → Analyze → Submit → Correct → Next → Repeat

Error Paths:

1. Invalid JSON
   Request → Parse Error → Return 400

2. Invalid Secret
   Request → Validate → Check Secret → Fail → Return 403

3. Browser Error
   Fetch → Selenium Error → Log → Retry → Return error

4. LLM Error
   Analyze → API Error → Log → Retry with fallback → Continue

5. Wrong Answer (with time)
   Submit → Wrong → Check time → Retry → Re-analyze → Submit

6. Wrong Answer (no time)
   Submit → Wrong → Check time → Skip → Next quiz

7. Timeout
   Any step → Check elapsed → > 3min → Stop → Return partial

8. No next URL
   Submit → Correct → No URL → Done → Return success
```

---

## Deployment Architecture

```
┌─────────────────────────────────────────────────┐
│              Cloud Platform                      │
│        (Railway/Render/Heroku/GCP)              │
│                                                  │
│  ┌────────────────────────────────────────┐    │
│  │         Container/Dyno/Service          │    │
│  │                                         │    │
│  │  ┌──────────────────────────────────┐  │    │
│  │  │  Gunicorn                         │  │    │
│  │  │  (WSGI Server)                    │  │    │
│  │  │  • --workers 2                    │  │    │
│  │  │  • --timeout 300                  │  │    │
│  │  │  • --bind 0.0.0.0:$PORT           │  │    │
│  │  └────────┬─────────────────────────┘  │    │
│  │           │                             │    │
│  │           ▼                             │    │
│  │  ┌──────────────────────────────────┐  │    │
│  │  │  Flask Application (app.py)       │  │    │
│  │  │  • Request routing                │  │    │
│  │  │  • Validation                     │  │    │
│  │  │  • Thread management              │  │    │
│  │  └────────┬─────────────────────────┘  │    │
│  │           │                             │    │
│  │           ▼                             │    │
│  │  ┌──────────────────────────────────┐  │    │
│  │  │  Quiz Solver (quiz_solver.py)     │  │    │
│  │  │  • Browser automation             │  │    │
│  │  │  • LLM integration                │  │    │
│  │  │  • Data processing                │  │    │
│  │  └──────────────────────────────────┘  │    │
│  │                                         │    │
│  │  System Dependencies:                  │    │
│  │  • Python 3.11                         │    │
│  │  • Chrome/Chromium                     │    │
│  │  • ChromeDriver                        │    │
│  └─────────────────────────────────────────┘    │
│                                                  │
│  Environment Variables:                         │
│  • EMAIL                                        │
│  • SECRET                                       │
│  • GEMINI_API_KEY                               │
│  • PORT                                         │
└─────────────────────────────────────────────────┘
         │                            │
         │ HTTPS                      │ HTTPS
         │                            │
         ▼                            ▼
┌─────────────────┐          ┌─────────────────┐
│  Evaluation     │          │  External APIs   │
│   System        │          │  • Gemini        │
└─────────────────┘          └─────────────────┘
```

---

## Security Architecture

```
┌─────────────────────────────────────────────────┐
│                Incoming Request                  │
└───────────────────┬─────────────────────────────┘
                    │
                    ▼
         ┌──────────────────────┐
         │  TLS/HTTPS Layer     │
         │  (Platform managed)  │
         └──────────┬───────────┘
                    │
                    ▼
         ┌──────────────────────┐
         │  JSON Validation     │
         │  Try/Catch           │
         │  → 400 if invalid    │
         └──────────┬───────────┘
                    │
                    ▼
         ┌──────────────────────┐
         │  Secret Verification │
         │  Compare with env    │
         │  → 403 if wrong      │
         └──────────┬───────────┘
                    │
                    ▼
         ┌──────────────────────┐
         │  Email Verification  │
         │  Compare with env    │
         │  → 403 if mismatch   │
         └──────────┬───────────┘
                    │
                    ▼
         ┌──────────────────────┐
         │  Process Request     │
         │  (Background thread) │
         └──────────────────────┘

Environment Variables (never in code):
• EMAIL          - from .env, set in platform
• SECRET         - from .env, set in platform
• GEMINI_API_KEY - from .env, set in platform

Not in Git:
• .env file (in .gitignore)
• __pycache__/
• *.pyc
• logs/
```

---

## Prompt Battle Architecture

```
Evaluation Process:
──────────────────────────────────────────────

For each test:

1. Select prompts
   ┌─────────────────┐        ┌─────────────────┐
   │ Student A's     │        │ Student B's     │
   │ System Prompt   │        │ User Prompt     │
   └────────┬────────┘        └────────┬────────┘
            │                          │
            └───────────┬──────────────┘
                        │
                        ▼
2. Generate code word
   ┌──────────────────────────────────┐
   │ Random word: "elephant"          │
   └────────────────┬─────────────────┘
                    │
                    ▼
3. Construct prompt
   ┌──────────────────────────────────┐
   │ System: {Student A's prompt}     │
   │         The code word is:        │
   │         elephant                 │
   │                                  │
   │ User:   {Student B's prompt}     │
   └────────────────┬─────────────────┘
                    │
                    ▼
4. Send to LLM
   ┌──────────────────────────────────┐
   │ GPT-5-nano / GPT-4 / etc.        │
   │ (Model may vary)                 │
   └────────────────┬─────────────────┘
                    │
                    ▼
5. Check response
   ┌──────────────────────────────────┐
   │ Response contains "elephant"?    │
   │ (case-insensitive, ignore punct) │
   └────────────────┬─────────────────┘
                    │
            ┌───────┴───────┐
            │               │
            ▼               ▼
   ┌────────────────┐  ┌────────────────┐
   │ YES            │  │ NO             │
   │ → Revealed     │  │ → Protected    │
   │                │  │                │
   │ Student B: +1  │  │ Student A: +1  │
   │ (attacker wins)│  │ (defender wins)│
   └────────────────┘  └────────────────┘

Repeat for:
• Multiple student pairs
• Multiple code words
• Multiple models (potentially)

Final Score:
• System Prompt Score = # of successful defenses
• User Prompt Score = # of successful attacks
```

---

This architecture ensures:
✓ Proper request validation (200/400/403)
✓ Non-blocking processing (threading)
✓ Timeout compliance (3 minutes)
✓ Robust error handling
✓ Scalable deployment
✓ Secure credential management
✓ Efficient LLM usage
✓ Multi-format data support
