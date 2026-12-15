"""Local deterministic rule-based skill helper and explainable peer matcher.

This module uses transparent keyword rules and a small explicit synonym table.
It does NOT call any external AI API or generative language model.
"""

import json
import re
from typing import Any


# Small, transparent canonical skill keyword & synonym mapping
SKILL_SYNONYMS: dict[str, list[str]] = {
    "Python": ["python", "py", "python basics", "beginner python"],
    "Poster Design": ["canva", "canva posters", "poster design", "posters", "graphic design"],
    "Web Basics (HTML/CSS)": ["html", "css", "html/css", "web design", "web basics", "frontend"],
    "Git & GitHub": ["git", "github", "version control"],
    "SQL & Databases": ["sql", "sqlite", "database", "databases"],
    "Excel & Spreadsheets": ["excel", "spreadsheets", "google sheets"],
    "Public Speaking": ["public speaking", "presentation", "presentations", "slides"],
    "Technical Writing": ["technical writing", "documentation", "report writing", "resume"],
    "Video Editing": ["video editing", "premiere", "capcut", "davinci"],
    "C Programming": ["c programming", "c language", "c basics"],
    "Java Basics": ["java", "core java"],
    "Data Structures": ["dsa", "data structures", "algorithms"],
    "English Conversation": ["english", "spoken english", "english conversation"],
    "Photography": ["photography", "camera", "photo editing"],
}

# Build reverse lookup for matching synonyms cleanly
SYNONYM_TO_CANONICAL: dict[str, str] = {}
for canonical, aliases in SKILL_SYNONYMS.items():
    SYNONYM_TO_CANONICAL[canonical.lower()] = canonical
    for alias in aliases:
        SYNONYM_TO_CANONICAL[alias.lower()] = canonical

EXPLICIT_LEVEL_KEYWORDS: list[tuple[str, str]] = [
    ("beginner", "Beginner (explicitly stated)"),
    ("basics", "Beginner / Basics (explicitly stated)"),
    ("from scratch", "Beginner (explicitly stated)"),
    ("intermediate", "Intermediate (explicitly stated)"),
    ("advanced", "Advanced (explicitly stated)"),
]

TEACH_CUES = ("can help with", "i know", "can teach", "good at", "help others with", "teach")
LEARN_CUES = ("want to learn", "need help with", "looking to learn", "learning", "learn")


def normalize_tag(tag: str) -> str:
    """Map known lowercase synonyms to canonical labels, or preserve clean custom tag."""
    cleaned = tag.strip()
    if not cleaned:
        return ""
    return SYNONYM_TO_CANONICAL.get(cleaned.lower(), cleaned)


def parse_tag_list(raw: str) -> list[str]:
    """Split comma-separated tags into deduplicated clean tag list."""
    seen: set[str] = set()
    result: list[str] = []
    for part in raw.split(","):
        cleaned = part.strip()
        if not cleaned:
            continue
        key = cleaned.lower()
        if key not in seen:
            seen.add(key)
            result.append(cleaned)
    return result


def parse_json_tags(raw_json: str | None) -> list[str]:
    """Safely parse a JSON array of strings stored in SQLite."""
    if not raw_json:
        return []
    try:
        data = json.loads(raw_json)
        if isinstance(data, list):
            return [str(x).strip() for x in data if str(x).strip()]
    except (ValueError, TypeError):
        pass
    return []


def _extract_skills_from_clause(clause: str) -> list[str]:
    """Find known canonical skills appearing in a text clause using word-boundary matching."""
    lowered = f" {clause.lower()} "
    matched: list[str] = []
    # Match longest phrases first so 'canva posters' doesn't duplicate 'posters'
    sorted_terms = sorted(SYNONYM_TO_CANONICAL.keys(), key=len, reverse=True)
    consumed_spans: list[tuple[int, int]] = []

    for term in sorted_terms:
        pattern = r"(?<![a-z0-9])" + re.escape(term) + r"(?![a-z0-9])"
        for m in re.finditer(pattern, lowered):
            start, end = m.span()
            if any(not (end <= s or start >= e) for s, e in consumed_spans):
                continue
            canonical = SYNONYM_TO_CANONICAL[term]
            if canonical not in matched:
                matched.append(canonical)
            consumed_spans.append((start, end))
    return matched


