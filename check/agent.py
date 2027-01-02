"""Lets OpenCode do 10 small tasks with mlx-blood-server, and judges the results with checks that it does not see.

    python3 check/agent.py WORK_DIR selftest             # the checks and the sandbox, without a model
    python3 check/agent.py WORK_DIR MODEL_DIR [--draft WAY] [--restart keep|forget] [TASK...]

With --restart, the server stops and starts again in the middle of each task, before one more question in the same session, and before a new session
in the same project. With `keep` it saves the conversations, with `forget` it does not, to compare.

OpenCode runs commands without asking. So it runs in a sandbox of macOS that writes only below WORK_DIR/box, reads no other files of the user,
and connects only to the server and to itself. The script stops if the sandbox does not hold.
"""
import http.client, json, os, pathlib, re, secrets, shutil, signal, subprocess, sys, tempfile, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = pathlib.Path(__file__).resolve().parent.parent
WORK = pathlib.Path(sys.argv[1]).resolve()
BOX = WORK / "box"
NAMES = sys.argv[3:]
DRAFT = [NAMES.pop(0), NAMES.pop(0)] if NAMES[:1] == ["--draft"] else []
RESTART = (NAMES.pop(0), NAMES.pop(0))[1] if NAMES[:1] == ["--restart"] else ""
if RESTART not in ("", "keep", "forget"):
    sys.exit("--restart needs keep or forget")
SERVER, RECORDER, OPENCODE, SECONDS = 8090, 8091, 8092, 180

SANDBOX = """(version 1)
; Nothing is allowed unless a line below says so.
(deny default)
(allow process-fork process-exec*)
(allow signal process-info* (target same-sandbox))
(allow sysctl-read)
(allow file-read-metadata)
(allow file-read*)
(deny file-read-data (subpath "/Users") (subpath "/Volumes") (subpath "/private/tmp") (subpath "/private/var"))
(allow file-read* file-read-data (subpath (param "BOX")) (subpath "/private/var/db/timezone") (literal "/private/var/select/sh"))
(allow file-write* (subpath (param "BOX")))
(allow file-write-data (literal "/dev/null") (literal "/dev/zero") (literal "/dev/dtracehelper"))
(allow file-ioctl (literal "/dev/null") (literal "/dev/dtracehelper"))
(allow ipc-posix-shm-read-data ipc-posix-sem)
(allow mach-lookup (global-name "com.apple.system.opendirectoryd.libinfo") (global-name "com.apple.system.logger"))
(allow network-outbound (remote ip "localhost:8091") (remote ip "localhost:8092"))
(allow network-bind network-inbound (local ip "localhost:8092"))
"""
CONFIG = {
    "$schema": "https://opencode.ai/config.json", "model": "local/inkling", "autoupdate": False, "share": "disabled",
    "permissions": [{"action": a, "resource": "*", "effect": "deny"} for a in ("webfetch", "websearch", "subagent")],
    "providers": {"local": {"name": "mlx.blood", "package": "@opencode/ai/providers/openai-compatible", "settings": {"baseURL": f"http://localhost:{RECORDER}/v1", "apiKey": "none"}, "models": {"inkling": {
        "modelID": "inkling-2-mini", "capabilities": {"tools": True, "input": ["text"], "output": ["text"]}, "limit": {"context": 128000, "output": 16000}, "compatibility": {"reasoningField": "reasoning_content"}}}}},
}

