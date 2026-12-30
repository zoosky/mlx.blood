"""Writes texts.json: texts, chats, and conversations with the tokens that the `tokenizers` library and the chat template of the model give them.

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


def render(messages, effort, names):
    out = tok.apply_chat_template(messages, tokenize=False, reasoning_effort=effort)
    ids = []
    while out:
        if out.startswith("<|"):
            mark, out = out[:out.index("|>") + 2], out[out.index("|>") + 2:]
            ids.append(tok.convert_tokens_to_ids(mark))
        else:
            piece, out = out[:out.index("<|")], out[out.index("<|"):]
            ids += encode(names.get(piece, piece))
    return ids


def encode(text):
    return tok.backend_tokenizer.encode(text, add_special_tokens=False).ids


data = {"texts": [{"text": t, "ids": encode(t)} for t in TEXTS],
        "chats": [{"system": s, "effort": e, "text": t, "ids": chat(s, e, t)} for s, e, t in CHATS],
        "talks": [talk(s, e, t) for s, e, t in TALKS]}
json.dump(data, open(sys.argv[2], "w"), ensure_ascii=False)
for n, p in enumerate(PROMPTS):
    print(n, data["chats"][n]["ids"] == json.load(open(f"check/ids/p{n}.json")))
print(data["texts"][-6]["ids"][:12], data["chats"][-2]["ids"])
