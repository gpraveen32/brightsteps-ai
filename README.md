# BrightSteps AI

## 2. Project Overview

BrightSteps AI is an educational prototype that helps parents and caregivers
explore personalized learning and play activity ideas for autistic children.
It combines an optional animal-matching game with AI-generated suggestions
based on a small set of preferences selected in the app.

BrightSteps AI is a demonstration project, not a medical, therapy, or
clinical assessment application.

## 3. Problem Statement

Parents and caregivers may want activity ideas that reflect a child's
interests, communication preferences, sensory preferences, and preferred
activity length. Generic suggestions may not account for those preferences,
and caregivers need to review ideas before trying them.

## 4. Proposed Solution

The app provides a simple Streamlit dashboard to select preferences, request
three activity ideas from OpenAI, and give one of four feedback choices about
an activity. Feedback can be used to request another set of ideas. The app
also includes a separate, deterministic animal-matching game that does not
use AI.

Recommendations are suggestions only. A parent or caregiver must review
activities and supervise throughout.

## 5. Target Users

- Parents and caregivers exploring learning and play ideas.
- Students and reviewers evaluating an AI-assisted software prototype.

The app displays a fictional sample profile named Riley for demonstration.
Use fictional information in demonstrations and tests. The preferences form
can also be filled in by a user; do not enter a child's name or other
identifying information.

## 6. Key Features

1. **Parent Dashboard** — a central page for preferences, recommendations,
   feedback, and the learning area.
2. **Child Preferences Profile** — selects age (3–12), interests,
   communication preference, sensory preferences, activity goal, and
   preferred duration.
3. **OpenAI Personalized Activity Recommendations** — requests exactly three
   activity ideas using the saved preference choices.
4. **Interactive Animal Matching Game** — an optional local game with one
   target and three animal choices, gentle feedback, and start, next, restart,
   and exit controls.
5. **Parent Feedback** — associates one of four choices with a generated
   activity: “Enjoyed the activity,” “Neutral,” “Prefer another activity,” or
   “Needed a break.”
6. **Feedback-Guided AI Regeneration** — requests new activities using saved
   preferences and the selected activity title and feedback choice.
7. **Structured Output Validation** — validates preference inputs and the
   required fields and shape of AI-generated activities.
8. **Local Safety Guardrails** — checks generated text for selected hazards,
   forced participation, unsupported improvement claims, and unsafe
   supervision instructions. Rejected results are not displayed.
9. **Redacted Diagnostic Logging** — records short safety reason codes and
   field/activity details in the app's developer/server logs without logging
   the full AI response or child preferences.

## 7. Technology Stack

- Python
- Streamlit
- OpenAI API
- Pydantic
- Pytest
- GitHub Copilot for AI-assisted development

GitHub Copilot is a development tool; it is not called by the running app.

## 8. Application Architecture

```text
Parent or caregiver
        |
        v
Streamlit app (app.py)
  |                 |
  |                 +--> Animal matching game
  |                      Deterministic; local session state; no AI request
  |
  +--> Preferences and parent feedback
  |      Stored in Streamlit session state
  |
  +--> Activity recommendation service
          Validate preferences
          Send permitted request data to OpenAI
          Parse structured response with Pydantic
          Run local safety checks (fail closed on checker errors)
          Display accepted suggestions for parent review
```

The app does not use a database or authentication. Preference, game, feedback,
and generated-activity state is kept in the current Streamlit session.

## 9. How AI Is Used

When recommendations are requested, the service sends the validated preference
choices to OpenAI and asks for three structured activity recommendations.
When feedback-guided regeneration is requested, it also sends the selected
activity title and one predefined feedback choice. The response is parsed
against Pydantic models before the local safety checks run.

The prompt asks for optional activities, preference-aware communication and
sensory adaptations, varied activity formats, low-risk materials, and clear
adult-supervision guidance. These prompt instructions and local checks reduce
some risks; they do not prove that a suggestion is safe or appropriate.

The animal-matching game uses fixed local data and deterministic game logic.
It does not call OpenAI.

## 10. Installation Requirements

- Windows with PowerShell (the commands below use PowerShell syntax).
- Python 3.10 or newer.
- Internet access for installing packages and requesting OpenAI
  recommendations.
- An OpenAI API key and access to a model that supports Structured Outputs.
  The default model is `gpt-4o-mini`.

The dashboard and local game can be explored without an API key, but
recommendation generation requires one.

## 11. Setup Instructions

Open PowerShell and change to the project folder. Replace the example path
with the location where you saved this project:

```powershell
Set-Location "C:\path\to\brightsteps-ai"
```

Create and activate a virtual environment, then install the declared
dependencies:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

If PowerShell prevents virtual-environment activation, follow your
organization's approved PowerShell execution-policy guidance. Do not change
security settings just to run this project without understanding the impact.

## 12. Running the Application

