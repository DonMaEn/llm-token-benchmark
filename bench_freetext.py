import json, time, urllib.request

URL = "http://127.0.0.1:8081/v1/chat/completions"
MODEL = "qwen4-35b-unbound-v2-iq3_xxs"

def stream_call(messages, max_tokens):
    body = {"model": MODEL, "messages": messages, "max_tokens": max_tokens,
            "stream": True, "temperature": 0,
            "stream_options": {"include_usage": True}}
    req = urllib.request.Request(URL, data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"})
    t0 = time.perf_counter()
    first_tok = None
    usage = None
    ntok = 0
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
            if delta.get("content") or delta.get("reasoning_content"):
                if first_tok is None:
                    first_tok = time.perf_counter() - t0
                ntok += 1
    total = time.perf_counter() - t0
    return usage, first_tok, ntok, total

def bench(label, prompt, max_tokens, runs=1):
    msgs = [{"role": "user", "content": prompt}]
    for i in range(runs):
        u, ft, ntok, total = stream_call(msgs, max_tokens)
        pt, ct = u["prompt_tokens"], u["completion_tokens"]
        dec = total - ft
        print(f"{label} run{i+1}: prompt={pt} comp={ct} first_tok={ft:.3f}s "
              f"gen={dec:.2f}s prefill={pt/ft:.0f} tok/s decode={ct/dec:.1f} tok/s "
              f"(chunks={ntok})")

bench("short-cold", "Count from 1 to 80, one number per line.", 300, 2)
bench("long8k", ("The quick brown fox jumps over the lazy dog. " * 800) + "\nReply with exactly: OK", 16, 2)
bench("decode-heavy", "Write a detailed essay on the history of the telephone.", 1200, 1)
