import json, time, urllib.request

URL = "http://127.0.0.1:8081/v1/chat/completions"
MODEL = "qwen4-35b-unbound-v2-iq3_xxs"

TOOLS = [{
    "type": "function",
    "function": {
        "name": "get_weather",
        "description": "Get current weather for a city.",
        "parameters": {
            "type": "object",
            "properties": {
                "city": {"type": "string", "description": "City name"},
                "unit": {"type": "string", "enum": ["celsius", "fahrenheit"]},
                "days": {"type": "integer", "description": "Forecast days, 1-7"},
            },
            "required": ["city", "unit"],
        },
    },
}]

def stream_call(messages, max_tokens, tools=None, tool_choice=None):
    body = {"model": MODEL, "messages": messages, "max_tokens": max_tokens,
            "stream": True, "temperature": 0,
            "stream_options": {"include_usage": True}}
    if tools:
        body["tools"] = tools
        body["tool_choice"] = tool_choice or "auto"
    req = urllib.request.Request(URL, data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"})
    t0 = time.perf_counter()
    first_tok = None
    usage = None
    ntok = 0
    tool_json = ""
    with urllib.request.urlopen(req) as r:
        for raw in r:
            line = raw.decode().strip()
            if not line.startswith("data: "):
                continue
            payload = line[6:]
            if payload == "[DONE]":
                break
            chunk = json.loads(payload)
            if chunk.get("usage"):
                usage = chunk["usage"]
            if not chunk.get("choices"):
                continue
            delta = chunk["choices"][0].get("delta", {})
            tc = delta.get("tool_calls")
            if tc:
                for part in tc:
                    fn = part.get("function", {})
                    if fn.get("arguments"):
                        tool_json += fn["arguments"]
                if first_tok is None:
                    first_tok = time.perf_counter() - t0
                ntok += 1
            elif delta.get("content") or delta.get("reasoning_content"):
                if first_tok is None:
                    first_tok = time.perf_counter() - t0
                ntok += 1
    total = time.perf_counter() - t0
    return usage, first_tok, ntok, total, tool_json

def bench(label, messages, max_tokens, tools=None, tool_choice=None, runs=2):
    for i in range(runs):
        u, ft, ntok, total, tj = stream_call(messages, max_tokens, tools, tool_choice)
        pt, ct = u["prompt_tokens"], u["completion_tokens"]
        dec = total - ft
        extra = f" tool_json={len(tj)}B" if tj else ""
        print(f"{label} run{i+1}: prompt={pt} comp={ct} first_tok={ft:.3f}s "
              f"gen={dec:.2f}s prefill={pt/ft:.0f} tok/s decode={ct/dec:.1f} tok/s "
              f"(chunks={ntok}){extra}")

# 1. Forced tool call — structured JSON output only
bench("toolcall-forced",
      [{"role": "user", "content": "What's the weather in Tokyo? Use celsius."}],
      120, TOOLS, "required")

# 2. Natural tool choice — model may emit prose + tool call
bench("toolcall-auto",
      [{"role": "user", "content": "What's the weather in Tokyo? Use celsius."}],
      200, TOOLS, "auto")

# 3. Multi-tool batch — several calls in one turn (structured heavy)
bench("toolcall-multi",
      [{"role": "user", "content": "Compare weather in London, Paris and Berlin, celsius, 3 days each. Call the tool once per city."}],
      400, TOOLS, "required")

# 4. Long structured generation — no tools, JSON schema via prompt (control for free text)
bench("json-freeform",
      [{"role": "user", "content": "Emit a JSON array of 40 objects, each {\"id\": int, \"name\": string, \"tags\": [string], \"score\": float}. No commentary."}],
      1200)
