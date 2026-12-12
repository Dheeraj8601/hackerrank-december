import json
from http.client import HTTPConnection, HTTPException
from time import perf_counter

MODEL = "llama3.2:latest"
DIGEST = "a80c4f17acd55265feec403c7aef86be0c25983ab279d83f3bcd3abbcb5b8b72"


class ModelError(RuntimeError):
    pass


class Ollama:
    def __init__(self, timeout=90):
        self.timeout = timeout
        self.calls = []
        tags = self.request("tags")
        if not isinstance(tags, dict) or not any(
            isinstance(x, dict) and x.get("name") == MODEL and x.get("digest") == DIGEST
            for x in (tags.get("models") or [])
        ):
            raise ModelError("Required llama3.2:latest digest unavailable")

    def request(self, endpoint, payload=None):
        for attempt in range(2):
            connection = HTTPConnection("127.0.0.1", 11434, timeout=self.timeout)
            try:
                connection.request("POST" if payload else "GET", "/api/" + endpoint,
                                   json.dumps(payload) if payload else None,
                                   {"Content-Type": "application/json"})
                response = connection.getresponse()
                if response.status != 200:
                    raise ModelError(f"Ollama HTTP {response.status}")
                return json.loads(response.read())
            except (OSError, ValueError, EOFError, HTTPException) as exc:
                if attempt:
                    raise ModelError("Local Ollama unavailable or malformed response") from exc
            finally:
                connection.close()

    def chat(self, messages, schema=None, tools=None):
        if len(json.dumps(messages, ensure_ascii=False)) > 6000:
            raise ModelError("Prompt exceeds compact input bound")
        payload = dict(model=MODEL, stream=False, messages=messages,
                       options=dict(num_ctx=4096, num_predict=240, temperature=0, seed=42))
        if tools:
            payload["tools"] = tools
        else:
            payload["format"] = schema.model_json_schema()
        began = perf_counter()
        try:
            result = self.request("chat", payload)
        except ModelError:
            self.calls.append(dict(model=MODEL, status="request_failed",
                                   elapsed_seconds=perf_counter() - began))
            raise
        if not isinstance(result, dict) or result.get("model") != MODEL:
            raise ModelError("Unexpected Ollama identity")
        self.calls.append(dict({k: result.get(k) for k in ("model", "prompt_eval_count", "eval_count",
                                                           "done_reason", "total_duration", "load_duration")},
                               elapsed_seconds=perf_counter() - began))
        if result.get("done") is not True or result.get("done_reason") == "length":
            raise ModelError("Incomplete generation")
        message = result.get("message")
        if not isinstance(message, dict):
            raise ModelError("Missing assistant message")
        if tools:
            return message
        try:
            return schema.model_validate_json(message["content"], strict=True)
        except (ValueError, TypeError, KeyError) as exc:
            raise ModelError("Invalid structured response") from exc