Set the API key in the current PowerShell session. Replace the placeholder
locally; never paste a real key into source code, this README, or a commit:

```powershell
$env:OPENAI_API_KEY = "your-api-key"
```

Optionally select a model available to your OpenAI account:

```powershell
$env:OPENAI_MODEL = "gpt-4o-mini"
```

Start Streamlit from the project folder:

```powershell
streamlit run app.py
```

The API key is read from the environment variable and is not stored in the
project files. The `.gitignore` excludes local environment files and
credential files; still check carefully before sharing or committing files.

## 13. Example User Workflow

1. Open the Parent Dashboard.
2. Select preferences and choose at least one interest, then select **Save
   Preferences**.
3. Select **Generate Personalized Activities**. The app requests three
   recommendations, validates the response, and displays results that pass
   its checks.
4. Review the materials and instructions. Adapt or skip any suggestion that
   does not fit, and supervise the activity throughout.
5. In **Parent Feedback**, choose an activity and a feedback option, then
   select **Save Feedback**.
6. Select **Generate Activities Using Feedback** to request a new set.
7. In the Children's Learning Area, optionally start the Animal Matching
   Game. It can be exited at any time.

## 14. Testing and Evaluation

Run the automated test suite from the project folder:

```powershell
python -m pytest -q
```

The latest verified run completed with **78 tests passed**. The suite uses
mocked OpenAI responses; it does not make live OpenAI requests. That test
result covers the implemented software checks, not clinical safety or
therapeutic effectiveness. The latest run also showed a deprecation warning
from an installed test-plugin dependency.

## 15. Safety and Privacy

### Parent review and supervision

Every recommendation is an unapproved suggestion. A parent or caregiver must
review it for the child's situation and supervise throughout the activity.
Participation should remain optional. The app does not provide medical advice,
diagnosis, treatment, or therapy.

### Information sent to OpenAI

For regular recommendation generation, the app sends these saved preference
fields:

- Age
- Selected interests
- Communication preference
- Sensory preferences
- Activity goal
- Preferred activity duration

For feedback-guided generation, it additionally sends the selected activity
title and the selected predefined feedback option. Feedback comments are not
collected. The app asks users not to enter identifying information and does
not include a name or medical-information field in the preference request.
OpenAI is an external service; session-only app storage does not prevent
information from being sent to OpenAI when generation is requested.

The app keeps profile, game, generated-activity, and feedback state in the
current Streamlit session. It does not write those items to an application
database. The app does not implement user authentication.

### Safety checks and diagnostics

Local checks use keyword and phrase matching. They can reject safe wording
(false positives) or miss risks expressed in other wording (false negatives).
They are not a guarantee of safety. If the safety checker raises an error,
the recommendations remain blocked. Diagnostic logs contain short reason
codes and limited field/activity metadata; they are not a substitute for
reviewing the recommendation.

## 16. Known Limitations

- AI-generated recommendations can vary. A safe suggestion may be rejected
  intermittently because the local text checks do not understand language
  perfectly; the app may show its generic safety-rejection message.
- Keyword and phrase checks can have false positives and false negatives.
  They do not establish clinical safety or effectiveness.
- A parent or caregiver must inspect every suggestion, materials list, and
  instruction and supervise throughout. Passing the local checks is not
  approval for use.
- Preferences and feedback last only in the current Streamlit session; there
  is no database, sign-in, or cross-session profile storage.
- Recommendations require network access, a configured API key, and an
  available OpenAI model that supports the structured response format.
- The game uses a fixed set of animal rounds rather than personalized or
  AI-generated content.

## 17. Future Enhancements

These are ideas only; they are not implemented features:

- **Retrieval-Augmented Generation (RAG):** explore grounding suggestions in
  a reviewed, age-appropriate activity resource collection.
- **Advanced analytics:** explore privacy-conscious aggregate usage or
  evaluation reporting, with clear consent and data-governance decisions.
- Expand the activity and game content after further usability and safety
  review.

## 18. Springboard Concepts Demonstrated

- Integrating an external AI API into a Python application.
- Prompt design for personalization and output constraints.
- Structured response parsing and input validation with Pydantic.
- Safety checks, fail-closed error handling, and human review.
- Session-state management in a Streamlit application.
- Automated testing with mocked external services.
- Iterative AI-assisted development using GitHub Copilot.
- Communicating privacy boundaries and known limitations.

## Appendix: Project Files

- `app.py` — Streamlit dashboard and application flow.
- `activity_recommendation_service.py` — OpenAI request, prompt, response
  validation, safety checks, and redacted diagnostics.
- `activity_schemas.py` — Pydantic preference and recommendation models.
- `parent_feedback.py` — session-only feedback handling and UI.
- `animal_matching_game.py` — deterministic animal-matching game.
- `preference_validation.py` — preference form validation helper.
- `tests/` — automated tests for the application.
- `requirements.txt` — Python package requirements.
