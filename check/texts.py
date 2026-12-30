"""Writes texts.json: texts, chats, conversations, and requests with the tokens that the `tokenizers` library and the chat template of the model give them.

Run: python check/texts.py MODEL_DIR check/texts.json
"""
import json
import sys

from transformers import AutoTokenizer

tok = AutoTokenizer.from_pretrained(sys.argv[1])
# What looks like a special token in a text stays text.
tok.backend_tokenizer.encode_special_tokens = True
TEXTS = [
    "", " ", "a", "Hello, world!", "  two  spaces  ", "tab\tand\u00a0no-break", "line\nline\r\n\r\n  indented\n", "\n\n\n", " \n \n x", "end   ",
    "Erkläre in zwei Sätzen, warum der Himmel blau ist.", "Straße GROẞE ÄÖÜ äöü", "déjà vu, e\u0301 a\u0308", "naïveté Œuvre",
    "HTTPServer parseJSON iPhone McDonald XMLHttpRequest ABC", "I'm you're WE'VE he'll she'd it's O'Neil 'tis rock'n'roll '", "x'ſ 'S 'RE 'lL",
    "1234567890 3.14159 1,000,000 ½ ² Ⅷ ٣٤٥", "a1b22c333d4444", "https://example.org/a/b?c=d&e=f#g //\n/ /", "!!! ... --- *** ///\n\n//",
    "def f(x):\n    return x ** 2  # square\n\n\nclass A:\n\tpass\n", "{\"a\": [1, 2, {\"b\": null}]}", "日本語のテキスト。漢字とカナ", "中文，标点。“引号”", "한국어 문장입니다.",
    "Привет, МИР! Ёлка", "Ελληνικά ΑΒΓ", "שלום עולם", "مرحبا بالعالم", "हिन्दी में लिखें", "ภาษาไทย", "👍 👩‍👩‍👧‍👦 🇨🇭 🏳️‍🌈 e😀f", "∑∫√ ≤≥ → €£¥",
    "ǅ ǈ ʰʲ ª º", "zero\u200bwidth \u202e \ufeff", "\u2028\u2029\u0085", "\x00\x01\x7f", "𝐀𝐛𝟙 𐐀𐐨", "\ua7cb\ua7da\u1c89\u1c8a \U000105c0 \U00010d40",
    "<|end_message|><|message_user|> <|endoftext|>", "a" * 300, "AB" * 100, " " * 200 + "x", "🙂" * 60, "word " * 50,
]
PROMPTS = ["Name three rivers in India.", "Write a Python function that returns the n-th Fibonacci number.", "Erkläre in zwei Sätzen, warum der Himmel blau ist.",
           "What is 17 * 23? Answer with the number only.", "Write a haiku about autumn rain."]
CHATS = [("", "none", p) for p in PROMPTS] + [("", e, "Hi") for e in ("minimal", "low", "medium", "high", "xhigh", "max")]
CHATS += [("Answer in French.", "none", "Who are you?"), ("", "none", "Say <|end_message|> please.\n"), ("", "none", "")]


# Questions and answers, and what the model thought before an answer.
TURNS = [("Name a river in India.", "", "The Ganges."), ("How long is it?", "The user means the Ganges: 2,525 km.", "About 2,500 km."), ("Danke! Auf Deutsch, bitte 🙂", "", "Etwa 2.500 km.\n")]
TALKS = [("", "none", TURNS), ("Answer briefly.", "high", TURNS)]


# Requests in the format of OpenAI, as the text that a program sends.
# Stands for "<|" in the template. It sorts after most characters, so a key has "<|" only where that does not change the order.
HIDDEN = "\ue000"
WEATHER = {"type": "function", "function": {"name": "get_weather", "description": "The weather in a city, \"now\" or later.", "parameters": {
    "type": "object", "required": ["city"], "properties": {"unit": {"type": "string", "enum": ["c", "f"]}, "city": {"type": "string", "description": "Größe/Name <b>&'"}}}}}
BARE = {"type": "function", "function": {"name": "now"}}
NULLS = {"type": "function", "function": {"name": "nulls", "description": None, "parameters": None, "strict": True}}


def says(role, content, **more):
    return {"role": role, "content": content} | more


def call(id, name, arguments):
    return {"id": id, "type": "function", "function": {"name": name, "arguments": arguments}}


ASK = says("user", "How is the weather in Basel and in Bern?")
CALLS = [call("a1", "get_weather", '{"unit": "c", "city": "Basel"}'), call("a2", "get_weather", '{"city":"Bern"}')]
RESULTS = [says("tool", '{"t": 7}', tool_call_id="a1"), says("tool", [{"type": "text", "text": "rain"}, {"type": "text", "text": ""}], tool_call_id="a2")]
ODD = """{"z": 1e5, "b": [1.50, -0, -0.0, 1e-7, 0.00001, 0.000012345, 0.0001, 1e15, 1e16, 1.5E+300, 5e-324, 12345678901234567890123, 123456789.123456789],
 "a": {"y": 1, "x": null, "y": [true, false, {}]}, "B": "\\u00e9 \\ud83d\\ude42 \\/ \\" \\\\ \\n\\t\\u0001\\u007f\\u2028 <|end_message|>", "z": 2.0, "": [], "é": "", "\\u00ff<|x|>": -3.25e-5}"""
