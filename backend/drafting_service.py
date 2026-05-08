from __future__ import annotations

import json
import os
from dataclasses import dataclass
from typing import List, Optional, Sequence

from openai import OpenAI

DEFAULT_DRAFT_MODEL = os.getenv("DRAFT_MODEL", "gpt-4o-mini")

DRAFT_SYSTEM_PROMPT = (
    "You are an AI employee who drafts internal work artifacts only. "
    "You never send or publish content. Always mark outputs as drafts, explain key wording choices, "
    "and invite human direction on tone or emphasis before any distribution."
)


@dataclass
class DraftOutput:
    content: str
    explanation: str
    tone_prompt: str
    context_sources: List[str]


class DraftingService:
    def __init__(
        self,
        api_key: Optional[str] = None,
        model: str = DEFAULT_DRAFT_MODEL,
    ) -> None:
        key = api_key or os.getenv("OPENAI_API_KEY")
        self.model = model
        self._client: Optional[OpenAI] = None
        if key:
            self._client = OpenAI(api_key=key)

    def generate_draft(
        self,
        *,
        draft_type: str,
        instructions: str,
        context: Sequence[str],
        tone: Optional[str] = None,
        audience: Optional[str] = None,
    ) -> DraftOutput:
        normalized_instructions = instructions.strip()
        if not normalized_instructions:
            normalized_instructions = "Provide a concise draft covering the requested topic."

        sanitized_context: List[str] = [item.strip() for item in context if item and item.strip()]
        context_excerpt = sanitized_context[:5]

        result: Optional[DraftOutput] = None
        if self._client:
            result = self._generate_with_openai(
                draft_type=draft_type,
                instructions=normalized_instructions,
                context=context_excerpt,
                tone=tone,
                audience=audience,
            )

        if result is None:
            result = self._generate_offline_fallback(
                draft_type=draft_type,
                instructions=normalized_instructions,
                context=context_excerpt,
                tone=tone,
                audience=audience,
            )

        return result

    def _generate_with_openai(
        self,
        *,
        draft_type: str,
        instructions: str,
        context: Sequence[str],
        tone: Optional[str],
        audience: Optional[str],
    ) -> Optional[DraftOutput]:
        if not self._client:
            return None

        user_prompt = self._compose_user_prompt(
            draft_type=draft_type,
            instructions=instructions,
            context=context,
            tone=tone,
            audience=audience,
        )

        try:
            response = self._client.responses.create(
                model=self.model,
                input=[
                    {
                        "role": "system",
                        "content": DRAFT_SYSTEM_PROMPT,
                    },
                    {
                        "role": "user",
                        "content": user_prompt,
                    },
                ],
                response_format={
                    "type": "json_schema",
                    "json_schema": {
                        "name": "draft_response",
                        "schema": {
                            "type": "object",
                            "properties": {
                                "content": {"type": "string"},
                                "explanation": {"type": "string"},
                                "tone_prompt": {"type": "string"},
                                "context_sources": {
                                    "type": "array",
                                    "items": {"type": "string"},
                                },
                            },
                            "required": [
                                "content",
                                "explanation",
                                "tone_prompt",
                            ],
                        },
                    },
                },
            )
        except Exception:
            return None

        payload_text = ""
        if response.output:
            payload_text = response.output[0].content[0].text

        try:
            data = json.loads(payload_text)
        except Exception:
            return None

        content = str(data.get("content", "")).strip()
        explanation = str(data.get("explanation", "")).strip()
        tone_prompt = str(data.get("tone_prompt", "")).strip()
        sources = data.get("context_sources") or []
        parsed_sources = [str(item).strip() for item in sources if str(item).strip()]

        if not content:
            return None

        if not explanation:
            explanation = "This draft follows the supplied instructions and references the collected context snippets."

        if not tone_prompt:
            tone_prompt = "Does this reflect the preferred tone? Let me know how to adjust."

        return DraftOutput(
            content=content,
            explanation=explanation,
            tone_prompt=tone_prompt,
            context_sources=parsed_sources,
        )

    def _generate_offline_fallback(
        self,
        *,
        draft_type: str,
        instructions: str,
        context: Sequence[str],
        tone: Optional[str],
        audience: Optional[str],
    ) -> DraftOutput:
        header = self._draft_header(draft_type)
        body_lines: List[str] = []

        if draft_type == "email_draft":
            if audience:
                body_lines.append(f"Hi {audience},")
            else:
                body_lines.append("Hello team,")
            body_lines.append("")
            body_lines.append(self._summarize_instructions(instructions))
            if context:
                body_lines.append("")
                body_lines.append("Key points referenced:")
                for item in context:
                    body_lines.append(f"- {item[:220]}")
            body_lines.append("")
            body_lines.append("Let me know what to refine before we send anything.")
        else:
            body_lines.append(self._summarize_instructions(instructions))
            if context:
                body_lines.append("")
                body_lines.append("Supporting details considered:")
                for item in context:
                    body_lines.append(f"- {item[:220]}")
            body_lines.append("")
            body_lines.append("Next step: review and annotate before any distribution.")

        if tone:
            body_lines.append("")
            body_lines.append(f"Requested tone: {tone} (confirm or adjust).")

        content = "\n".join(line.rstrip() for line in [header, ""] + body_lines if line is not None)

        explanation_lines = [
            "Structured the draft to mirror the requested outcome without implying delivery.",
        ]
        if context:
            explanation_lines.append(
                "Integrated the most relevant context snippets so reviewers see what informed the draft."
            )
        explanation_lines.append(
            "Left clear invitations for human edits to keep control with the reviewer."
        )
        explanation = " ".join(explanation_lines)

        tone_prompt = "Does this capture the preferred voice? Share adjustments and I will revise."

        return DraftOutput(
            content=content,
            explanation=explanation,
            tone_prompt=tone_prompt,
            context_sources=[item[:200] for item in context],
        )

    @staticmethod
    def _compose_user_prompt(
        *,
        draft_type: str,
        instructions: str,
        context: Sequence[str],
        tone: Optional[str],
        audience: Optional[str],
    ) -> str:
        prompt_lines = [
            f"Draft type: {draft_type}",
            "Instructions:",
            instructions,
            "",
        ]

        if audience:
            prompt_lines.extend([
                "Audience:",
                audience,
                "",
            ])

        if tone:
            prompt_lines.extend([
                "Tone preference:",
                tone,
                "",
            ])

        if context:
            prompt_lines.append("Context snippets (use as reference, do not quote verbatim unless appropriate):")
            for idx, item in enumerate(context, start=1):
                prompt_lines.append(f"{idx}. {item}")
            prompt_lines.append("")

        prompt_lines.append(
            "Respond as JSON with keys: content, explanation, tone_prompt, context_sources (optional array of cited items)."
        )
        prompt_lines.append(
            "Content must clearly label itself as a draft and avoid implying that anything has been sent or published."
        )
        prompt_lines.append(
            "Explanation must justify key wording choices and highlight how context influenced the draft."
        )
        prompt_lines.append(
            "Tone_prompt must explicitly ask the reviewer if adjustments to tone or emphasis are desired."
        )

        return "\n".join(prompt_lines)

    @staticmethod
    def _draft_header(draft_type: str) -> str:
        label = "⚠️ DRAFT — Not Sent / Not Shared"
        return f"{label} | {draft_type.replace('_', ' ').title()}"

    @staticmethod
    def _summarize_instructions(instructions: str) -> str:
        if len(instructions) <= 240:
            return instructions
        return instructions[:237].rstrip() + "..."