def suggest_skills_from_text(text: str) -> dict[str, Any]:
    """Deterministically suggest Can teach, Want to learn, and explicit level from free text.

    Never invents skills, availability, or experience levels not present in the input.
    """
    raw = (text or "").strip()
    if not raw:
        return {
            "can_teach": [],
            "want_to_learn": [],
            "stated_levels": [],
            "recognized": False,
            "note": "Enter a short sentence above, or choose tags manually below.",
        }

    # Split sentence into clauses around 'and', 'but', ';', '.'
    clauses = [c.strip() for c in re.split(r"[.;\n]|(?:\band\b)|(?:\bbut\b)", raw, flags=re.I) if c.strip()]

    can_teach: list[str] = []
    want_to_learn: list[str] = []
    unassigned: list[str] = []

    for clause in clauses:
        lowered = clause.lower()
        skills = _extract_skills_from_clause(clause)
        if not skills:
            continue
        has_teach = any(cue in lowered for cue in TEACH_CUES)
        has_learn = any(cue in lowered for cue in LEARN_CUES)

        if has_teach and not has_learn:
            for s in skills:
                if s not in can_teach:
                    can_teach.append(s)
        elif has_learn and not has_teach:
            for s in skills:
                if s not in want_to_learn:
                    want_to_learn.append(s)
        else:
            for s in skills:
                if s not in unassigned:
                    unassigned.append(s)

    # Extract experience level ONLY when explicitly stated in the text
    lowered_full = raw.lower()
    stated_levels: list[str] = []
    for kw, label in EXPLICIT_LEVEL_KEYWORDS:
        if re.search(r"(?<![a-z0-9])" + re.escape(kw) + r"(?![a-z0-9])", lowered_full):
            if label not in stated_levels:
                stated_levels.append(label)

    recognized = bool(can_teach or want_to_learn or unassigned)
    if not recognized:
        note = (
            "No built-in skill keywords matched your sentence. "
            "You can still pick or type your own tags manually below."
        )
    elif unassigned:
        note = (
            "Some skills could fit either list. Review and edit the suggested tags before saving."
        )
        for s in unassigned:
            if s not in want_to_learn and s not in can_teach:
                want_to_learn.append(s)
    else:
        note = "Suggested locally using keyword rules. Review, edit, or remove tags before saving."

    return {
        "can_teach": can_teach,
        "want_to_learn": want_to_learn,
        "stated_levels": stated_levels,
        "recognized": recognized,
        "note": note,
    }


def explain_peer_match(
    learner_wants: list[str],
    learner_availability: str,
    learner_format: str,
    peer_can_teach: list[str],
    peer_availability: str,
    peer_format: str,
) -> dict[str, Any]:
    """Compute transparent, rule-based match overlap and plain-language explanation."""
    normalized_wants = {normalize_tag(w).lower(): w for w in learner_wants if w.strip()}
    normalized_teaches = {normalize_tag(t).lower(): t for t in peer_can_teach if t.strip()}

    overlapping_keys = [k for k in normalized_wants if k in normalized_teaches]
    matched_skills = [normalized_teaches[k] for k in overlapping_keys]

    avail_match = bool(
        learner_availability
        and peer_availability
        and (
            learner_availability.lower() == peer_availability.lower()
            or "flexible" in peer_availability.lower()
            or "flexible" in learner_availability.lower()
        )
    )
    format_match = bool(
        learner_format
        and peer_format
        and (
            learner_format.lower() == peer_format.lower()
            or "either" in peer_format.lower()
            or "either" in learner_format.lower()
        )
    )

    reasons: list[str] = []
    if matched_skills:
        skill_text = ", ".join(matched_skills)
        reasons.append(
            f"You listed {skill_text} under Want to learn, and this student lists {skill_text} under Can teach"
        )
    if avail_match:
        reasons.append(f"matches {peer_availability} availability")
    if format_match:
        reasons.append(f"supports your {peer_format} preference")

    if reasons:
        explanation = "; ".join(reasons) + "."
    else:
        explanation = (
            "No direct skill overlap with your Want to learn list yet—browse their listed skills or broaden filters."
        )

    score = len(matched_skills) * 10 + (2 if avail_match else 0) + (1 if format_match else 0)

    return {
        "is_match": bool(matched_skills),
        "matched_skills": matched_skills,
        "availability_match": avail_match,
        "format_match": format_match,
        "tie_breaker_score": score,
        "explanation": explanation,
    }


def suggest_default_session_plan(skill_name: str, format_pref: str) -> dict[str, Any]:
    """Provide an editable starting outline for a first peer learning session."""
    clean_skill = skill_name.strip() or "the selected topic"
    place = (
        "Online (campus-approved meeting link)"
        if format_pref == "Online"
        else "Public campus location (e.g., Central Library or Student Study Area)"
    )
    return {
        "goal": f"Get comfortable with the basics of {clean_skill} and complete one small hands-on exercise.",
        "steps": [
            f"10 min: Share what you already know about {clean_skill} and agree on one realistic focus for today.",
            f"25 min: Walk through one practical example of {clean_skill} together step by step.",
            f"10 min: Recap key takeaways and pick one small practice task to try afterward.",
        ],
        "materials": "Notebook, pen, and laptop/charger if needed.",
        "proposed_place": place,
    }
