"""Local deterministic skill tag helper and explainable rule-based peer matcher.

Uses transparent keyword and synonym rules—no external AI API or language model.
"""

import json
import re
from typing import Any


# Small, transparent synonym mapping used for both tag suggestions and matching
SKILL_SYNONYMS: dict[str, list[str]] = {
    "Python": ["python", "py", "python basics", "beginner python"],
    "Poster Design": ["canva", "canva posters", "poster design", "posters", "graphic design"],
    "Web Basics (HTML/CSS)": ["html", "css", "html/css", "web design", "web basics"],
    "Git & GitHub": ["git", "github", "version control"],
    "SQL & Databases": ["sql", "sqlite", "database", "databases"],
    "Excel & Spreadsheets": ["excel", "spreadsheets", "google sheets"],
    "Public Speaking": ["public speaking", "presentation", "presentations", "slides"],
    "Technical Writing": ["technical writing", "report writing", "documentation", "resume"],
    "Video Editing": ["video editing", "capcut", "premiere"],
    "C Programming": ["c programming", "c language", "c basics"],
    "Java Basics": ["java", "core java"],
    "Guitar Basics": ["guitar", "acoustic guitar", "chords"],
    "Photography": ["photography", "camera", "photo editing"],
    "Spoken English": ["spoken english", "english conversation", "english"],
}

SYNONYM_TO_CANONICAL: dict[str, str] = {}
for canonical, aliases in SKILL_SYNONYMS.items():
    SYNONYM_TO_CANONICAL[canonical.lower()] = canonical
    for alias in aliases:
        SYNONYM_TO_CANONICAL[alias.lower()] = canonical

EXPLICIT_LEVELS: list[tuple[str, str]] = [
    ("beginner", "Beginner (explicitly stated)"),
    ("basics", "Beginner / Basics (explicitly stated)"),
    ("from scratch", "Beginner (explicitly stated)"),
    ("intermediate", "Intermediate (explicitly stated)"),
    ("advanced", "Advanced (explicitly stated)"),
]

TEACH_CUES = ("can help with", "i know", "can teach", "teach", "good at", "offer")
LEARN_CUES = ("want to learn", "need help with", "looking to learn", "learning", "learn")


def normalize_tag(tag: str) -> str:
    """Map known lowercase synonyms to canonical labels, or preserve clean custom tag."""
    cleaned = tag.strip()
    if not cleaned:
        return ""
    return SYNONYM_TO_CANONICAL.get(cleaned.lower(), cleaned)


def parse_tag_list(raw: str) -> list[str]:
    """Split comma-separated tags into a deduplicated list."""
    seen: set[str] = set()
    out: list[str] = []
    for part in raw.split(","):
        cleaned = part.strip()
        if not cleaned:
            continue
        low = cleaned.lower()
        if low not in seen:
            seen.add(low)
            out.append(cleaned)
    return out


def parse_json_tags(raw_json: str | None) -> list[str]:
    """Safely decode a JSON list of skill tags."""
    if not raw_json:
        return []
    try:
        parsed = json.loads(raw_json)
        if isinstance(parsed, list):
            return [str(x).strip() for x in parsed if str(x).strip()]
    except (ValueError, TypeError):
        pass
    return []


def _extract_skills(clause: str) -> list[str]:
    """Match known skill keywords/synonyms in a text clause (longest phrase first)."""
    lowered = f" {clause.lower()} "
    matched: list[str] = []
    spans: list[tuple[int, int]] = []
    for term in sorted(SYNONYM_TO_CANONICAL.keys(), key=len, reverse=True):
        pattern = r"(?<![a-z0-9])" + re.escape(term) + r"(?![a-z0-9])"
        for m in re.finditer(pattern, lowered):
            s, e = m.span()
            if any(not (e <= cs or s >= ce) for cs, ce in spans):
                continue
            canonical = SYNONYM_TO_CANONICAL[term]
            if canonical not in matched:
                matched.append(canonical)
            spans.append((s, e))
    return matched