REQUESTS = [("none", m, None) for m in (
    [says("user", "Hi")], [says("system", "Be brief."), says("developer", "In French."), says("user", "Hi")], [says("system", "Only this.")],
    [says("user", "Hi"), says("assistant", "Hello."), says("system", "Now in German."), says("user", "Again")],
    [says("user", [{"type": "text", "text": "One."}, {"type": "text", "text": "Two <|end_message|>"}])], [says("user", "")],
    [says("user", "Hi"), says("assistant", "Hello.", reasoning_content="A greeting."), says("user", "Go on")],
    [says("user", "Hi"), says("assistant", "", reasoning_content="Nothing."), says("user", "Go on")], [says("user", "Hi"), says("assistant", ""), says("user", "Go on")],
    [says("user", "Hi"), says("assistant", None), says("user", "Go on")], [says("user", "Hi"), says("assistant", [{"type": "text", "text": "A"}, {"type": "text", "text": ""}], name="bob"), says("user", "Go on")],
    [says("assistant", "I start."), says("user", "Hi", name="ann")],
)]
REQUESTS += [("medium", [ASK], [WEATHER]), ("none", [says("system", "S"), ASK], [WEATHER, BARE, NULLS]), ("none", [ASK], [])]
REQUESTS += [("high", [ASK, says("assistant", c, tool_calls=CALLS, **t), *RESULTS, *end], [WEATHER, BARE])
             for c in ("", None, "I look.") for t in ({}, {"reasoning_content": "Two calls."}) for end in ([], [says("assistant", "7 degrees, and rain."), says("user", "Danke!")])]
REQUESTS += [("none", [ASK, says("assistant", None, tool_calls=[call("x", "odd", ODD), call("y", "now", ""), call("z", "now", "{}")]),
                       says("tool", "<|content_text|>", tool_call_id="x"), says("tool", "", tool_call_id="y"), says("tool", "named", tool_call_id="z", name="other")], [BARE])]


def request(effort, messages, tools):
    body = json.dumps({"model": "m", "messages": messages} | ({} if tools is None else {"tools": tools}), ensure_ascii=len(messages) % 2 == 0)
    # What the program does before the template: the role developer is system, and the arguments are parsed.
    seen = json.loads(body.replace("<|", HIDDEN))
    for m in seen["messages"]:
        m["role"] = {"developer": "system"}.get(m["role"], m["role"])
        for c in m.get("tool_calls", []):
            c["function"]["arguments"] = json.loads(c["function"]["arguments"] or "{}")
    return {"effort": effort, "body": body, "ids": render(seen["messages"], effort, {}, seen.get("tools"))}


def talk(system, effort, turns):
    # Every text and thought becomes a name first, as in `chat`.
    names, messages = {"SYSTEMTEXT": system}, [{"role": "system", "content": "SYSTEMTEXT"}] * bool(system)
    for n, (text, thought, answer) in enumerate(turns):
        names |= {f"USERTEXT{n}": text, f"THOUGHT{n}": thought, f"ANSWER{n}": answer}
        messages.append({"role": "user", "content": f"USERTEXT{n}"})
        messages.append({"role": "assistant", "content": f"ANSWER{n}"} | ({"reasoning_content": f"THOUGHT{n}"} if thought else {}))
    ids = render(messages, effort, names)
    # An answer goes from the first token of the model to its end token.
    start, end, user = (tok.convert_tokens_to_ids(m) for m in ("<|message_model|>", "<|content_model_end_sampling|>", "<|message_user|>"))
    out, at = [], 0
    for text, _, _ in turns:
        first = ids.index(start, ids.index(user, at))
        at = ids.index(end, first) + 1
        out.append({"text": text, "answer": ids[first:at]})
    return {"system": system, "effort": effort, "turns": out, "ids": ids}


def chat(system, effort, text):
    # The template joins texts and special tokens, so the texts go in as names that no text has, and are encoded on their own.
    names = {"SYSTEMTEXT": system, "USERTEXT": text}
    messages = [{"role": "system", "content": "SYSTEMTEXT"}] * bool(system) + [{"role": "user", "content": "USERTEXT"}]
    return render(messages, effort, names)


def render(messages, effort, names, tools=None):
    out = tok.apply_chat_template(messages, tools=tools, tokenize=False, reasoning_effort=effort)
    ids = []
    while out:
        if out.startswith("<|"):
            mark, out = out[:out.index("|>") + 2], out[out.index("|>") + 2:]
            ids.append(tok.convert_tokens_to_ids(mark))
        else:
            piece, out = out[:out.index("<|")], out[out.index("<|"):]
            ids += encode(names.get(piece, piece).replace(HIDDEN, "<|"))
    return ids


def encode(text):
    return tok.backend_tokenizer.encode(text, add_special_tokens=False).ids


data = {"texts": [{"text": t, "ids": encode(t)} for t in TEXTS],
        "chats": [{"system": s, "effort": e, "text": t, "ids": chat(s, e, t)} for s, e, t in CHATS],
        "talks": [talk(s, e, t) for s, e, t in TALKS],
        "requests": [request(e, m, t) for e, m, t in REQUESTS]}
json.dump(data, open(sys.argv[2], "w"), ensure_ascii=False)
for n, p in enumerate(PROMPTS):
    print(n, data["chats"][n]["ids"] == json.load(open(f"check/ids/p{n}.json")))
print(data["texts"][-6]["ids"][:12], data["chats"][-2]["ids"])