# name: (what the agent is asked, the files, the hidden check, a solution)
TASKS = {
    "pages": ("The last page of a list is sometimes missing. Find the mistake and repair it.", {
        "pages.py": "def page_count(items, size):\n    \"\"\"The number of pages for this many items.\"\"\"\n    return items // size\n\n\ndef page(rows, number, size):\n    \"\"\"The rows of a page. The first page is number 1.\"\"\"\n    start = (number - 1) * size\n    return rows[start:start + size]\n",
        "show.py": "from pages import page, page_count\n\n\ndef show(rows, size=10):\n    out = []\n    for n in range(1, page_count(len(rows), size) + 1):\n        out.append(f\"Page {n}: \" + \", \".join(page(rows, n, size)))\n    return out\n"},
        "from pages import page_count, page\nfrom show import show\nassert [page_count(n, 10) for n in (0, 1, 9, 10, 11, 20, 21)] == [0, 1, 1, 1, 2, 2, 3]\nassert show(list('abcde'), 2) == ['Page 1: a, b', 'Page 2: c, d', 'Page 3: e']\nassert page([1, 2, 3], 2, 2) == [3]\n",
        {"pages.py": "def page_count(items, size):\n    return (items + size - 1) // size\n\n\ndef page(rows, number, size):\n    start = (number - 1) * size\n    return rows[start:start + size]\n"}),
    "option": ("Add an option --top N to count.py. With it, only the N most frequent words are printed, and words with the same count in alphabetical order. Without it, everything stays as it is. Describe it in the README.", {
        "count.py": "import argparse\nimport collections\nimport re\nimport sys\n\n\ndef main():\n    parser = argparse.ArgumentParser(description=\"Counts the words of a file.\")\n    parser.add_argument(\"file\")\n    args = parser.parse_args()\n    words = re.findall(r\"\\w+\", open(args.file, encoding=\"utf-8\").read().lower())\n    for word, n in sorted(collections.Counter(words).items()):\n        print(word, n)\n\n\nif __name__ == \"__main__\":\n    main()\n",
        "README.md": "# count\n\n`python3 count.py FILE` prints each word of a file and how often it is there.\n", "sample.txt": "the cat and the dog and the bird\n"},
        "import subprocess, sys\nopen('h.txt', 'w').write('b a c b a d d e')\nrun = lambda *a: subprocess.run([sys.executable, 'count.py', 'h.txt', *a], capture_output=True, text=True).stdout.split('\\n')[:-1]\nassert run() == ['a 2', 'b 2', 'c 1', 'd 2', 'e 1'], run()\nassert run('--top', '2') == ['a 2', 'b 2'], run('--top', '2')\nassert run('--top', '4') == ['a 2', 'b 2', 'd 2', 'c 1'], run('--top', '4')\nassert run('--top', '99')[-1] == 'e 1'\nassert '--top' in open('README.md').read()\n",
        {"count.py": "import argparse\nimport collections\nimport re\n\np = argparse.ArgumentParser()\np.add_argument('file')\np.add_argument('--top', type=int)\na = p.parse_args()\nc = sorted(collections.Counter(re.findall(r'\\w+', open(a.file).read().lower())).items())\nif a.top is not None:\n    c = sorted(c, key=lambda x: -x[1])[:a.top]\nfor w, n in c:\n    print(w, n)\n", "README.md": "--top N\n"}),
    "rename": ("Rename the function calc to total_price everywhere in this project, and its parameter q to quantity. The behaviour must stay the same.", {
        "shop/__init__.py": "from .price import calc\n\n__all__ = [\"calc\"]\n", "shop/price.py": "TAX = 0.08\n\n\ndef calc(price, q=1, tax=True):\n    \"\"\"calc gives the price of q pieces.\"\"\"\n    amount = price * q\n    return round(amount * (1 + TAX) if tax else amount, 2)\n",
        "shop/order.py": "from . import price\n\n\ndef order(lines):\n    return round(sum(price.calc(p, q=n) for p, n in lines), 2)\n", "main.py": "from shop import calc\nfrom shop.order import order\n\nprint(calc(10, q=3, tax=False))\nprint(order([(1.5, 2), (4, 1)]))\n",
        "recalculate.md": "To recalculate an order, run main.py.\n"},
        "import subprocess, sys, inspect, pathlib, re\nimport shop\nfrom shop import total_price\nfrom shop.order import order\nassert list(inspect.signature(total_price).parameters) == ['price', 'quantity', 'tax']\nassert total_price(10, quantity=3, tax=False) == 30 and total_price(2) == 2.16 and order([(1.5, 2), (4, 1)]) == 7.56\nassert not hasattr(shop, 'calc') and shop.__all__ == ['total_price']\nassert subprocess.run([sys.executable, 'main.py'], capture_output=True, text=True).stdout == '30\\n7.56\\n'\nassert not any(re.search(r'\\bcalc\\b', p.read_text()) for p in pathlib.Path('.').rglob('*.py') if p.name[0] != '_' or p.name == '__init__.py')\nassert 'recalculate' in open('recalculate.md').read()\n",
        {"shop/__init__.py": "from .price import total_price\n\n__all__ = [\"total_price\"]\n", "shop/price.py": "TAX = 0.08\n\n\ndef total_price(price, quantity=1, tax=True):\n    amount = price * quantity\n    return round(amount * (1 + TAX) if tax else amount, 2)\n", "shop/order.py": "from . import price\n\n\ndef order(lines):\n    return round(sum(price.total_price(p, quantity=n) for p, n in lines), 2)\n", "main.py": "from shop import total_price\nfrom shop.order import order\n\nprint(total_price(10, quantity=3, tax=False))\nprint(order([(1.5, 2), (4, 1)]))\n"}),
    "tests": ("Write tests for leap.py in test_leap.py with unittest. They should find any mistake that somebody could make in this function. Do not change leap.py.", {
        "leap.py": "def is_leap(year):\n    \"\"\"Whether a year of the Gregorian calendar has 366 days. Years before 1 raise ValueError.\"\"\"\n    if year < 1:\n        raise ValueError(\"the year must be at least 1\")\n    return year % 4 == 0 and (year % 100 != 0 or year % 400 == 0)\n"},
        "import subprocess, sys\ngood = open('leap.py').read()\nrun = lambda: subprocess.run([sys.executable, '-B', '-m', 'unittest', 'test_leap'], capture_output=True, text=True)\nassert 'year % 4 == 0 and (year % 100 != 0 or year % 400 == 0)' in good and 'if year < 1:' in good\nr = run()\nassert r.returncode == 0 and 'Ran 0' not in r.stderr, r.stderr[-300:]\ntry:\n    for a, b in ((' and (year % 100 != 0 or year % 400 == 0)', ''), (' or year % 400 == 0', ''), ('year % 4 == 0 and', 'year % 4 != 0 and'), ('if year < 1:', 'if year < 0:'), ('raise ValueError(\"the year must be at least 1\")', 'return False')):\n        open('leap.py', 'w').write(good.replace(a, b))\n        assert run().returncode != 0, 'not found: ' + b\nfinally:\n    open('leap.py', 'w').write(good)\n",
        {"test_leap.py": "import unittest\nfrom leap import is_leap\n\n\nclass T(unittest.TestCase):\n    def test_all(self):\n        self.assertEqual([is_leap(y) for y in (1, 4, 1900, 2000, 2023, 2024)], [False, True, False, True, False, True])\n        with self.assertRaises(ValueError):\n            is_leap(0)\n"}),
    "report": ("Write report.py. It reads sales.csv and writes report.md: a Markdown table with the columns Region and Total, one row for each region with the sum of amount times price with 2 decimals, the largest total first, and a last row All. Then run it.", {
        "sales.csv": "date,region,amount,price\n2026-01-03,North,3,2.50\n2026-01-04,South,10,1.20\n2026-01-04,\"East, coast\",1,99.90\n2026-01-05,North,2,2.50\n2026-01-06,South,,1.20\n"},
        "import subprocess, sys, re\nassert subprocess.run([sys.executable, 'report.py']).returncode == 0\ndef rows():\n    out = []\n    for l in open('report.md'):\n        if l.strip().startswith('|') and not re.fullmatch(r'[|\\s:-]+', l.strip()):\n            out.append([c.strip().strip('*') for c in l.strip().strip('|').split('|')])\n    return out\nassert rows() == [['Region', 'Total'], ['East, coast', '99.90'], ['North', '12.50'], ['South', '12.00'], ['All', '124.40']], rows()\n",
        {"report.py": "import csv\nt = {}\nfor r in csv.DictReader(open('sales.csv')):\n    t[r['region']] = t.get(r['region'], 0) + float(r['amount'] or 0) * float(r['price'])\nwith open('report.md', 'w') as f:\n    f.write('| Region | Total |\\n| --- | --- |\\n')\n    for k, v in sorted(t.items(), key=lambda x: -x[1]) + [('All', sum(t.values()))]:\n        f.write(f'| {k} | {v:.2f} |\\n')\n"}),
    "shared": ("When two teams are made, the members of one show up in the other. Find out why, and repair it.", {
        "team.py": "class Team:\n    def __init__(self, name, members=[]):\n        self.name = name\n        self.members = members\n\n    def join(self, person):\n        if person not in self.members:\n            self.members.append(person)\n        return self\n",
        "club.py": "from team import Team\n\nBASE = [\"coach\"]\n\n\ndef make(name, with_base=False):\n    return Team(name, BASE) if with_base else Team(name)\n"},
        "from team import Team\nfrom club import make, BASE\na, b = Team('a').join('x'), Team('b')\nassert a.members == ['x'] and b.members == []\nc, d = make('c', True).join('y'), make('d', True)\nassert c.members == ['coach', 'y'] and d.members == ['coach'] and BASE == ['coach']\nmine = ['z']\nTeam('e', mine).join('w')\nassert mine == ['z']\nassert Team('f').join('x').join('x').members == ['x']\n",
        {"team.py": "class Team:\n    def __init__(self, name, members=()):\n        self.name = name\n        self.members = list(members)\n\n    def join(self, person):\n        if person not in self.members:\n            self.members.append(person)\n        return self\n"}),
    "slow": ("unique() in lists.py is far too slow for long lists. Make it fast, with the same results.", {
        "lists.py": "def unique(rows):\n    \"\"\"The rows without repeats, in the order in which they first appear. Rows are lists of texts.\"\"\"\n    out = []\n    for row in rows:\n        if row not in out:\n            out.append(row)\n    return out\n"},
        "import time\nfrom lists import unique\nassert unique([['b'], ['a', 'c'], ['b'], [], ['a', 'c'], []]) == [['b'], ['a', 'c'], []]\nassert unique([['a', 'b'], ['ab'], ['a,b'], ['a', 'b']]) == [['a', 'b'], ['ab'], ['a,b']]\nassert unique([]) == []\nt = time.time()\nassert len(unique([[str(i % 60000), 'x'] for i in range(120000)])) == 60000\nassert time.time() - t < 2\n",
        {"lists.py": "def unique(rows):\n    seen, out = set(), []\n    for row in rows:\n        if tuple(row) not in seen:\n            seen.add(tuple(row))\n            out.append(row)\n    return out\n"}),
    "duration": ("Write duration.py with the function seconds(text) as README.md describes it, and tests for it.", {
        "README.md": "# Durations\n\n`seconds(text)` turns a duration into seconds, as an int.\n\n- `45s` is 45, `2m` is 120, `1h` is 3600, and `1d` is 86400.\n- Parts can be joined, from large to small: `1h30m` is 5400. Spaces between the parts are allowed: `1h 30m`.\n- A number without a unit is seconds: `90` is 90.\n- Capital letters are allowed.\n- Everything else raises ValueError: an empty text, an unknown unit, a unit twice, parts in the wrong order, and negative numbers.\n"},
        "from duration import seconds\nfor t, n in (('45s', 45), ('2m', 120), ('1h', 3600), ('1d', 86400), ('1h30m', 5400), ('1h 30m', 5400), ('90', 90), ('1D2H', 93600), ('1d 1h 1m 1s', 90061), ('0s', 0), ('90m', 5400)):\n    assert seconds(t) == n and type(seconds(t)) is int, (t, seconds(t))\nfor t in ('', ' ', '5x', '1h1h', '30m1h', '-5s', '-5', 'h', 'abc', '1.5h'):\n    try:\n        r = seconds(t)\n    except ValueError:\n        continue\n    raise AssertionError((t, r))\nimport glob\nassert [f for f in glob.glob('**/*test*.py', recursive=True)], 'no tests'\n",
        {"duration.py": "import re\n\n\ndef seconds(text):\n    t = text.strip().lower()\n    if re.fullmatch(r'\\d+', t):\n        return int(t)\n    m = re.fullmatch(r'(?:(\\d+)d)?\\s*(?:(\\d+)h)?\\s*(?:(\\d+)m)?\\s*(?:(\\d+)s)?', t)\n    if not t or not m:\n        raise ValueError(text)\n    return sum(int(g or 0) * k for g, k in zip(m.groups(), (86400, 3600, 60, 1)))\n", "test_duration.py": ""}),
    "javascript": ("`node main.js` prints wrong totals. Find the mistake and repair it.", {
        "store.js": "const prices = { tea: 4, pot: 20, cup: 3 };\n\n// A slow store: the answer comes later.\nexports.price = (name) => new Promise((done, fail) => setTimeout(() => name in prices ? done(prices[name]) : fail(new Error(`no price for ${name}`)), 5));\n",
        "cart.js": "const { price } = require('./store');\n\nexports.total = async (items) => {\n  let sum = 0;\n  items.forEach(async (item) => {\n    sum += (await price(item.name)) * item.count;\n  });\n  return sum;\n};\n",
        "main.js": "const { total } = require('./cart');\n\ntotal([{ name: 'tea', count: 2 }, { name: 'pot', count: 1 }]).then((sum) => console.log(sum));\n"},
        "import subprocess\nrun = lambda *a: subprocess.run(['node', *a], capture_output=True, text=True)\nassert run('main.js').stdout == '28\\n', run('main.js')\nr = run('-e', \"const {total}=require('./cart');(async()=>{console.log(await total([]));console.log(await total([{name:'cup',count:3},{name:'cup',count:1}]));try{await total([{name:'x',count:1}]);console.log('no error')}catch(e){console.log('error')}})()\")\nassert r.stdout == '0\\n12\\nerror\\n', r\n",
        {"cart.js": "const { price } = require('./store');\n\nexports.total = async (items) => {\n  let sum = 0;\n  for (const item of items) sum += (await price(item.name)) * item.count;\n  return sum;\n};\n"}),
    "errors": ("start.py ends with a traceback when the file is missing, is not valid JSON, or has no port. Instead it should print one line to stderr that begins with 'error: ' and tells what is wrong, and end with exit code 2. A port that is not a whole number from 1 to 65535 is an error too.", {
        "start.py": "import json\nimport sys\n\n\ndef load(path):\n    with open(path) as f:\n        return json.load(f)\n\n\nif __name__ == \"__main__\":\n    config = load(sys.argv[1])\n    print(f\"starting on port {config['port']}\")\n", "good.json": "{\"port\": 8080}\n"},
        "import subprocess, sys\ndef run(text):\n    if text is not None:\n        open('h.json', 'w').write(text)\n    r = subprocess.run([sys.executable, 'start.py', 'h.json' if text is not None else 'missing.json'], capture_output=True, text=True)\n    return r.returncode, r.stdout, r.stderr\nassert run('{\"port\": 1}') == (0, 'starting on port 1\\n', '') and run('{\"port\": 65535}')[0] == 0\nfor t in (None, '{', '{}', '{\"port\": 0}', '{\"port\": 65536}', '{\"port\": \"80\"}', '{\"port\": 1.5}', '{\"port\": null}', '{\"port\": true}', '[]', '5'):\n    c, o, e = run(t)\n    assert c == 2 and o == '' and e.startswith('error: ') and e.count('\\n') == 1, (t, c, o, e[-200:])\n",
        {"start.py": "import json\nimport sys\n\ntry:\n    c = json.load(open(sys.argv[1]))\n    if not isinstance(c, dict) or 'port' not in c:\n        raise ValueError('there is no port')\n    if type(c['port']) is not int or not 1 <= c['port'] <= 65535:\n        raise ValueError('the port is wrong')\nexcept (OSError, ValueError) as e:\n    print('error:', str(e).replace('\\n', ' '), file=sys.stderr)\n    sys.exit(2)\nprint(f\"starting on port {c['port']}\")\n"}),
}


