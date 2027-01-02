"""Tests mlx-blood-server from outside, with the `openai` package and with plain connections. It starts and stops its own server.

Run: python check/server.py MODEL_DIR [--draft WAY] [PART...], in the directory of the repository. Without a PART, all of them run.
"""
import ast
import json
import os
import re
import signal
import socket
import subprocess
import sys
import tempfile
import threading
import time

from openai import APIStatusError, OpenAI

MODEL, PARTS = sys.argv[1], sys.argv[2:]
DRAFT = [PARTS.pop(0), PARTS.pop(0)] if PARTS[:1] == ["--draft"] else []
server, log, bad = None, [], 0


def start(*more):
    """Starts the server. Only one may run at a time, because each has the whole model in memory."""
    global server, log, reader, PORT, client
    server, log = subprocess.Popen(["./mlx-blood-server", MODEL, "--port", "0", *DRAFT, *more], stderr=subprocess.PIPE, text=True), []
    for line in server.stderr:
        log.append(line)
        if found := re.search(r"127\.0\.0\.1:(\d+)", line):
            break
    else:
        sys.exit("the server did not start: " + "".join(log))
    PORT = int(found[1])
    reader = threading.Thread(target=lambda out, to: to.extend(out), args=(server.stderr, log), daemon=True)
    reader.start()
    client = OpenAI(base_url=f"http://127.0.0.1:{PORT}/v1", api_key="none", max_retries=0, timeout=120)


def stop():
    """Ends the server as Ctrl-C does, and returns what it wrote to the terminal and how long it took."""
    t = time.time()
    server.send_signal(signal.SIGINT)
    code = server.wait(60)
    took = time.time() - t
    reader.join()
    check("the server ends without an error", code == 0, f"status {code}, {took:.1f} s")
    return "".join(log), took


def check(name, ok, note=""):
    global bad
    bad += not ok
    print("ok    " if ok else "FAILED", name, note, flush=True)


def ask(messages, **more):
    if isinstance(messages, str):
        messages = [{"role": "user", "content": messages}]
    return client.chat.completions.create(model="any", messages=messages, **{"temperature": 0} | more)


def joined(stream):
    """The text, the thinking, the reason, and the usage of a stream."""
    text, thought, reason, usage = "", "", None, None
    for c in stream:
        usage = c.usage or usage
        for x in c.choices:
            text += x.delta.content or ""
            thought += getattr(x.delta, "reasoning_content", None) or ""
            reason = x.finish_reason or reason
    return text, thought, reason, usage


def has_text(chunk):
    """Also with little effort, the model can think before it answers."""
    return any(x.delta.content or getattr(x.delta, "reasoning_content", None) for x in chunk.choices)


def raw(method, path, body=b"", **headers):
    head = {"Host": f"127.0.0.1:{PORT}", "Content-Type": "application/json", "Content-Length": str(len(body)), "Connection": "close"} | {k.replace("_", "-"): v for k, v in headers.items()}
    with socket.create_connection(("127.0.0.1", PORT), timeout=60) as s:
        s.sendall(f"{method} {path} HTTP/1.1\r\n".encode() + "".join(f"{k}: {v}\r\n" for k, v in head.items() if v is not None).encode() + b"\r\n")
        try:
            s.sendall(body)
        except OSError:
            pass  # A refused body is not read.
        got = b""
        try:
            while part := s.recv(65536):
                got += part
        except ConnectionResetError:
            pass
    return int(got.split(b" ")[1]) if got else 0, got.partition(b"\r\n\r\n")[2].decode()


