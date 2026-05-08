# Voice Interaction Rules (Day 12)

Day 12 introduces voice as a user experience layer without changing what AI employees are allowed to do. Every safeguard from Days 1–11 still applies.

## Purpose

- Make conversations with AI employees feel natural and human.
- Support spoken input and audio output while keeping approvals, tool usage, and workflows unchanged.
- Provide better demos and lower friction without increasing risk.

## Scope

Voice may be used for:

- Asking questions or requesting explanations (Day 6 reasoning flows).
- Reviewing summaries or tool results (Day 7–8 outputs).
- Dictating drafts that still require human review (Day 10 drafting rules).
- Guiding workflows that already exist (Day 11 linear execution).

Voice may **not** be used for:

- Granting approvals or confirming risky actions.
- Making final decisions or commitments.
- Triggering hidden commands, background listeners, or wake words.
- Expanding tool access, privileges, or bypassing human review.

## Guardrails

- Voice is treated exactly like typed input; the same endpoints, validations, and pause states apply.
- All approvals remain click-based. Spoken "yes" or "approved" must be ignored.
- Every voice session is initiated manually by the user (press-to-talk). No ambient listening or auto-join features.
- Audio responses are generated only after the text response is available and use the same wording.
- Logs record transcripts, generated speech text, timestamps, and related task/workflow IDs for auditing.

## UI Requirements

The frontend must clearly indicate the AI employee's state:

- 🎤 Listening (collecting speech input)
- 🧠 Thinking (processing or awaiting LLM/tool results)
- ⏸ Waiting for approval (paused on human decision)
- 📄 Draft ready (draft content produced but unsent)

The UI must continue to surface Approve / Reject buttons for medium-risk actions.

## Implementation Notes

- Speech-to-text and text-to-speech services are wrappers around approved providers and respect organization API keys.
- Audio is offered as downloadable/playable blobs; no auto-play in shared channels.
- Voice requests map to existing conversation or task IDs so compliance teams can trace dialogues end-to-end.
- Logging covers errors as well as successful speech operations to simplify troubleshooting.

## Success Criteria

Day 12 is complete only when:

1. Voice input produces transcripts that flow through existing Day 6–11 logic.
2. Voice output matches text responses exactly and never escalates capability.
3. Approvals still require explicit clicks.
4. UI shows real-time state cues.
5. Voice interactions are logged for auditing.
6. No new permissions or backend shortcuts exist.
