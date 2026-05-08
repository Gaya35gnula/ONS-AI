# Employee Knowledge

Employee knowledge is the information an AI employee can reference in the future. Each knowledge entry is additive, can be removed later, and never executes by itself.

## Knowledge Types

Day 5 locks the available types in V1:

- **document**: Source material such as PDF manuals or plain text guides.
- **guided_input**: Structured onboarding answers provided by a manager.
- **interview_summary**: Text captured from interviews or voice-to-text sessions.
- **template**: Starter material loaded from pre-approved templates.

## Core Principles

- Knowledge always belongs to one employee and one organization.
- Adding knowledge never triggers AI behavior. Employees do not act on stored knowledge on Day 5.
- Removing knowledge revokes access to that information once Day 6+ features allow retrieval.
- Storage is read-only for now. Employees cannot execute, summarize, or reason over knowledge yet.

Treat this as building the employee brain. Conscious access and reasoning arrive in Day 6 and beyond.
