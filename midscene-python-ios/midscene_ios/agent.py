"""
Minimal Python AI agent for controlling an IOSDevice via an LLM.

Architecture
------------

IOSAgent is a thin, provider-agnostic layer on top of IOSDevice that
adds "AI" behaviours similar to the original Midscene.js agents:

    IOSDevice  ->  screenshot_base64()
               ->  IOSAgent  ->  LLMClient.complete(...)
               ->  parsed JSON (coordinates, etc.)
               ->  IOSDevice.tap / type_text / ...

Key ideas:

- The agent does *not* know about any particular LLM vendor or SDK.
  Instead it relies on an LLMClient protocol with a single method:
  complete(prompt, image_data_url=None) -> str.
- For actions like ai_tap and ai_input, IOSAgent:
  - captures a screenshot from the device,
  - builds a prompt that instructs the model to output a *single JSON
    object* with x/y coordinates,
  - parses and validates the JSON and then calls the corresponding
    IOSDevice methods.
- For ai_query, IOSAgent simply sends a question plus screenshot and
  returns the raw text answer from the model.

This approach keeps the core library small but enables flexible
integration with OpenAI, local models, or any other provider that can
be wrapped to satisfy LLMClient.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Optional, Protocol
import json

from .device import IOSDevice, IOSDeviceError


class LLMClient(Protocol):
    """
    Minimal protocol for an LLM client.

    Implementations should accept a prompt (and optionally an image
    data URL) and return the model's text response.
    """

    def complete(self, prompt: str, *, image_data_url: Optional[str] = None) -> str:
        ...


@dataclass
class IOSAgentConfig:
    """
    Configuration for IOSAgent behaviour.

    You can tune system prompts or JSON formats here if needed.
    """

    max_retry: int = 2


class IOSAgent:
    """
    Minimal AI agent on top of IOSDevice.

    Provides a few high‑level methods:

    - ai_tap(instruction): ask the LLM where to tap, then call device.tap(...)
    - ai_input(field_instruction, text): focus + type text
    - ai_query(question): ask about the current screen contents
    """

    def __init__(
        self,
        device: IOSDevice,
        llm: LLMClient,
        config: Optional[IOSAgentConfig] = None,
    ) -> None:
        self.device = device
        self.llm = llm
        self.config = config or IOSAgentConfig()

    # ------------------------------------------------------------------
    # Core prompt helpers
    # ------------------------------------------------------------------
    def _call_llm_for_json(
        self,
        system_instruction: str,
        task_instruction: str,
        *,
        image_data_url: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Ask the LLM to return a small JSON object and parse it safely.
        """

        prompt = (
            system_instruction
            + "\n\n"
            "TASK:\n"
            f"{task_instruction}\n\n"
            "Respond ONLY with a single JSON object. Do not include any extra text."
        )

        last_err: Optional[Exception] = None
        for _ in range(self.config.max_retry):
            try:
                raw = self.llm.complete(prompt, image_data_url=image_data_url)
                raw = raw.strip()

                # Some models wrap JSON in markdown fences; strip them.
                if raw.startswith("```"):
                    raw = raw.strip("`")
                    # After stripping backticks, try to locate JSON braces
                    start = raw.find("{")
                    end = raw.rfind("}")
                    if start != -1 and end != -1:
                        raw = raw[start : end + 1]

                data = json.loads(raw)
                if not isinstance(data, dict):
                    raise ValueError("Expected a JSON object")
                return data
            except Exception as exc:  # noqa: BLE001
                last_err = exc

        raise IOSDeviceError(f"LLM JSON parsing failed: {last_err}")

    def _current_screenshot_data_url(self) -> str:
        return self.device.screenshot_base64()

    # ------------------------------------------------------------------
    # Public AI methods
    # ------------------------------------------------------------------
    def ai_tap(self, instruction: str) -> None:
        """
        Ask the model where to tap for a given instruction, then tap there.

        Example:
            agent.ai_tap("Tap the Settings app icon")
        """

        image = self._current_screenshot_data_url()

        system = (
            "You are an assistant that controls a mobile device by tapping on "
            "screen coordinates. You are given a screenshot of the current "
            "screen (as an image) and a natural language instruction.\n"
            "You must reply with JSON of the form:\n"
            '{"x": <int>, "y": <int>, "reason": "<short explanation>"}'
        )

        task = (
            "Based on the screenshot and the instruction below, choose a single "
            "tap coordinate that best accomplishes the instruction.\n"
            f"Instruction: {instruction}\n"
        )

        result = self._call_llm_for_json(system, task, image_data_url=image)

        x = int(result.get("x", 0))
        y = int(result.get("y", 0))
        if x <= 0 or y <= 0:
            raise IOSDeviceError(f"LLM returned invalid tap coordinates: {result}")

        self.device.tap(x, y)

    def ai_input(self, field_instruction: str, text: str) -> None:
        """
        Focus a field (by tapping it) and then type text using the keyboard.
        """

        # 1) Find where to tap to focus the field
        image = self._current_screenshot_data_url()
        system = (
            "You are an assistant that selects input fields on a mobile UI. "
            "Given a screenshot and a description of the target field, you "
            "must return JSON with the coordinates to tap."
        )
        task = (
            "Identify the input field described below and choose a tap point "
            "inside it.\n"
            f"Field description: {field_instruction}\n"
            'Respond with: {"x": <int>, "y": <int>}.'
        )

        result = self._call_llm_for_json(system, task, image_data_url=image)
        x = int(result.get("x", 0))
        y = int(result.get("y", 0))
        if x <= 0 or y <= 0:
            raise IOSDeviceError(f"LLM returned invalid input field coordinates: {result}")

        # 2) Tap to focus, then type
        self.device.tap(x, y)
        self.device.type_text(text)

    def ai_query(self, question: str) -> str:
        """
        Ask a general question about the current screen contents.

        Returns the raw text answer from the model.
        """

        image = self._current_screenshot_data_url()
        prompt = (
            "You are an assistant that answers questions about a mobile "
            "device screenshot. Be concise and factual.\n\n"
            f"Question: {question}"
        )
        return self.llm.complete(prompt, image_data_url=image).strip()