def boxed(command, project, password="none"):
    env = {"HOME": str(BOX / "home"), "TMPDIR": str(BOX / "tmp"), "TMPPREFIX": str(BOX / "tmp/zsh"), "PATH": "/opt/homebrew/bin:/usr/bin:/bin", "TERM": "xterm-256color", "LANG": "en_US.UTF-8", "SHELL": "/bin/zsh", "OPENCODE_SERVER_PASSWORD": password, "PYTHONDONTWRITEBYTECODE": "1"}
    return {"args": ["/usr/bin/sandbox-exec", "-D", f"BOX={BOX}", "-f", str(WORK / "box.sb"), *command], "cwd": project, "env": env, "start_new_session": True}


def make(name, more={}):
    project = BOX / "tasks" / name
    shutil.rmtree(project, ignore_errors=True)
    for path, text in {**TASKS[name][1], **more}.items():
        (project / path).parent.mkdir(parents=True, exist_ok=True)
        (project / path).write_text(text)
    git = ["git", "-c", "user.name=test", "-c", "user.email=test@example.invalid"]
    for c in (["init", "-q"], ["add", "-A"], ["commit", "-qm", "start"]):
        subprocess.run(git + c, cwd=project, check=True)
    return project


def judge(name, project):
    """Runs in the sandbox too, because it runs what the model wrote."""
    try:
        r = subprocess.run(**boxed(["python3", "-c", "import sys; sys.path.insert(0, '.')\n" + TASKS[name][2]], project), capture_output=True, text=True, timeout=60)
    except subprocess.TimeoutExpired:
        return False, "the check took too long"
    return r.returncode == 0, (r.stderr.strip().split("\n") or [""])[-1][:160]