def suggest_skills_from_text(text: str) -> dict[str, Any]:
    """Deterministically suggest Can teach, Want to learn, and explicit level from free text.

    Never invents skills, levels, availability, or personal details.
    """
    raw = (text or "").strip()
    if not raw:
        return {
            "can_teach": [],
            "want_to_learn": [],
            "stated_levels": [],
            "recognized": False,
            "note": "Type a short description above, or choose tags manually below.",
        }

    clauses = [
        c.strip()
        for c in re.split(r"[.;\n]|(?:\band\b)|(?:\bbut\b)", raw, flags=re.I)
        if c.strip()
    ]

    can_teach: list[str] = []
    want_to_learn: list[str] = []
    ambiguous: list[str] = []

    for clause in clauses:
        low = clause.lower()
        found = _extract_skills(clause)
        if not found:
            continue
        has_teach = any(cue in low for cue in TEACH_CUES)
        has_learn = any(cue in low for cue in LEARN_CUES)

        if has_teach and not has_learn:
            for s in found:
                if s not in can_teach:
                    can_teach.append(s)
        elif has_learn and not has_teach:
            for s in found:
                if s not in want_to_learn:
                    want_to_learn.append(s)
        else:
            for s in found:
                if s not in ambiguous:
                    ambiguous.append(s)

    # Extract level ONLY if explicitly stated by the student
    low_full = raw.lower()
    stated_levels: list[str] = []
    for kw, label in EXPLICIT_LEVELS:
        if re.search(r"(?<![a-z0-9])" + re.escape(kw) + r"(?![a-z0-9])", low_full):
            if label not in stated_levels:
                stated_levels.append(label)

    recognized = bool(can_teach or want_to_learn or ambiguous)
    if not recognized:
        note = (
            "No built-in skill keywords matched that text. "
            "Pick from the suggested tags or type your own skills manually below."
        )
    elif ambiguous:
        note = "Some skills did not specify teach vs. learn—review and edit tags before saving."
        for s in ambiguous:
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
    peer_label: str = "this student",
) -> dict[str, Any]:
    """Explainable rule-based matching using skill overlap plus availability/format tie-breakers."""
    wants_map = {normalize_tag(w).lower(): w for w in learner_wants if w.strip()}
    teaches_map = {normalize_tag(t).lower(): t for t in peer_can_teach if t.strip()}

    overlap_keys = [k for k in wants_map if k in teaches_map]
    matched_skills = [teaches_map[k] for k in overlap_keys]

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

    if matched_skills:
        skill_str = ", ".join(matched_skills)
        parts = [f"You want {skill_str}; {peer_label} lists {skill_str} under Can teach"]
        if avail_match:
            parts.append(f"listed {peer_availability} availability")
        if format_match:
            parts.append(f"matches {peer_format} format")
        if len(parts) > 1:
            explanation = parts[0] + " and " + ", ".join(parts[1:]) + "."
        else:
            explanation = parts[0] + "."
    else:
        explanation = (
            f"No direct overlap with your Want to learn list yet—review {peer_label}'s Can teach skills or broaden filters."
        )

    tie_score = len(matched_skills) * 10 + (2 if avail_match else 0) + (1 if format_match else 0)

    return {
        "is_match": bool(matched_skills),
        "matched_skills": matched_skills,
        "availability_match": avail_match,
        "format_match": format_match,
        "tie_score": tie_score,
        "explanation": explanation,
    }


def default_session_plan(skill_name: str, preferred_format: str) -> dict[str, Any]:
    """Return an editable first-session outline."""
    topic = skill_name.strip() or "this topic"
    setting = (
        "Online (campus-approved video call)"
        if preferred_format == "Online"
        else "Public campus area (e.g., Central Library or Student Study Hall)"
    )
    return {
        "goal": f"Build a clear starting foundation in {topic} through one guided practice activity.",
        "steps": [
            f"10 min: Share your current starting point in {topic} and pick one realistic goal.",
            f"25 min: Work through a small hands-on example of {topic} together.",
            f"10 min: Review notes and choose one simple follow-up exercise to try independently.",
        ],
        "materials": "Notebook, pen, and laptop if applicable.",
        "meeting_setting": setting,
    }
