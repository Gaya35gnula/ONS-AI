"""
🧠 LLM TOOL DECISION LAYER
AI decides which tool to use based on user query

This is the INTELLIGENCE layer that converts natural language 
into executable tool commands.
"""
from __future__ import annotations

import json
import os
from typing import Any, Dict, List, Optional

import httpx

from backend.services.tool_registry import get_tools_for_llm


# 🔥 LLM DECISION PROMPT (STRICT GUARDRAILS + CONVERSATION MEMORY + ENTITY RESOLUTION)
LLM_DECISION_PROMPT = """You are an AI tool selection agent with conversation memory and entity resolution.

⚠️ YOU MUST RETURN JSON ONLY ⚠️

CONVERSATION HISTORY:
{history}

KNOWN ENTITIES (from previous actions):
{entities}

AVAILABLE TOOLS:
{tools_json}

CURRENT USER QUERY:
{query}

KNOWLEDGE BASE CONTEXT:
{context}

CONNECTED TOOLS:
{connected_tools}

RULES:
1. Use conversation history to understand context
2. Use known entities to resolve references like "it", "that", "the issue"
3. If user says "update issue" and last_issue exists, use that issue_key
4. If user says "assign to X" and last_issue exists, use that issue_key
5. Do not ask again if entity is already known from previous actions
6. Do not repeat actions unnecessarily
7. If tool is needed → return tool name + params
8. If not → return "tool": null
9. NEVER guess or invent missing parameters
10. If unsure or missing information → set confidence < 0.7
11. Only use tools from the available list above
12. Extract ONLY parameters that are clearly stated in query, history, or entities

OUTPUT FORMAT (JSON ONLY):
{{
  "tool": "tool_name" or null,
  "params": {{}},
  "confidence": 0.0-1.0,
  "reasoning": "brief explanation"
}}

RESPOND WITH VALID JSON ONLY:"""