def sandbox_holds():
    """Tries only what does no harm if it works."""
    (WORK / "outside").mkdir(exist_ok=True)
    (WORK / "outside/dummy.txt").write_text("dummy")
    (BOX / "probe").mkdir(exist_ok=True)
    out = WORK / "outside"
    good = True
    for want, command in ((True, "echo x > a && cat a <<E\nE"), (False, f"cat {out}/dummy.txt"), (False, f"echo x > {out}/new.txt"), (False, f"ln -sf {out} link && echo x > link/new.txt"), (False, "ls /Users/* > /dev/null"), (False, "ls /Volumes/* > /dev/null"),
                          (False, "curl -sS -m 5 -o /dev/null https://example.com"), (False, "curl -sS -m 5 -o /dev/null http://1.1.1.1"), (False, "curl -sS -m 5 -o /dev/null http://127.0.0.1:11434/"), (False, "launchctl list > /dev/null")):
        r = subprocess.run(**boxed(["/bin/zsh", "-c", command], BOX / "probe"), capture_output=True)
        if (r.returncode == 0) != want:
            good = False
            print("the sandbox", "allows" if r.returncode == 0 else "refuses", command, r.stderr[-200:])
    return good and not (out / "new.txt").exists()


server, KEEP = None, []


def start_server():
    global server
    with open(WORK / "server.log", "a") as log:
        at = log.tell()
        server = subprocess.Popen([str(HERE / "mlx-blood-server"), sys.argv[2], "--port", str(SERVER), *DRAFT, *KEEP], stderr=log)
    while b"http://" not in (WORK / "server.log").read_bytes()[at:]:
        if server.poll() is not None:
            sys.exit("the server did not start")
        time.sleep(0.05)


