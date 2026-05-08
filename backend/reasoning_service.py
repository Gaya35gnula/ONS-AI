from __future__ import annotations

import os
import json
import re
import ast
from pathlib import Path
from typing import Any, Dict, List, Optional

from groq import Groq
from openai import OpenAI

try:
    from dotenv import load_dotenv
except Exception:
    load_dotenv = None

if load_dotenv is not None:
    _HERE = Path(__file__).resolve().parent
    # Load common env file locations used by this project.
    load_dotenv(_HERE / ".env", override=True)
    load_dotenv(_HERE.parent / ".env", override=True)

READ_ONLY_PROMPT = (
    "You are an AI employee that may only explain, summarize, or suggest. "
    "You MUST NOT execute actions, use tools, or make commitments. If "
    "knowledge is insufficient, clearly state that more information is required."
)
DEFAULT_REASONING_MODEL = os.getenv("REASONING_MODEL", "gpt-4o-mini")
DEFAULT_GROQ_MODEL = os.getenv("GROQ_REASONING_MODEL", "llama-3.1-8b-instant")


class ReasoningService:
    def __init__(self, api_key: Optional[str] = None, model: str = DEFAULT_REASONING_MODEL) -> None:
        key = api_key or os.getenv("OPENAI_API_KEY")
        groq_key = (os.getenv("GROQ_API_KEY") or "").strip()
        configured_provider = (os.getenv("REASONING_PROVIDER") or "").strip().lower()
        if configured_provider == "ollama":
            configured_provider = "groq"
        default_provider = "groq"
        self.provider = configured_provider or default_provider
        if self.provider == "openai" and not key and groq_key:
            self.provider = "groq"
        if self.provider not in {"groq", "openai"}:
            self.provider = "groq"
        configured_model = (os.getenv("REASONING_MODEL") or "").strip()
        if configured_model:
            self.model = configured_model
        elif self.provider == "groq":
            self.model = DEFAULT_GROQ_MODEL
        else:
            self.model = model or DEFAULT_REASONING_MODEL

        self._client: Optional[OpenAI] = None
        if self.provider == "openai" and key:
            self._client = OpenAI(api_key=key)
        self._groq_client: Optional[Groq] = None
        if self.provider == "groq" and groq_key:
            self._groq_client = Groq(api_key=groq_key)

    def generate_response(self, question: str, context_chunks: List[str]) -> str:
        question = question.strip()
        if not question:
            return "I need more information or confirmation before proceeding."

        if not context_chunks:
            return "I need more information or confirmation before proceeding."

        if not self._client and not self._groq_client:
            # Offline fallback: provide a deterministic summary from provided context.
            summary_lines = ["Based on the available knowledge:"]
            for index, chunk in enumerate(context_chunks[:3], start=1):
                summary_lines.append(f"{index}. {chunk[:300]}...")
            summary_lines.append(
                "Note: This is a draft summary generated without external reasoning capabilities."
            )
            return "\n".join(summary_lines)

        joined_context = "\n\n".join(context_chunks)
        output = self._chat_complete(
            system_prompt=READ_ONLY_PROMPT,
            user_prompt=(
                "Context:\n" + joined_context + "\n\n"
                "Question:\n" + question + "\n\n"
                "Remember: respond with explanations or summaries only."
            ),
        )
        output = output.strip()
        if not output:
            return "I need more information or confirmation before proceeding."
        lowered = output.lower()
        if any(token in lowered for token in ["i will", "i can schedule", "i'll contact", "executing", "running", "approved"]):
            return "I need more information or confirmation before proceeding."
        return output

    def generate_employee_response(
        self,
        *,
        employee_name: str,
        role: str,
        instructions: str,
        command: str,
        retrieved_context: List[Dict[str, Any]],
    ) -> str:
        cleaned_command = (command or "").strip()
        if not cleaned_command:
            return "I need a clear task request before I can proceed."

        sources: List[str] = []
        for index, item in enumerate(retrieved_context or [], start=1):
            title = (str(item.get("title") or "Knowledge Source")).strip() or "Knowledge Source"
            page_number = item.get("page_number")
            page_suffix = f" (page {page_number})" if page_number else ""
            text = (str(item.get("text") or "")).strip()
            if not text:
                continue
            sources.append(f"[Source {index}] {title}{page_suffix}\n{text}")

        context_block = "\n\n".join(sources) if sources else "No retrieved knowledge context available."

        if not self._client and not self._groq_client:
            if not sources:
                return (
                    f"Draft response for {employee_name} ({role}): {cleaned_command}. "
                    "No indexed company knowledge was found for this task."
                )
            preview = "\n\n".join(sources[:3])
            return (
                f"Draft response for {employee_name} ({role}):\n"
                f"Task: {cleaned_command}\n\n"
                f"Grounding:\n{preview}\n\n"
                "Use citations in final output as [Source n]."
            )

        instruction_text = (instructions or "").strip() or "Follow user instructions, remain grounded in company knowledge, and cite sources."
        output = self._chat_complete(
            system_prompt=(
                "You are an enterprise AI employee. "
                f"Name: {employee_name}. "
                f"Role: {role}. "
                f"Instructions: {instruction_text}. "
                "Ground all company-data claims in retrieved context and cite evidence as [Source n]. "
                "If context is insufficient, state uncertainty clearly."
            ),
            user_prompt=(
                f"Task:\n{cleaned_command}\n\n"
                f"Retrieved company knowledge:\n{context_block}"
            ),
        ).strip()
        if not output:
            return "I need more information before I can provide a reliable answer."
        if sources and "[Source" not in output:
            output = output + "\n\nSources: " + ", ".join(f"[Source {i}]" for i in range(1, len(sources) + 1))
        return output

    def decide_tool_action(
        self,
        *,
        user_input: str,
        available_tools: List[Dict[str, Any]],
    ) -> Dict[str, Any]:
        cleaned_input = (user_input or "").strip()
        if not cleaned_input:
            raise ValueError("user_input is required")
        if not available_tools:
            raise ValueError("available_tools is required")

        output = self._chat_complete(
            system_prompt=(
                "You are a tool routing engine for an enterprise AI employee. "
                "You must choose exactly one tool and one action from the provided options. "
                "Return only valid JSON with this exact shape: "
                '{"tool":"<tool_key>","action":"<action_name>","params":{...}}. '
                "Do not return markdown or prose. Do not invent tools or actions."
            ),
            user_prompt=(
                "User request:\n"
                f"{cleaned_input}\n\n"
                "Available tools/actions (JSON):\n"
                f"{json.dumps(available_tools, ensure_ascii=False)}"
            ),
        ).strip()
        if not output:
            raise ValueError("LLM returned an empty decision")

        parsed = self._extract_json_object(output)
        if not isinstance(parsed, dict):
            raise ValueError("LLM decision must be a JSON object")

        tool = str(parsed.get("tool") or "").strip()
        action = str(parsed.get("action") or "").strip()
        params = parsed.get("params")

        if not tool:
            raise ValueError("LLM decision missing 'tool'")
        if not action:
            raise ValueError("LLM decision missing 'action'")
        if not isinstance(params, dict):
            raise ValueError("LLM decision 'params' must be an object")

        return {
            "tool": tool,
            "action": action,
            "params": params,
        }

    def decide_tool_plan(
        self,
        *,
        user_input: str,
        available_tools: List[Dict[str, Any]],
        max_steps: int = 6,
    ) -> List[Dict[str, Any]]:
        cleaned_input = (user_input or "").strip()
        if not cleaned_input:
            raise ValueError("user_input is required")
        if not available_tools:
            raise ValueError("available_tools is required")

        effective_max_steps = max(1, min(int(max_steps or 1), 10))

        output = self._chat_complete(
            system_prompt=(
                "You are a tool workflow planner for an enterprise AI employee. "
                "Create a minimal, ordered multi-step plan using ONLY provided tools/actions. "
                "Return valid JSON only, with this exact shape: "
                '{"steps":[{"tool":"<tool_key>","action":"<action_name>","params":{...}}]}. '
                "Each step params must be a JSON object. "
                "If later steps need prior outputs, use template references like "
                    "{{steps[0].summary}} or {{steps[0].result.some_field}} in string values. "
                "Do not include markdown or prose."
            ),
            user_prompt=(
                "User request:\n"
                f"{cleaned_input}\n\n"
                f"Maximum steps: {effective_max_steps}\n\n"
                "Available tools/actions (JSON):\n"
                f"{json.dumps(available_tools, ensure_ascii=False)}"
            ),
        ).strip()
        if not output:
            raise ValueError("LLM returned an empty plan")

        try:
            parsed = self._extract_json_object(output)
        except ValueError as parse_err:
            # Log the raw LLM output for debugging
            raise ValueError(
                f"Failed to parse LLM plan response: {str(parse_err)}. "
                f"Raw LLM output: {output[:500]}"
            )
        
        raw_steps = parsed.get("steps") if isinstance(parsed, dict) else None
        if not isinstance(raw_steps, list):
            raise ValueError(
                f"LLM plan must contain a 'steps' array. Got: {type(raw_steps).__name__}. "
                f"Parsed response: {json.dumps(parsed)[:300]}"
            )
        if not raw_steps:
            raise ValueError(
                f"LLM plan contains no steps. Parsed response: {json.dumps(parsed)[:300]}"
            )

        steps: List[Dict[str, Any]] = []
        for index, item in enumerate(raw_steps[:effective_max_steps], start=1):
            if not isinstance(item, dict):
                raise ValueError(f"LLM plan step {index} must be an object")
            tool = str(item.get("tool") or "").strip()
            action = str(item.get("action") or "").strip()
            params = item.get("params")
            if not tool:
                raise ValueError(f"LLM plan step {index} missing 'tool'")
            if not action:
                raise ValueError(f"LLM plan step {index} missing 'action'")
            if params is None:
                params = {}
            elif not isinstance(params, dict):
                if isinstance(params, str):
                    candidate = params.strip()
                    if candidate.startswith("{") and candidate.endswith("}"):
                        try:
                            parsed_params = json.loads(candidate)
                            params = parsed_params if isinstance(parsed_params, dict) else {}
                        except Exception:
                            params = {}
                    else:
                        params = {}
                else:
                    params = {}
            steps.append(
                {
                    "tool": tool,
                    "action": action,
                    "params": params,
                }
            )

        return steps

    def decide_next_action(
        self,
        *,
        context: List[Dict[str, Any]],
        input_text: str,
        max_steps: int = 6,
    ) -> Dict[str, Any]:
        cleaned_input = (input_text or "").strip()
        if not cleaned_input:
            raise ValueError("input_text is required")

        effective_max_steps = max(1, min(int(max_steps or 1), 10))
        output = self._chat_complete(
            system_prompt=(
                "You are an autonomous AI employee decision engine. "
                "Given memory context and a request, decide what to do next. "
                "Return valid JSON only with shape: "
                '{"objective":"...","rationale":"...","steps":[{"tool":"<tool_key>","action":"<action_name>","params":{...}}]}. '
                "Steps must be executable in order. Use template references where useful, "
                "for example {{steps[0].summary}} or {{steps[0].result.some_field}}."
            ),
            user_prompt=(
                "Recent memory context (JSON):\n"
                f"{json.dumps(context or [], ensure_ascii=False)}\n\n"
                "User request:\n"
                f"{cleaned_input}\n\n"
                f"Maximum steps: {effective_max_steps}"
            ),
        ).strip()
        if not output:
            raise ValueError("LLM returned an empty next-action decision")

        parsed = self._extract_json_object(output)
        if not isinstance(parsed, dict):
            raise ValueError("LLM next-action decision must be a JSON object")

        objective = str(parsed.get("objective") or cleaned_input).strip() or cleaned_input
        rationale = str(parsed.get("rationale") or "").strip()
        raw_steps = parsed.get("steps")
        if not isinstance(raw_steps, list):
            raw_steps = []

        steps: List[Dict[str, Any]] = []
        for index, item in enumerate(raw_steps[:effective_max_steps], start=1):
            if not isinstance(item, dict):
                raise ValueError(f"LLM next-action step {index} must be an object")
            tool = str(item.get("tool") or "").strip()
            action = str(item.get("action") or "").strip()
            params = item.get("params")
            if not tool:
                raise ValueError(f"LLM next-action step {index} missing 'tool'")
            if not action:
                raise ValueError(f"LLM next-action step {index} missing 'action'")
            if params is None:
                params = {}
            elif not isinstance(params, dict):
                raise ValueError(f"LLM next-action step {index} params must be an object")
            steps.append({"tool": tool, "action": action, "params": params})

        return {
            "objective": objective,
            "rationale": rationale,
            "steps": steps,
        }

    def decide_multi_agent_delegation(
        self,
        *,
        user_input: str,
        employees: List[Dict[str, Any]],
        max_agents: int = 4,
    ) -> List[Dict[str, Any]]:
        cleaned_input = (user_input or "").strip()
        if not cleaned_input:
            raise ValueError("user_input is required")
        if not employees:
            return []

        effective_max_agents = max(1, min(int(max_agents or 1), 10))
        output = self._chat_complete(
            system_prompt=(
                "You are a workforce delegation engine. "
                "Choose role-based delegation assignments from provided employees. "
                "Return valid JSON only with shape: "
                '{"assignments":[{"employee_id":"<uuid>","role":"<role>","objective":"<task objective>","priority":"low|medium|high"}]}. '
                "Do not invent employee_id values."
            ),
            user_prompt=(
                "User request:\n"
                f"{cleaned_input}\n\n"
                f"Maximum delegates: {effective_max_agents}\n\n"
                "Available employees (JSON):\n"
                f"{json.dumps(employees, ensure_ascii=False)}"
            ),
        ).strip()

        if not output:
            return []
        parsed = self._extract_json_object(output)
        raw_assignments = parsed.get("assignments") if isinstance(parsed, dict) else None
        if not isinstance(raw_assignments, list):
            return []

        allowed_ids = {str(row.get("employee_id") or "").strip() for row in employees}
        assignments: List[Dict[str, Any]] = []
        for row in raw_assignments[:effective_max_agents]:
            if not isinstance(row, dict):
                continue
            employee_id = str(row.get("employee_id") or "").strip()
            if not employee_id or employee_id not in allowed_ids:
                continue
            assignments.append(
                {
                    "employee_id": employee_id,
                    "role": str(row.get("role") or "").strip(),
                    "objective": str(row.get("objective") or cleaned_input).strip() or cleaned_input,
                    "priority": str(row.get("priority") or "medium").strip().lower() or "medium",
                }
            )
        return assignments

    @staticmethod
    def _extract_json_object(raw: str) -> Dict[str, Any]:
        text = (raw or "").strip()
        if text.startswith("```"):
            text = re.sub(r"^```(?:json)?\s*", "", text)
            text = re.sub(r"\s*```$", "", text)

        try:
            parsed = json.loads(text)
            if isinstance(parsed, dict):
                return parsed
        except Exception:
            pass

        match = re.search(r"\{[\s\S]*\}", text)
        if not match:
            raise ValueError("No JSON object found in LLM response")

        candidate = match.group(0)
        
        # Fix template placeholders to be valid JSON strings
        candidate = re.sub(r'(:\s*)(\{\{\s*[^{}]+\s*\}\})', r'\1"\2"', candidate)
        
        # Try JSON first
        try:
            parsed = json.loads(candidate)
            if isinstance(parsed, dict):
                return parsed
        except json.JSONDecodeError as json_err:
            # Try ast.literal_eval as last resort, but wrap in try-except
            try:
                parsed = ast.literal_eval(candidate)
                if isinstance(parsed, dict):
                    return parsed
            except (SyntaxError, ValueError) as ast_err:
                # Both parsing methods failed - provide detailed error
                raise ValueError(
                    f"Failed to parse LLM response as JSON or Python literal. "
                    f"JSON error: {str(json_err)}. AST error: {str(ast_err)}. "
                    f"Response snippet: {candidate[:200]}"
                )
        
        raise ValueError("Parsed result is not a dictionary")

    def _chat_complete(self, *, system_prompt: str, user_prompt: str) -> str:
        # Respect the configured provider first
        if self.provider == "openai" and self._client:
            response = self._client.responses.create(
                model=self.model,
                input=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
            )
            return self._extract_output_text(response)

        if self.provider == "groq" and self._groq_client:
            return self._chat_complete_groq(system_prompt=system_prompt, user_prompt=user_prompt)

        # Fallback: try whichever client is available
        if self._client:
            response = self._client.responses.create(
                model=self.model,
                input=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
            )
            return self._extract_output_text(response)

        if self._groq_client:
            return self._chat_complete_groq(system_prompt=system_prompt, user_prompt=user_prompt)

        raise RuntimeError("No LLM API key configured (set OPENAI_API_KEY or GROQ_API_KEY)")

    def _chat_complete_groq(self, *, system_prompt: str, user_prompt: str) -> str:
        if not self._groq_client:
            raise RuntimeError("GROQ_API_KEY is required for Groq reasoning provider")

        response = self._groq_client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            temperature=0.3,
        )

        content = response.choices[0].message.content if response.choices else None
        if isinstance(content, str) and content.strip():
            return content
        raise RuntimeError("Groq returned an empty response")

    @staticmethod
    def _extract_output_text(response: Any) -> str:
        output_text = getattr(response, "output_text", None)
        if isinstance(output_text, str) and output_text.strip():
            return output_text

        output = getattr(response, "output", None) or []
        for item in output:
            content = getattr(item, "content", None) or []
            for block in content:
                text_value = getattr(block, "text", None)
                if isinstance(text_value, str) and text_value.strip():
                    return text_value
        return ""