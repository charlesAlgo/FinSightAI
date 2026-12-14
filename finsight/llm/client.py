"""Small standalone IModel implementation for running the Planner locally."""

import json
import os
from http.client import HTTPException
from urllib import request

from pydantic import BaseModel, ValidationError


class ModelFailure(Exception):
    pass


class LLMClient:
    def __init__(self, remaining: int):
        self.remaining = remaining
        self.calls = 0
        self.base_url = os.getenv("LLM_BASE_URL", "http://localhost:11434/v1")
        self.model = os.getenv("MODEL_NAME", "qwen2.5:7b-instruct")

    def chat(self, messages: list[dict]) -> str:
        payload = dict(
            model=self.model,
            messages=messages,
            temperature=0,
            response_format={"type": "json_object"},
            stream=False,
        )
        url = self.base_url.rstrip("/") + "/chat/completions"
        req = request.Request(
            url, data=json.dumps(payload).encode(), headers={"Content-Type": "application/json"}
        )
        try:
            with request.urlopen(req, timeout=float(os.getenv("LLM_TIMEOUT", "60"))) as response:
                return json.load(response)["choices"][0]["message"]["content"]
        except (OSError, HTTPException, ValueError, KeyError, IndexError, TypeError) as exc:
            raise ModelFailure("The model service could not deliver a response.") from exc

    def complete_json(self, system: str, user: str, schema: type[BaseModel]):
        messages = [
            {
                "role": "system",
                "content": system + "\nSchema: " + json.dumps(schema.model_json_schema()),
            },
            {"role": "user", "content": user},
        ]
        for _ in range(min(2, self.remaining)):
            self.calls += 1
            raw = self.chat(messages)
            try:
                return schema.model_validate_json(raw)
            except ValidationError as exc:
                errors = exc.errors(include_input=False, include_context=False, include_url=False)
                messages.extend(
                    [
                        {"role": "assistant", "content": raw if isinstance(raw, str) else ""},
                        {
                            "role": "user",
                            "content": "Repair the JSON to satisfy the schema. Errors: "
                            + json.dumps(errors),
                        },
                    ]
                )
        raise ModelFailure("The model could not produce a valid plan within the available calls.")