def answers():
    q = "Name three rivers in India, one per line."
    whole = ask(q)
    m = whole.choices[0]
    # The same steps as in the other program, so the same answer.
    chat = subprocess.run(["./mlx-blood", "chat", MODEL, q, *DRAFT, "--temp", "0"], capture_output=True, text=True)
    check("the answer is that of chat", m.message.content.strip() == chat.stdout.strip() and m.finish_reason == "stop", repr(m.message.content))
    text, thought, reason, usage = joined(ask(q, stream=True, stream_options={"include_usage": True}))
    check("a stream has the same text", (text, reason) == (m.message.content, "stop") and usage.completion_tokens == whole.usage.completion_tokens)
    check("the same request again reads nothing", usage.prompt_tokens_details.cached_tokens == usage.prompt_tokens)
    cut = ask(q, max_tokens=12)
    check("max_tokens cuts the answer", cut.choices[0].finish_reason == "length" and cut.usage.completion_tokens == 12)
    word = text.split()[1]
    short = ask(q, stop=[word])
    check("a stop text ends the answer", short.choices[0].finish_reason == "stop" and short.choices[0].message.content == text[:text.index(word)], repr(word))
    a, b, c = (ask("Invent a name for a cat.", temperature=1, seed=s).choices[0].message.content for s in (5, 5, 6))
    check("a seed repeats an answer", a == b, repr((a[:30], c[:30])))
    m = ask("What is 17 * 23?", reasoning_effort="high").choices[0].message
    check("the thinking has a field of its own", "391" in m.content and m.reasoning_content and m.reasoning_content not in m.content, f"{len(m.reasoning_content or '')} characters")
    m = ask("Reply with exactly: 🙂 Grüße, 日本 \"x\"\\n").choices[0].message.content
    check("characters of several tokens", "🙂" in m and "日本" in m and "\ufffd" not in m, repr(m))


def talk():
    messages, cached = [{"role": "system", "content": "Answer in one sentence."}], []
    for q in ("My name is Rosa. Name a river in Switzerland.", "How long is it?", "What is my name?"):
        messages.append({"role": "user", "content": q})
        text, thought, reason, usage = joined(ask(messages, stream=True, stream_options={"include_usage": True}, reasoning_effort="low"))
        # Like most programs, this one leaves out the thinking.
        messages.append({"role": "assistant", "content": text})
        cached.append((usage.prompt_tokens_details.cached_tokens, usage.prompt_tokens))
    check("a conversation of 3 questions", "Rosa" in text, repr(text))
    check("each question goes on from the one before", cached[1][0] >= cached[0][1] and cached[2][0] >= cached[1][1], str(cached))


def turns():
    """Two conversations that take turns. Each must go on from its own point, and know only its own name."""
    talks = [[{"role": "user", "content": f"My name is {n}. Reply with OK."}] for n in ("Rosa", "Emil")]
    reach, names = [], []
    for more in ("Reply with OK again.", "What is my name? Reply with only the name.", None):
        for t in talks:
            r = ask(t)
            reach.append((r.usage.prompt_tokens_details.cached_tokens, r.usage.prompt_tokens))
            names.append(r.choices[0].message.content)
            t += [{"role": "assistant", "content": names[-1]}] + ([{"role": "user", "content": more}] if more else [])
    check("two conversations go on from their own points", all(reach[i][0] >= reach[i - 2][1] for i in range(2, 6)), str(reach))
    check("each knows its own name", "Rosa" in names[4] and "Emil" not in names[4] and "Emil" in names[5] and "Rosa" not in names[5], str(names[4:]))


