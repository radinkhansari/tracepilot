"""Local-only Ollama inference; no hosted API or automatic model pull."""
import json
from urllib.request import Request, build_opener, ProxyHandler
from tracepilot.integrations.transport import NoRedirect


HYPOTHESIS_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "required": ["hypotheses"],
    "properties": {
        "hypotheses": {
            "type": "array",
            "maxItems": 3,
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["statement", "supporting_ids", "contradicting_ids"],
                "properties": {
                    "statement": {"type": "string", "minLength": 1, "maxLength": 2000},
                    "supporting_ids": {"type": "array", "items": {"type": "string"}, "minItems": 1},
                    "contradicting_ids": {"type": "array", "items": {"type": "string"}},
                },
            },
        },
    },
}


class Ollama:
    def __init__(self, model, *, port=11434, timeout=120, opener=None):
        if not model.strip() or not 1<=port<=65535:
            raise ValueError("Invalid model or port")
        model_name = model.strip()
        if model_name.casefold().endswith((":cloud", "-cloud")):
            raise ValueError("Choose an installed local Ollama model instead of a cloud model")
        self.model=model_name
        self.url=f"http://127.0.0.1:{port}/api/generate"
        self.timeout=timeout
        self.opener=opener or build_opener(ProxyHandler({}), NoRedirect())
    def __call__(self,prompt):
        payload = json.dumps({
            "model": self.model,
            "prompt": prompt,
            "stream": False,
            "format": HYPOTHESIS_SCHEMA,
            "options": {"num_predict": 1024, "temperature": 0},
        }).encode()
        request=Request(self.url,data=payload,headers={"Content-Type":"application/json"})
        with self.opener.open(request,timeout=self.timeout) as response:
            raw=response.read(1000001)
        if len(raw)>1000000:
            raise ValueError("Model response too large")
        result=json.loads(raw)["response"]
        if not isinstance(result,str):
            raise ValueError("Invalid model response")
        return result
