# Campus Skill Exchange (Hackathon Prototype)

A responsive, free peer-to-peer skill sharing web app where students across all year groups can ask for help learning a skill (without needing to offer a skill in return) and optionally share skills they already know.

---

## How to Run the App

### 1. Create and Activate a Virtual Environment

**Windows (PowerShell):**
```powershell
cd campus-skill-exchange
python -m venv .venv
.venv\Scripts\Activate.ps1
```

**macOS / Linux:**
```bash
cd campus-skill-exchange
python3 -m venv .venv
source .venv/bin/activate
```

### 2. Install Dependencies
```bash
pip install -r requirements.txt
```

### 3. Initialize & Seed Demo Data
```bash
python database/seed.py --reset
```

### 4. Start the Flask Server
```bash
python app.py
```
Open **http://127.0.0.1:5002** in your browser.

### 5. Run Automated Tests
```bash
python -m unittest discover -s tests -v
```

---

## Where Prototype Data Is Stored
- All profiles, learning requests, session outlines, feedback notes, and concern reports are stored locally in SQLite at `instance/skill_exchange.db`.
- Sample profiles are clearly marked **Demo Data**.
- Only display names, year groups, skill tags, and broad availability are stored—never phone numbers, student IDs, emails, or home addresses.

---

## How the Local Helper Works & Its Limitations
- **Local Demo Helper (`services/skill_helper.py`):** Uses deterministic keyword and synonym matching (e.g., `"canva posters"` -> `Poster Design`, `"python"` -> `Python`) plus directional phrases (`"can help with"` vs. `"want to learn"`). It does **not** run a generative AI model or call external APIs.
- **Explicit Level Only:** Proficiency labels like `Beginner` are suggested only when explicitly written by the student; nothing is inferred or invented.
- **Explainable Matching (`explain_peer_match`):** Overlaps `Want to learn` tags with peers' `Can teach` tags (including the explicit synonym table) and uses broad availability and format as tie-breakers, explaining each suggestion in plain language.
- **Limitations:** Unrecognized phrases fall back to manual tag selection/entry; profiles and feedback are self-described/reflective and are not verified by the platform or university; external messaging and real-time chat are intentionally out of scope.