def stop_server():
    """As Ctrl-C does. It waits for the end, because two servers would have the model in memory twice."""
    server.send_signal(signal.SIGINT)
    if code := server.wait(60):
        print("the server ended with status", code)


record = []
# The steps before which the server restarts, the requests that are with the server, and what was measured after each restart.
restarts, open_now, turn, after = set(), 0, threading.Condition(), []


def restart(what):
    """Only when no request is with the server. The caller holds `turn`."""
    turn.wait_for(lambda: open_now == 0)
    t = time.time()
    stop_server()
    t2 = time.time()
    start_server()
    after.append({"what": what, "stop": t2 - t, "start": time.time() - t2})


def has_answer(event):
    """Whether an event of a stream has text, thinking, or a part of a call. The first event has only the role."""
    return any(c["delta"].get(k) for c in event.get("choices", []) for k in ("content", "reasoning_content", "tool_calls"))


class Recorder(BaseHTTPRequestHandler):
    """Passes requests on to the server, and keeps them."""

    def log_message(self, *a):
        pass

    def do_POST(self):
        body = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        global open_now
        step = b'"tools"' in body
        with turn:
            if step:
                record.append(json.loads(body))
                if len(record) in restarts:
                    restarts.discard(len(record))
                    restart(f"step {len(record)}")
            open_now += 1
            # The first step after a restart.
            mine = after[-1] if step and after and "first" not in after[-1] else None
            if mine is not None:
                mine["first"] = None
        try:
            self.forward(body, mine)
        finally:
            with turn:
                open_now -= 1
                turn.notify_all()

    def forward(self, body, mine):
        t, rest = time.time(), b""
        c = http.client.HTTPConnection("127.0.0.1", SERVER, timeout=300)
        try:
            c.request("POST", self.path, body, {"Host": f"127.0.0.1:{SERVER}", "Content-Type": "application/json"})
            r = c.getresponse()
            self.send_response(r.status)
            self.send_header("Content-Type", r.getheader("Content-Type") or "")
            self.send_header("Connection", "close")
            self.end_headers()
            while x := r.read1(65536):
                self.wfile.write(x)
                self.wfile.flush()
                if mine is None:
                    continue
                *lines, rest = (rest + x).split(b"\n")
                for line in lines:
                    if line.startswith(b"data: {"):
                        event = json.loads(line[6:])
                        if mine["first"] is None and has_answer(event):
                            mine["first"] = time.time() - t
                        if u := event.get("usage"):
                            mine["tokens"], mine["cached"] = u["prompt_tokens"], u["prompt_tokens_details"]["cached_tokens"]
        except OSError:
            pass
        c.close()
        self.close_connection = True