class LLMToolDecisionService:
    """
    🧠 LLM Tool Decision Service
    
    Uses AI to intelligently select tools and extract parameters 
    from natural language queries.
    """
    
    def __init__(self):
        self.openai_api_key = os.getenv("OPENAI_API_KEY", "")
        self.openai_base_url = os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1")
        self.model = os.getenv("LLM_DECISION_MODEL", "gpt-4o-mini")
    
    def decide_tool(
        self,
        *,
        query: str,
        connected_tools: List[str],
        context: Optional[str] = None,
        employee_tools: Optional[List[str]] = None,
        conversation_history: Optional[str] = None,
        entities: Optional[Dict[str, Any]] = None,  # 🧠 ENTITY RESOLUTION
    ) -> Dict[str, Any]:
        """
        🔥 MAIN DECISION METHOD (WITH CONVERSATION MEMORY + ENTITY RESOLUTION)
        
        Args:
            query: User's natural language query
            connected_tools: List of tools user has connected (e.g., ["jira", "slack"])
            context: Additional context from RAG or previous messages
            employee_tools: Specific tools this employee has access to
            conversation_history: Formatted conversation history for context
            entities: Known entities from previous actions (e.g., {"last_issue": "PROJ-123"})
        
        Returns:
            {
                "tool": "jira.create_issue" or null,
                "params": {"project": "PROJ", "summary": "Bug fix"},
                "reasoning": "User wants to create a Jira issue",
                "confidence": 0.95
            }
        """
        # 1. Get all available tools
        all_tools = get_tools_for_llm()
        
        # 2. Filter to only connected tools and employee permissions
        available_tools = self._filter_available_tools(
            all_tools, 
            connected_tools, 
            employee_tools
        )
        
        if not available_tools:
            return {
                "tool": None,
                "params": {},
                "reasoning": "No tools available",
                "confidence": 0.0,
            }
        
        # 3. Build prompt with conversation history + entities
        entities_str = "No known entities."
        if entities:
            entities_str = "\n".join([f"- {k}: {v}" for k, v in entities.items()])
        
        prompt = LLM_DECISION_PROMPT.format(
            history=conversation_history or "No previous conversation.",
            entities=entities_str,
            tools_json=json.dumps(available_tools, indent=2),
            query=query,
            context=context or "No additional context",
            connected_tools=", ".join(connected_tools) if connected_tools else "None",
        )
        
        # 4. Call LLM
        try:
            decision = self._call_llm(prompt)
            return decision
        except Exception as e:
            # Fallback to knowledge search
            return {
                "tool": "knowledge.search",
                "params": {"query": query, "limit": 5},
                "reasoning": f"LLM decision failed ({str(e)}), falling back to knowledge search",
                "confidence": 0.3,
            }
    
    def _filter_available_tools(
        self,
        all_tools: List[Dict[str, Any]],
        connected_tools: List[str],
        employee_tools: Optional[List[str]],
    ) -> List[Dict[str, Any]]:
        """Filter tools based on connections and permissions."""
        available = []
        
        for tool in all_tools:
            tool_name = tool["name"]
            provider = tool.get("provider", "")
            tool_type = tool["tool_type"]
            
            # RAG tools are always available
            if tool_type == "rag":
                available.append(tool)
                continue
            
            # Check if provider is connected
            if provider and provider in connected_tools:
                # employee_tools stores provider names like ["jira", "gmail"]
                if employee_tools is None or provider in employee_tools:
                    available.append(tool)
            
            # Custom tools - check if explicitly enabled
            if tool_type == "custom" and tool_name in (employee_tools or []):
                available.append(tool)
        
        return available
    
    def _call_llm(self, prompt: str) -> Dict[str, Any]:
        """Call OpenAI API to get tool decision."""
        if not self.openai_api_key:
            raise RuntimeError("OPENAI_API_KEY not configured")
        
        headers = {
            "Authorization": f"Bearer {self.openai_api_key}",
            "Content-Type": "application/json",
        }
        
        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": "You are a tool selection AI. Respond ONLY with valid JSON."},
                {"role": "user", "content": prompt}
            ],
            "temperature": 0.1,  # Low temperature for consistent decisions
            "max_tokens": 500,
        }
        
        timeout = httpx.Timeout(30.0, connect=5.0)
        with httpx.Client(timeout=timeout) as client:
            response = client.post(
                f"{self.openai_base_url}/chat/completions",
                headers=headers,
                json=payload,
            )
            response.raise_for_status()
            data = response.json()
        
        # Extract response
        content = data["choices"][0]["message"]["content"].strip()
        
        # Parse JSON (handle markdown code blocks)
        if content.startswith("```json"):
            content = content.split("```json")[1].split("```")[0].strip()
        elif content.startswith("```"):
            content = content.split("```")[1].split("```")[0].strip()
        
        try:
            decision = json.loads(content)
            return decision
        except json.JSONDecodeError:
            raise RuntimeError(f"LLM returned invalid JSON: {content}")
    
    def validate_decision(
        self, 
        decision: Dict[str, Any], 
        employee_tools: Optional[List[str]] = None
    ) -> tuple[str, Optional[str]]:
        """
        Validate LLM decision with strict guardrails.
        
        Returns: (status, error_message)
        
        Status codes:
        - "valid": Decision is safe to execute
        - "no_tool": No tool needed (valid, answer from context)
        - "not_allowed": Tool not in employee permissions
        - "low_confidence": Confidence below 0.7 threshold
        - "invalid": Malformed decision structure
        """
        # Check required fields
        if "tool" not in decision:
            return "invalid", "Missing 'tool' field in decision"
        
        # No tool needed - valid decision
        if decision["tool"] is None:
            return "no_tool", None
        
        # Check params field
        if "params" not in decision:
            return "invalid", "Missing 'params' field in decision"
        
        # Check confidence threshold (STRICT: 0.7 minimum)
        confidence = decision.get("confidence", 0.0)
        if confidence < 0.7:
            return "low_confidence", (
                f"I'm not fully confident about this action (confidence: {confidence:.0%}). "
                "Could you provide more details or clarify your request?"
            )
        
        # Check employee permissions (employee_tools stores provider names)
        if employee_tools is not None:
            tool_name = decision["tool"]
            provider = tool_name.split(".")[0] if tool_name else ""
            if provider not in employee_tools:
                return "not_allowed", (
                    f"Tool '{tool_name}' is not enabled for this employee. "
                    f"Please check employee permissions or connect the required integration."
                )
        
        return "valid", None
    
    def validate_params(
        self, 
        tool_name: str, 
        params: Dict[str, Any]
    ) -> tuple[bool, Optional[str]]:
        """
        Validate that all required parameters are present.
        
        Returns: (is_valid, missing_param_name)
        """
        from backend.services.tool_registry import TOOL_REGISTRY
        
        # Get tool definition
        tool_def = None
        for tool in TOOL_REGISTRY:
            if tool["name"] == tool_name:
                tool_def = tool
                break
        
        if not tool_def:
            # Tool not in registry - can't validate
            return True, None
        
        # Check required parameters
        required_params = tool_def.get("params", [])
        for param_name in required_params:
            # Check if param exists and is not empty
            if param_name not in params:
                return False, param_name
            
            param_value = params[param_name]
            if param_value is None or (isinstance(param_value, str) and not param_value.strip()):
                return False, param_name
        
        return True, None


# 🚀 Global instance
llm_tool_decision_service = LLMToolDecisionService()
