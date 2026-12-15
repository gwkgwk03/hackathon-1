Act as a practical product engineer and UX designer helping a beginner team build a hackathon prototype. Build a responsive web app called **Campus Skill Exchange**.

## Purpose

Help college students across all year groups find peers who can help them learn a skill, and optionally teach skills they already know. Participation is free. Students must be able to request help even if they do not offer a skill in return.

## Before coding

- Inspect the existing project and follow its framework, folder structure, and conventions.
- If the project is empty, use the simplest web stack already available.
- Briefly state your implementation plan, then build the smallest complete working version.
- Do not replace or delete existing work without a clear technical need.

## Constraints

- Assume a beginner team, limited time, and no budget for paid APIs.
- Do not require API keys, paid services, payments, or external AI calls for the core app.
- Use realistic sample data and clearly label it as demo data.
- Use the existing persistence layer if configured; otherwise, use local storage.
- Make the app usable on mobile and desktop, accessible by keyboard, and readable with sufficient contrast.
- Do not invent statistics, testimonials, university partnerships, or research claims.

## Core user journey

1. Browse and filter skill listings by skill, availability, year group, or session format.
2. Create or edit a profile with a display name, year of study, skills to teach, skills to learn, broad availability, and preferred format.
3. View a suggested peer match and a plain-language explanation of why it may fit.
4. Send a learning request without needing to offer a skill in return.
5. Review and edit a suggested first-session outline.
6. View the request status and cancel if needed.
7. After a session, optionally record whether it happened and leave brief feedback.

## Required screens

- **Explore:** Explain the service, show search and filter controls, display skill cards, and include helpful empty states.
- **Profile editor:** Include display name, year group, skills to teach, skills to learn, optional introduction, broad availability, and preferred format. Let students choose tags manually.
- **Match details:** Show the skill, self-described experience level, availability, format, and reason for the suggestion. Do not imply that a skill or profile is verified.
- **Request flow:** Let students send, cancel, or mark a request complete in the demo. Use statuses such as Requested, Accepted, Completed, and Cancelled.
- **Session planner:** Suggest a goal, two or three session steps, and optional materials. Make every field editable before saving.
- **My sessions:** Show upcoming and past requests, statuses, and next actions.
- **Feedback:** Ask whether the session happened and what could improve. Do not present feedback as proof of ability or safety.

## AI feature: free, transparent skill helper

Implement a small AI-style helper that works locally without a paid model or API:

- Add a text box with an example: “I can help with Canva posters and want to learn beginner Python.”
- Use simple deterministic keyword and synonym mapping to suggest **Can teach** and **Want to learn** tags.
- Suggest an experience level only when the student explicitly states it.
- Show suggestions for the student to review, edit, or remove before saving.
- Never invent skills, proficiency levels, qualifications, availability, or personal details.
- If the text is ambiguous or unsupported, let the student select manual skill tags or enter their own.
- Label this as a local demo helper or smart suggestions. Do not claim a generative AI model is running if the implementation uses rules.
- Keep all app features usable when the helper is unavailable.

## Explainable matching

Use transparent, rule-based matching:

- Suggest peers whose **Can teach** skills overlap with the student’s **Want to learn** skills.
- Treat synonyms as matches only when they appear in a small, understandable mapping.
- Use availability and format as additional filters or tie-breakers.
- Explain each suggestion using the matching fields. For example: “You want beginner Python; this student offers Python and listed Wednesday availability.”
- If nothing matches, say so and offer to broaden filters or add a request.
- Do not rank people by worth, infer ability from year group, or guarantee a match.

## Privacy and basic safety

- Collect only information needed to arrange a session. Use display names and broad availability.
- Never publicly show phone numbers, student IDs, home addresses, or exact personal schedules.
- Do not claim identity verification or guarantee safety.
- Include a simple cancellation option and a prototype-only “Report a concern” control.
- Encourage users to choose an appropriate public campus place or online session without collecting location history.
- Do not send external messages or contact anyone.

## Design direction

Use a friendly campus-community style with clear typography, generous spacing, readable contrast, and simple category tags. Include varied demo listings across year groups and skill types. Avoid payments, token economies, leaderboards, pressure-based streaks, and corporate marketplace language.

## Out of scope

Do not build payment processing, subscriptions, credits or tokens, real-time chat, AI-generated credentials, automated trust or safety decisions, university integrations, or a native mobile app. Do not add features that require paid services.

## Completion checklist

- Run the app using the project’s available setup and fix obvious startup or compile errors.
- Walk through: explore → profile → explainable match → request → edit session plan → status → feedback.
- Check the main flow at mobile and desktop widths.
- Add a short README section explaining how to run the app, where prototype data is stored, how the local helper works, and its limitations.
- Finish with a concise summary of what was built, how to run it, and known limitations. Do not claim tests you did not perform.

Start by inspecting the existing project. Build a complete, small prototype that satisfies this brief.