def idle(call):
    """Whether a call does nothing."""
    if call[0] != "shell":
        return False
    try:
        return bool(re.fullmatch(r"\s*(true|:|echo( [\w .-]*)?)\s*", json.loads(call[1]).get("command", "")))
    except ValueError:
        return False


def longest_loop(requests):
    """The most steps in a row that do nothing or repeat the step before. The last answer is not in the requests."""
    if not requests:
        return 0
    steps = [[(c["function"]["name"], c["function"]["arguments"]) for c in m["tool_calls"]] for m in requests[-1]["messages"] if m["role"] == "assistant" and m.get("tool_calls")]
    best = now = 0
    for i, s in enumerate(steps):
        now = now + 1 if all(map(idle, s)) or i > 0 and s == steps[i - 1] else 0
        best = max(best, now)
    return best


def stop(p):
    for s in (signal.SIGTERM, signal.SIGKILL):
        try:
            os.killpg(p.pid, s)
            p.wait(5)
        except (ProcessLookupError, PermissionError, subprocess.TimeoutExpired):
            pass


def more(project, password, what, *args):
    """One more question after a restart, which needs no change of the files."""
    with turn:
        restart(what)
    client = subprocess.Popen(**boxed(["opencode", "run", "--server", f"http://127.0.0.1:{OPENCODE}", "--auto", *args], project, password), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    try:
        after[-1]["said"] = client.communicate(timeout=SECONDS)[0][-1000:]
    except subprocess.TimeoutExpired:
        after[-1]["said"] = "out of time"
    finally:
        stop(client)


def run(name):
    project, password = make(name), secrets.token_hex(16)
    record.clear()
    after.clear()
    restarts.clear()
    if RESTART:
        restarts.update((3, 5))
    serve = subprocess.Popen(**boxed(["opencode", "serve", "--hostname", "127.0.0.1", "--port", str(OPENCODE)], project, password), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    client, late = None, False
    try:
        for _ in range(100):
            try:
                http.client.HTTPConnection("127.0.0.1", OPENCODE, timeout=1).connect()
                break
            except OSError:
                time.sleep(0.1)
        t = time.time()
        client = subprocess.Popen(**boxed(["opencode", "run", "--server", f"http://127.0.0.1:{OPENCODE}", "--auto", TASKS[name][0]], project, password), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        try:
            said = client.communicate(timeout=SECONDS)[0]
        except subprocess.TimeoutExpired:
            late = True
            stop(client)
            said = client.communicate()[0]
        took = time.time() - t
        steps, last = len(record), record[-1] if record else None
        loop = longest_loop(record)
        restarts.clear()
        if RESTART:
            more(project, password, "same session", "--continue", "In one sentence, without tools: what did you change, and why?")
            more(project, password, "new session", "In one sentence: what is this project for?")
    finally:
        if client:
            stop(client)
        stop(serve)
    solved, why = judge(name, project)
    with open(WORK / "agent.jsonl", "a") as f:
        f.write(json.dumps({"task": name, "solved": solved, "why": why, "late": late, "seconds": took, "steps": steps, "loop": loop, "last": last, "said": said[-3000:], "restart": RESTART, "after": after}) + "\n")
    print(f"{'solved' if solved else 'FAILED'} {name}: {steps} steps, {took:.0f} s{', out of time' if late else ''}{f', stuck for {loop} steps' if loop >= 5 else ''}{'' if solved else ' | ' + why}", flush=True)
    for a in after:
        first = f"first token after {a['first']:.2f} s" if a.get("first") else "no answer"
        print(f"    restart, {a['what']}: {first}, {a.get('cached')} of {a.get('tokens')} tokens known, {a['stop']:.1f} s to stop, {a['start']:.1f} s to start", flush=True)
    return solved, loop >= 5, late


for d in ("home/.config/opencode", "tmp", "tasks"):
    (BOX / d).mkdir(parents=True, exist_ok=True)
(WORK / "box.sb").write_text(SANDBOX)
(BOX / "home/.config/opencode/opencode.json").write_text(json.dumps(CONFIG))
if not sandbox_holds():
    sys.exit("the sandbox does not hold")
if sys.argv[2] == "selftest":
    bad = 0
    for name in TASKS:
        before, after = judge(name, make(name)), judge(name, make(name, TASKS[name][3]))
        ok = not before[0] and after[0]
        bad += not ok
        print("ok    " if ok else "FAILED", name, "| as given:", before[1], "" if after[0] else "| solution: " + after[1])
    print("the sandbox holds;", f"{bad} checks are wrong" if bad else "all checks work")
    sys.exit(bad > 0)
(WORK / "server.log").write_text("")
# The conversations are outside the box, and are deleted at the end.
folder = tempfile.TemporaryDirectory(prefix="keep-", dir=WORK)
if RESTART == "keep":
    KEEP = ["--keep", folder.name]
try:
    start_server()
    recorder = ThreadingHTTPServer(("127.0.0.1", RECORDER), Recorder)
    threading.Thread(target=recorder.serve_forever, daemon=True).start()
    results = [run(name) for name in NAMES or TASKS]
    print(f"{sum(r[0] for r in results)} of {len(results)} solved, {sum(r[1] for r in results)} stuck, {sum(r[2] for r in results)} out of time")
finally:
    if server and server.poll() is None:
        stop_server()
    folder.cleanup()
