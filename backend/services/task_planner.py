"""
🧠 TASK PLANNER SERVICE
Breaks complex user requests into ordered multi-step execution plans

This is what makes AI autonomous - it can plan and execute entire workflows.
"""
from __future__ import annotations

import json
import os
from typing import Any, Dict, List, Optional

import httpx


# 🔥 PLANNER PROMPT - Generates multi-step execution plans
PLANNER_PROMPT = """You are an AI operations planner. Break complex tasks into ordered steps.

⚠️ YOU MUST RETURN JSON ONLY ⚠️

USER REQUEST:
{query}

AVAILABLE TOOLS:
{tools_json}

KNOWN ENTITIES (from previous actions):
{entities}

CONVERSATION HISTORY:
{history}

RULES:
1. Break the task into clear, ordered steps
2. Each step should use ONE tool
3. Steps should build on each other (e.g., create → assign → notify)
4. Use entity references (e.g., if last_issue exists, use it)
5. Maximum {max_steps} steps allowed
6. Each step must have: tool, params, description
7. Only use tools from the available list above
8. If task is simple (1-2 steps), it's NOT multi-step - return empty steps
9. Params can reference previous steps using {{step_N.output_field}}

WHEN TO USE MULTI-STEP:
- "Handle customer complaint" ✅ (create ticket → assign → notify)
- "Process bug report" ✅ (create issue → add to sprint → notify team)
- "Set up new project" ✅ (create space → create pages → invite team)
- "Create a Jira issue" ❌ (single action - NOT multi-step)
- "Send a Slack message" ❌ (single action - NOT multi-step)

OUTPUT FORMAT (JSON ONLY):
{{
  "is_multi_step": true or false,
  "reasoning": "brief explanation",
  "steps": [
    {{
      "tool": "jira.create_issue",
      "params": {{"project": "PROJ", "summary": "Bug report"}},
      "description": "Create Jira issue for the bug"
    }},
    {{
      "tool": "jira.assign_issue",
      "params": {{"issue_key": "{{step_0.issue_key}}", "assignee": "john@example.com"}},
      "description": "Assign issue to engineer"
    }},
    {{
      "tool": "slack.send_message",
      "params": {{"channel": "engineering", "text": "New bug: {{step_0.issue_key}}"}},
      "description": "Notify team on Slack"
    }}
  ]
}}

RESPOND WITH VALID JSON ONLY:"""


class TaskPlannerService:
    """
    🧠 Task Planner Service
    
    Uses LLM to intelligently break complex tasks into executable steps.
    """
    
    def __init__(self):
        self.openai_api_key = os.getenv("OPENAI_API_KEY", "")
        self.openai_base_url = os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1")
        self.model = os.getenv("LLM_PLANNER_MODEL", "gpt-4o-mini")
        self.max_steps = int(os.getenv("MAX_PLAN_STEPS", "5"))
    
    def is_complex_task(self, query: str) -> bool:
        """
        🔍 Detect if a query requires multi-step execution.
        
        Args:
            query: User's natural language query
            
        Returns:
            True if task is complex enough for multi-step planning
        """
        # Keywords that indicate multi-step workflows
        complex_keywords = [
            "handle", "process", "complete", "workflow",
            "end-to-end", "setup", "onboard", "configure",
            "resolve", "deal with", "take care of",
            "manage", "coordinate", "organize"
        ]
        
        query_lower = query.lower()
        return any(keyword in query_lower for keyword in complex_keywords)
    
    def generate_plan(
        self,
        query: str,
        available_tools: List[Dict[str, Any]],
        entities: Optional[Dict[str, Any]] = None,
        conversation_history: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        🚀 Generate multi-step execution plan for complex task.
        
        Args:
            query: User's natural language query
            available_tools: List of tools available to use
            entities: Known entities from conversation (e.g., {"last_issue": "PROJ-123"})
            conversation_history: Formatted conversation history
            
        Returns:
            {
                "is_multi_step": true,
                "reasoning": "Task requires multiple coordinated actions",
                "steps": [
                    {"tool": "jira.create_issue", "params": {...}, "description": "..."},
                    {"tool": "slack.send_message", "params": {...}, "description": "..."}
                ]
            }
        """
        if not self.openai_api_key:
            return {
                "is_multi_step": False,
                "reasoning": "OpenAI API key not configured",
                "steps": []
            }
        
        # Format entities
        entities_str = "No known entities."
        if entities:
            entities_str = "\n".join([f"- {k}: {v}" for k, v in entities.items()])
        
        # Build prompt
        prompt = PLANNER_PROMPT.format(
            query=query,
            tools_json=json.dumps(available_tools, indent=2),
            entities=entities_str,
            history=conversation_history or "No previous conversation.",
            max_steps=self.max_steps,
        )
        
        # Call LLM
        try:
            plan = self._call_llm(prompt)
            
            # Validate plan
            if not isinstance(plan, dict):
                return self._fallback_plan("Invalid plan format")
            
            # Safety check: max steps
            steps = plan.get("steps", [])
            if len(steps) > self.max_steps:
                return {
                    "is_multi_step": False,
                    "reasoning": f"Task too complex (>{self.max_steps} steps). Please simplify.",
                    "steps": []
                }
            
            # Validate each step has required fields
            for step in steps:
                if not all(k in step for k in ["tool", "params", "description"]):
                    return self._fallback_plan("Step missing required fields")
            
            return plan
            
        except Exception as e:
            return self._fallback_plan(f"Planning failed: {str(e)}")
    
    def _call_llm(self, prompt: str) -> Dict[str, Any]:
        """
        Call OpenAI API to generate plan.
        
        Args:
            prompt: Formatted planner prompt
            
        Returns:
            Parsed JSON plan
        """
        headers = {
            "Authorization": f"Bearer {self.openai_api_key}",
            "Content-Type": "application/json",
        }
        
        payload = {
            "model": self.model,
            "messages": [
                {
                    "role": "system",
                    "content": "You are an expert task planner. Return only valid JSON."
                },
                {
                    "role": "user",
                    "content": prompt
                }
            ],
            "temperature": 0.3,  # Lower temp for more consistent planning
            "max_tokens": 1500,
        }
        
        with httpx.Client(timeout=30.0) as client:
            response = client.post(
                f"{self.openai_base_url}/chat/completions",
                headers=headers,
                json=payload,
            )
            response.raise_for_status()
            
            result = response.json()
            content = result["choices"][0]["message"]["content"].strip()
            
            # Try to extract JSON if wrapped in markdown
            if "```json" in content:
                content = content.split("```json")[1].split("```")[0].strip()
            elif "```" in content:
                content = content.split("```")[1].split("```")[0].strip()
            
            return json.loads(content)
    
    def _fallback_plan(self, reason: str) -> Dict[str, Any]:
        """
        Return fallback plan for single-step execution.
        
        Args:
            reason: Why multi-step planning failed
            
        Returns:
            Plan indicating single-step execution
        """
        return {
            "is_multi_step": False,
            "reasoning": reason,
            "steps": []
        }


# Global service instance
task_planner_service = TaskPlannerService()
