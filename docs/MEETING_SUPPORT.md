# Day 13 — Meeting Support Guardrails

## Purpose
Day 13 expands AI employees into meeting assistants that help humans stay organized without representing the company.

## Meeting Modes (Frozen for V1)
1. **Before the meeting**
   - Review agenda and relevant knowledge
   - Suggest questions and talking points
   - Highlight potential risks or blockers
2. **During the meeting**
   - Capture structured notes from human input (typed, transcript upload, or Day 12 voice transcription)
   - Label sections and mark reported decisions without asserting authority
   - Track claims as "discussed" or "suggested", never confirmed facts
3. **After the meeting**
   - Summarize the discussion with clear caveats
   - Extract action items with optional owner suggestions
   - Draft follow-up notes or emails that stay in draft status until manually reviewed

No additional modes are allowed in Day 13.

## Strict Boundaries
- AI never joins meetings or speaks on behalf of the company.
- No automatic scheduling, sending messages, or making commitments.
- Follow-ups remain drafts until a human explicitly approves and sends them.
- All meeting interactions must be logged with user attribution and timestamps.
- Language must stay advisory: "It was discussed that…", "An action item was mentioned…".

## Data Model Requirements
Each meeting record stores:
- `id`
- `org_id`
- `employee_id` (assigned assistant)
- `title`
- `scheduled_for` (optional datetime)
- `participants` (text description or list encoded as JSON)
- `agenda`
- `raw_notes` / `transcript`
- `summary`
- `action_items` (structured list)
- Associated drafts via Day 10 draft records

## Logging Expectations
Every significant event must produce a log entry:
- Meeting created or updated
- Notes uploaded or edited (who and when)
- Summaries or action items generated
- Drafts produced, approved, or rejected

Logs must include the initiating user, timestamp, and a short payload describing the action.

## Day 13 Success Checklist
- Meeting preparation endpoint provides advisory guidance.
- Notes capture accepts typed text and transcripts and never fabricates decisions.
- Summaries and action items are generated with clear disclaimers.
- Follow-up drafts are created but never auto-sent.
- All actions are recorded for auditability.
- Human users remain in control of external communications.