def share():
    """Several answers at once. Each must be the one that comes alone, and a long question must not stop the others."""
    asks = ["Write 60 words about the sea.", "Write 60 words about bread.", "Count from 1 to 40, separated by commas."]
    alone = [ask(q, max_tokens=120).choices[0].message.content for q in asks]
    alone = [ask(q, max_tokens=120).choices[0].message.content for q in asks]
    got, spans = {}, {}

    def one(i):
        at, text = [], ""
        for c in ask(asks[i], stream=True, max_tokens=120):
            if has_text(c):
                at.append(time.time())
            text += (c.choices[0].delta.content or "") if c.choices else ""
        got[i], spans[i] = text, at

    threads = [threading.Thread(target=one, args=(i,)) for i in range(3)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    check("three at once give the answers that each gives alone", [got[i] for i in range(3)] == alone)
    check("they are written at the same time", max(a[0] for a in spans.values()) < min(a[-1] for a in spans.values()))

    long_text = "The bridge at the old mill was closed for repairs on Monday morning. " * 330
    t = time.time()
    n = ask(long_text + "Say hi.", max_tokens=1).usage.prompt_tokens
    single = time.time() - t
    at, other = [], []

    def read():
        t = time.time()
        ask("Now a different one. " + long_text + "Say hi.", max_tokens=1)
        other.extend([t, time.time()])

    reader = None
    for c in ask("Write 500 words about the history of tea.", stream=True, max_tokens=400):
        if has_text(c):
            at.append(time.time())
        if len(at) == 20 and not reader:
            reader = threading.Thread(target=read)
            reader.start()
    reader.join()
    gaps = [b - a for a, b in zip(at, at[1:])]
    during = sum(other[0] < a < other[1] for a in at)
    check("a long question does not stop an answer", max(gaps) < 1.5 and during > 3, f"{n} tokens, longest pause {max(gaps):.2f} s, {during} pieces meanwhile")
    check("and is read about as fast as alone", other[1] - other[0] < 1.3 * single, f"{other[1] - other[0]:.1f} s, alone {single:.1f} s")


def begin():
    """The instructions of an agent, which many conversations begin with."""
    rules = "You are a careful helper. " + " ".join(f"Rule {i}: keep item {i} of the list in mind." for i in range(300))
    other = rules.replace("careful", "patient")
    seen, texts = [], []
    for text, q in ((rules, "Say hi."), (rules, "What is 2 plus 3? Reply with only the number."), (other, "Say hi."), (rules, "Name a river.")):
        t, first, said = time.time(), None, ""
        for c in ask([{"role": "system", "content": text}, {"role": "user", "content": q}], stream=True, max_tokens=500, stream_options={"include_usage": True}):
            if has_text(c):
                first = first or time.time() - t
                said += c.choices[0].delta.content or ""
            if c.usage:
                seen.append((round(first or 99, 2), c.usage.prompt_tokens_details.cached_tokens, c.usage.prompt_tokens))
                texts.append(said)
    check("a second conversation goes on after the instructions", seen[0][1] == 0 and seen[1][1] > 3000 and seen[1][0] < 1, str(seen))
    check("other instructions are read, and the first ones stay", seen[2][1] == 0 and seen[3][1] == seen[1][1])
    check("and the answers make sense", "5" in texts[1] and len(texts[3]) > 3, str(texts))


def tool(name, about, **fields):
    return {"type": "function", "function": {"name": name, "description": about, "parameters": {"type": "object", "properties": {k: {"type": "string", "description": v} for k, v in fields.items()}, "required": list(fields)}}}


def tools():
    weather = tool("get_weather", "The weather in a city now.", city="The name of the city")
    q = [{"role": "user", "content": "How is the weather in Basel? Use the tool."}]
    whole = ask(q, tools=[weather])
    m = whole.choices[0]
    calls = m.message.tool_calls or []
    check("a call of a tool", m.finish_reason == "tool_calls" and len(calls) == 1 and calls[0].function.name == "get_weather" and json.loads(calls[0].function.arguments) == {"city": "Basel"}, str(calls and calls[0].function))
    with client.chat.completions.stream(model="any", messages=q, tools=[weather], temperature=0) as s:
        for _ in s:
            pass
        n = s.get_final_completion().choices[0]
    check("a stream has the same call", n.finish_reason == "tool_calls" and [c.function.arguments for c in n.message.tool_calls] == [c.function.arguments for c in calls] and n.message.tool_calls[0].id != calls[0].id)
    # The message goes back as the package gives it.
    after = ask(q + [m.message, {"role": "tool", "tool_call_id": calls[0].id, "content": '{"celsius": 7, "sky": "fog"}'}], tools=[weather])
    m2 = after.choices[0]
    check("the result is used", "7" in m2.message.content and "fog" in m2.message.content.lower() and m2.finish_reason == "stop", repr(m2.message.content))
    check("the result goes on from the point before", after.usage.prompt_tokens_details.cached_tokens >= whole.usage.prompt_tokens, f"{after.usage.prompt_tokens_details.cached_tokens} of {after.usage.prompt_tokens}")
    two = [{"role": "user", "content": "How is the weather in Basel and in Oslo? Call the tool for both at once."}]
    m = ask(two, tools=[weather]).choices[0].message
    cities = [json.loads(c.function.arguments)["city"] for c in m.tool_calls or []]
    check("two calls in one answer", cities == ["Basel", "Oslo"] and len({c.id for c in m.tool_calls}) == 2, str(cities))
    m = ask(two, tools=[weather], parallel_tool_calls=False).choices[0]
    check("only one call if the request says so", len(m.message.tool_calls or []) == 1 and m.finish_reason == "tool_calls")
    m = ask("Say hello.", tools=[weather]).choices[0]
    check("no call without a need", not m.message.tool_calls and m.finish_reason == "stop", repr(m.message.content))
    m = ask(q, tools=[weather], tool_choice="none").choices[0]
    check("no call with tool_choice none", not m.message.tool_calls and m.message.content, repr(m.message.content[:80]))
    text = 'def f(s):\n\treturn "é🙂\\n" + s  # <|end_message|>\n'
    # Now and then the model only says that it wrote the file. So it has 6 tries, and every call that it makes must be right.
    calls = []
    for seed in range(6):
        m = ask("Write exactly this text to the file a.py:\n" + text, tools=[tool("write_file", "Writes a text file.", path="The path", text="The whole text")], temperature=1, seed=seed).choices[0].message
        calls += [json.loads(c.function.arguments) for c in m.tool_calls or []]
    check("quotes, lines, and signs in the arguments", len(calls) >= 2 and all(c.get("path") == "a.py" and c.get("text", "").strip() == text.strip() for c in calls), f"{len(calls)} calls, such as {calls[:1]}")
    m = ask("Write a file a.txt with a story of 500 words.", tools=[tool("write_file", "Writes a text file.", path="The path", text="The whole text")], max_tokens=600).choices[0]
    # The thinking takes 200 to 400 tokens, and the story more than 600. The part that was written is text, so that nothing is lost.
    check("a call that is cut off is text", m.finish_reason == "length" and not m.message.tool_calls and "write_file" in (m.message.content or ""), repr((m.message.content or "")[:60]))


def run_sums(text):
    """The functions in `text`, which the model wrote. Only sums of names and numbers and calls of these functions can run."""
    tree = ast.parse(text)
    fine = (ast.Module, ast.FunctionDef, ast.arguments, ast.arg, ast.Return, ast.Expr, ast.Constant, ast.Name, ast.Load, ast.BinOp, ast.Add, ast.Sub, ast.Call)
    own = {n.name for n in tree.body if isinstance(n, ast.FunctionDef)}
    for n in ast.walk(tree):
        if not isinstance(n, fine) or isinstance(n, ast.Call) and not (isinstance(n.func, ast.Name) and n.func.id in own):
            raise ValueError(f"{type(n).__name__} is not allowed here")
    space = {"__builtins__": {}}
    exec(compile(tree, "calc.py", "exec"), space)
    return space


def agent():
    """A small agent that has to look, change a file, and test, with the tools of this function."""
    files = {"calc.py": "def add(a, b):\n    return a - b\n\n\ndef double(a):\n    return add(a, a)\n", "test_calc.py": "from calc import add, double\nassert add(2, 3) == 5\nassert double(4) == 8\nprint('passed')\n"}

    def run_tests():
        try:
            space = run_sums(files["calc.py"])
            assert space["add"](2, 3) == 5 and space["double"](4) == 8
            return "passed"
        except Exception as e:
            return f"failed: {type(e).__name__}"

    do = {"list_files": lambda: "\n".join(files), "read_file": lambda path: files.get(path, "no such file"), "write_file": lambda path, text: files.update({path: text}) or "written", "run_tests": run_tests}
    offer = [tool("list_files", "Lists the files."), tool("read_file", "Reads a file.", path="The path"), tool("write_file", "Replaces a file.", path="The path", text="The whole new text"), tool("run_tests", "Runs the tests.")]
    messages, used, waits = [{"role": "user", "content": "The tests of this project fail. Find out why, fix it, and run the tests again."}], [], []
    for _ in range(15):
        t = time.time()
        with client.chat.completions.stream(model="any", messages=messages, tools=offer, temperature=0, reasoning_effort="low", stream_options={"include_usage": True}) as s:
            first = None
            for e in s:
                if e.type == "chunk" and first is None and (has_text(e.chunk) or any(c.delta.tool_calls for c in e.chunk.choices)):
                    first = time.time() - t
            m = s.get_final_completion()
        waits.append((m.usage.prompt_tokens_details.cached_tokens, m.usage.prompt_tokens))
        m = m.choices[0].message
        messages.append({"role": "assistant", "content": m.content, "tool_calls": [{"id": c.id, "type": "function", "function": {"name": c.function.name, "arguments": c.function.arguments}} for c in m.tool_calls or []] or None})
        if not m.tool_calls:
            break
        for c in m.tool_calls:
            used.append(c.function.name)
            messages.append({"role": "tool", "tool_call_id": c.id, "content": do[c.function.name](**json.loads(c.function.arguments))})
    check("an agent repairs a program", run_tests() == "passed" and used[-1] == "run_tests" and not m.tool_calls, " ".join(used))
    check("each step goes on from the one before", all(b[0] >= a[1] for a, b in zip(waits, waits[1:])), str(waits))


def long():
    text = open("README.md").read()
    messages = [{"role": "user", "content": (text * 9)[:38000] + "\n\nWhat is this program for? One sentence."}]
    t = time.time()
    first = ask(messages)
    t1 = time.time() - t
    messages += [{"role": "assistant", "content": first.choices[0].message.content}, {"role": "user", "content": "In German, please."}]
    t = time.time()
    s = ask(messages, stream=True, stream_options={"include_usage": True})
    for c in s:
        if has_text(c):
            break
    t2 = time.time() - t
    usage = joined(s)[3]
    check("a follow-up to a long text begins in under a second", t2 < 1 and first.usage.prompt_tokens >= 10000, f"{first.usage.prompt_tokens} tokens: whole answer {t1:.1f} s, then the first piece after {t2:.2f} s, {usage.prompt_tokens_details.cached_tokens} of {usage.prompt_tokens} cached; {log[-1].split(chr(44) + chr(32))[2]}")


def errors():
    body = json.dumps({"messages": [{"role": "user", "content": "Hi"}], "max_tokens": 2}).encode()
    path = "/v1/chat/completions"
    cases = [("no JSON", 400, ("POST", path, b"{")), ("no messages", 400, ("POST", path, b"{}")), ("deep JSON", 400, ("POST", path, b"[" * 100000)), ("no UTF-8", 400, ("POST", path, b'{"messages":[{"role":"user","content":"\xff"}]}')),
             ("an unknown path", 404, ("GET", "/v1/nothing")), ("a wrong method", 405, ("GET", path)), ("too many bytes", 413, ("POST", path, b" " * 17_000_000)),
             ("too many tokens", 400, ("POST", path, json.dumps({"messages": [{"role": "user", "content": "a b " * 70000}]}).encode()))]
    for name, status, args in cases:
        got = raw(*args)
        kind = None
        try:
            kind = json.loads(got[1])["error"]["type"]
        except (ValueError, KeyError, TypeError):
            pass
        check(name, got[0] == status and (kind == "invalid_request_error" or status == 413), f"{got[0]} {got[1][:110]}")
    # Half of a character in JSON becomes U+FFFD, as in Python with errors="replace".
    got = raw("POST", path, rb'{"max_tokens":1,"messages":[{"role":"user","content":"\ud83d"}]}')
    check("half a character", got[0] == 200, str(got[0]))
    for name, status, headers in [("another Host", 403, {"Host": "evil.example"}), ("a website", 403, {"Origin": "https://evil.example"}), ("a form", 415, {"Content_Type": "text/plain"}), ("no type", 415, {"Content_Type": None})]:
        got = raw("POST", path, body, **headers)
        check(name, got[0] == status, f"{got[0]} {got[1][:110]}")
    try:
        ask("Hi", n=2)
        check("the package gets an error", False)
    except APIStatusError as e:
        check("the package gets an error", e.status_code == 400 and "n above 1" in e.message)
    check("the server still answers", raw("POST", path, body)[0] == 200 and raw("GET", "/health")[1] == '{"status":"ok","requests":0}' and client.models.list().data[0].id == "inkling-2-mini")


def line():
    got = {}

    def one(n):
        got[n] = joined(ask(f"Write the number {n} and nothing else.", stream=True))[0].strip()

    threads = [threading.Thread(target=one, args=(n,)) for n in range(11, 17)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    check("six at once get their own answers", all(got[n] == str(n) for n in got) and len(got) == 6, str(got))
    s = ask("Write a very long story about the sea.", stream=True, temperature=1)
    for _ in range(20):
        next(s)
    s.close()
    t = time.time()
    ask("Say hi.", max_tokens=1)
    check("a closed connection makes room", time.time() - t < 1, f"{time.time() - t:.2f} s")
    # The same while the prompt is still read.
    with socket.create_connection(("127.0.0.1", PORT)) as c:
        b = json.dumps({"messages": [{"role": "user", "content": "one two three " * 12000}]}).encode()
        c.sendall(f"POST /v1/chat/completions HTTP/1.1\r\nHost: 127.0.0.1:{PORT}\r\nContent-Type: application/json\r\nContent-Length: {len(b)}\r\n\r\n".encode() + b)
        time.sleep(2)
    t = time.time()
    ask("Say hi.", max_tokens=1)
    check("also while a long question is read", time.time() - t < 2, f"{time.time() - t:.2f} s")


def restart():
    """Conversations in files. The same questions go to a server that runs on, and to one that is stopped in between."""
    rules = "You are a careful helper. " + " ".join(f"Rule {i}: keep item {i} of the list in mind." for i in range(300))
    first = {"role": "user", "content": "Name ten rivers in Europe, one per line, without anything else."}
    then = {"role": "user", "content": "Write two sentences about the first one."}
    # Most programs leave out the thinking. If all is sent back, the server that runs on has read the answer already, and a file has only the
    # question. Then the answer is read in other steps, which changes the last bits of the numbers, so the next answer can differ.
    ways = ("without the thinking", "with everything")
    talks = {k: [{"role": "system", "content": f"{rules} This is the one {k}."}, first] for k in ways}

    def turn(messages):
        t, begun = time.time(), None
        stream = []
        for c in ask(messages, stream=True, max_tokens=400, stream_options={"include_usage": True}, reasoning_effort="low"):
            if has_text(c):
                begun = begun or time.time() - t
            stream.append(c)
        text, thought, reason, usage = joined(stream)
        return (text, thought), usage.prompt_tokens_details.cached_tokens, usage.prompt_tokens, round(begun or 99, 2)

    def after(one):
        return {k: talks[k] + [{"role": "assistant", "content": one[k][0][0]} | ({"reasoning_content": one[k][0][1]} if k == ways[1] else {}), then] for k in ways}

    one = {k: turn(talks[k]) for k in ways}
    two = {k: turn(after(one)[k]) for k in ways}
    check("without --keep nothing is saved", "sav" not in stop()[0])
    with tempfile.TemporaryDirectory() as tmp:
        keep = os.path.join(tmp, "keep")

        def files():
            return [os.path.join(keep, n) for n in sorted(os.listdir(keep)) if n.endswith(".talk")]

        start("--keep", keep)
        check("the answers before the restart", all(turn(talks[k])[0] == one[k][0] for k in ways))
        other = subprocess.run(["./mlx-blood-server", MODEL, "--port", "0", "--keep", keep], capture_output=True, text=True, timeout=20)
        check("a second server cannot use the folder", other.returncode == 1 and "another server" in other.stderr, other.stderr.strip()[-60:])
        check("nothing is written before the end", files() == [])
        said, took = stop()
        modes = {oct(os.stat(p).st_mode & 0o777) for p in files()} | {oct(os.stat(keep).st_mode & 0o777)}
        check("two conversations and two beginnings are saved", len(files()) == 4 and modes == {"0o600", "0o700"}, f"{sum(map(os.path.getsize, files())) / 1e9:.1f} GB in {took:.1f} s, {modes}")

        start("--keep", keep)
        got = {k: turn(after(one)[k]) for k in ways}
        for k in ways:
            check(f"{k}, the conversation goes on after a restart", got[k][1] >= one[k][2] and got[k][3] < 2, f"{got[k][1]} of {got[k][2]} tokens, first piece after {got[k][3]} s, without a restart {two[k][1]} tokens and {two[k][3]} s")
            same = got[k][0] == two[k][0]
            check(f"{k}, the answer is {'the same' if same else 'another one'}", (same or k == ways[1]) and len(got[k][0][0]) > 100, f"{len(got[k][0][0])} characters and {len(got[k][0][1])} of thinking, {got[k][0][0][:50]!r}")
        k = ways[0]
        new = turn([talks[k][0], {"role": "user", "content": "What is 2 plus 3? Reply with only the number."}])
        check("a new conversation goes on after the saved instructions", new[1] > 3000 and new[3] < 1 and "5" in new[0][0], str(new[1:]))
        stop()

        # Damage in the middle, which is found only when all is read.
        for p in files():
            with open(p, "r+b") as f:
                f.seek(os.path.getsize(p) // 2)
                b = f.read(1)
                f.seek(-1, 1)
                f.write(bytes([b[0] ^ 1]))
        start("--keep", keep, "--keep-limit", "1")
        kept = files()
        got = turn(after(one)[k])
        check("damaged files are not used", got[1] == 0 and len(got[0][0]) > 100 and "is damaged" in "".join(log), f"{len(kept)} files at the start, {got[1:]}, the answer is {'the same' if got[0] == two[k][0] else 'another one'}")
        stop()
        size = sum(map(os.path.getsize, files()))
        check("the files stay under the limit", 0 < size <= 1e9, f"{len(files())} files, {size / 1e9:.2f} GB")
    start()


def crash():
    """Conversations that are saved while the server runs: one that is not used, and those that have to leave the memory."""
    stop()

    def text(name, n):
        return [{"role": "user", "content": f"This is the text of {name}. " + " ".join(f"{name} wrote line {i} of the long list." for i in range(n)) + " Who wrote this? Reply with only the name."}]

    def wait(what, most):
        t = time.time()
        while not what() and time.time() - t < most:
            time.sleep(0.2)
        return time.time() - t

    with tempfile.TemporaryDirectory() as keep:
        def count():
            return len([n for n in os.listdir(keep) if n.endswith(".talk")])

        # 2 GB have room for the answer about tea and one of these conversations.
        start("--keep", keep, "--cache", "2")
        first = ask(text("Rosa", 900), max_tokens=5).usage.prompt_tokens
        check("a conversation in use has no file", count() == 0)
        at, other = [], []

        def more():
            for name in ("Emil", "Vera"):
                ask(text(name, 900), max_tokens=5)
                other.append((time.time(), count()))

        thread = threading.Thread(target=more)
        for c in ask("Write 2000 words about the history of tea.", stream=True, max_tokens=1000):
            if has_text(c):
                at.append(time.time())
            if len(at) == 20 and not thread.is_alive() and not other:
                thread.start()
        thread.join()
        gaps = [b - a for a, b in zip(at, at[1:])]
        took = wait(lambda: count() >= 2, 10)
        check("those that leave the memory are saved", count() >= 2, f"{count()} files, {took:.1f} s after the answers")
        # Vera needs the place of Emil, so the file of Rosa was written before. Parts of the long questions are read between the tokens too.
        check("an answer goes on meanwhile", max(gaps) < 1.5 and other[1][1] > 0 and other[1][0] < at[-1], f"longest pause {max(gaps):.2f} s, {first} tokens in each, files {other[0][1]}, {other[1][1]}")
        wait(lambda: count() >= 3, 45)
        took = time.time() - other[1][0]
        check("one that is not used for 30 s is saved", count() == 3 and 30 <= took < 45, f"after {took:.0f} s")
        server.kill()
        server.wait()
        reader.join()
        start("--keep", keep)
        back = [ask(text(n, 900), max_tokens=200) for n in ("Rosa", "Emil", "Vera")]
        check("after a crash, all go on", all(b.usage.prompt_tokens_details.cached_tokens == b.usage.prompt_tokens for b in back) and all(n in b.choices[0].message.content for n, b in zip(("Rosa", "Emil", "Vera"), back)), str([b.choices[0].message.content for b in back]))
        stop()
    start()


def speed():
    q = "Write 400 words about the history of tea."
    ask("Hi", max_tokens=1)
    rates = []
    for _ in range(3):
        s, t0 = ask(q, stream=True, max_tokens=300), None
        for c in s:
            if has_text(c):
                t0 = t0 or time.time()
        rates.append(299 / (time.time() - t0))
    own = [float(re.search(r"([\d.]+) tokens per second", subprocess.run(["./mlx-blood", "chat", MODEL, q, *DRAFT, "--temp", "0", "-n", "300"], capture_output=True, text=True).stderr)[1]) for _ in range(3)]
    check("as fast as chat", max(rates) > 0.97 * max(own), f"server {[round(r, 1) for r in rates]}, chat {own} tokens per second")


start()
try:
    for part in (answers, talk, turns, share, begin, tools, agent, long, errors, line, restart, crash, speed):
        if not PARTS or part.__name__ in PARTS:
            part()
    # After another program used the GPU, as chat in speed(), the first step takes up to 4 s, and nothing can stop a step.
    ask("Hi", max_tokens=5)
    s = ask("Write a very long story about the sea.", stream=True)
    next(s)
    t = time.time()
    server.send_signal(signal.SIGINT)
    server.wait(10)
    check("Ctrl-C ends the server during an answer", server.returncode == 0 and time.time() - t < 4, f"{time.time() - t:.1f} s, status {server.returncode}")
    # Python crashes in the garbage collector when a stream is still open at its end.
    s.close()
finally:
    server.kill()
print("".join(log[-5:]) + f"{bad} tests failed" if bad else "all of the tests pass")
sys.exit(bad > 0)
