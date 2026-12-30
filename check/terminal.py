"""Holds conversations with `mlx-blood chat` on a pseudo terminal, with Ctrl-C, Ctrl-D, long lines, and pasted texts, and prints what the
terminal shows. What it can judge itself, it does, with "ok" or "WRONG".

Run: python3 check/terminal.py ./mlx-blood MODEL_DIR [PARTS]
PARTS is some of 1234: the conversation, a long text with a kill, long questions, and Ctrl-Z in zsh.
"""
import fcntl
import json
import os
import pty
import re
import select
import signal
import struct
import subprocess
import sys
import tempfile
import termios
import time

B, M = sys.argv[1:3]
PARTS = sys.argv[3] if len(sys.argv) > 3 else "1234"
READY = "\x1b[J> \r\x1b[2C"  # an empty prompt
class T:
    def __init__(s, *a, shell=False):
        s.pid, s.fd = pty.fork()
        if s.pid == 0: time.sleep(.2); os.environ["TERM"] = "xterm-256color"; shell and os.execv("/bin/zsh", ["zsh", "-f", "-i"]); os.execv(B, [B, "chat", M, "--temp", "0", *a])
        fcntl.ioctl(s.fd, termios.TIOCSWINSZ, struct.pack("4H", 30, 100, 0, 0)); s.before = s.mode(); os.set_blocking(s.fd, False)
        s.buf = ""; s.at = 0
    def until(s, want, limit=40):
        end = time.time() + limit
        while want not in s.buf[s.at:]:
            if time.time() > end: print("TIMEOUT waiting for", repr(want), "got", repr(s.buf[s.at:][-600:])); os.kill(s.pid, 9); sys.exit(1)
            if select.select([s.fd], [], [], .2)[0]:
                try: d = os.read(s.fd, 65536)
                except OSError: d = b""
                if not d: print("ENDED early", repr(s.buf[-600:])); sys.exit(1)
                s.buf += d.decode("utf8", "replace")
        old, s.at = s.at, s.buf.index(want, s.at) + len(want)
        return s.buf[old:s.at]
    def send(s, b):
        while b:  # reads too, or both sides could wait for each other
            r, w, _ = select.select([s.fd], [s.fd], [])
            if r: s.buf += os.read(s.fd, 65536).decode("utf8", "replace")
            if w:
                try: b = b[os.write(s.fd, b):]
                except BlockingIOError: pass
    def mode(s): return termios.tcgetattr(s.fd)[:4]
    def end(s):
        t = time.time()
        while time.time() - t < 10:
            p, st = os.waitpid(s.pid, os.WNOHANG)
            if p: return os.waitstatus_to_exitcode(st)
            if select.select([s.fd], [], [], .05)[0]:
                try: s.buf += os.read(s.fd, 65536).decode("utf8", "replace")
                except OSError: pass
        os.kill(s.pid, 9); return "did not end"
def show(name, x): print(f"--- {name}\n" + (re.sub(r"\x1b\[[0-9;?]*[A-Za-z]", "", x).replace("\r", "") if isinstance(x, str) else str(x)))
def judge(name, good): print(f"--- {name}: {'ok' if good else 'WRONG'}")
def tokens(text):
    with tempfile.NamedTemporaryFile("w", suffix=".json") as f:
        json.dump([text], f); f.flush()
        return len(json.loads(subprocess.run([B, "tokenize", M, f.name, "chat"], capture_output=True, text=True, check=True).stdout))
def read(x): return int(re.search(r"question (\d+) tokens", x)[1])
if "1" in PARTS:
    t = T(); t.until(READY)
    t.send(b"abc"); t.until("abc"); t.send(b"\x03"); show("Ctrl-C at the prompt", t.until("]\r\n")); t.until(READY)
    t.send(b"Write a 600 word story about a cat named Pontifex.\r"); t.until("Thinking"); time.sleep(1.5)
    judge("Ctrl-C is a signal during an answer, and nothing typed is shown", t.mode()[3] & (termios.ISIG | termios.ECHO | termios.ICANON) == termios.ISIG)
    t.send(b"\x03"); show("Ctrl-C in the thinking", t.until(READY)[-260:])
    t.send(b"What was the name of the cat? One word.\r"); show("follow-up", t.until(READY))
    t.send(b"List the numbers from 1 to 300, separated by spaces.\r"); t.until(" 40 "); t.send(b"\x03"); show("Ctrl-C in the answer", t.until(READY)[-200:])
    t.send(b"At which number did you stop? Reply with only the number.\r"); show("follow-up 2", t.until(READY))
    t.send(b"Write one sentence about the sea.\r"); t.until("Thinking"); t.send(b"What is 3 plus 4? Reply with only the num")
    time.sleep(.5); x = t.until("num\r"); judge("a question begun during an answer waits at the prompt", "answer" in x and "num" not in x[:x.index("answer")])
    t.send(b"ber.\r"); show("follow-up typed in two parts", t.until(READY))
    t.send(b"\x04"); show("Ctrl-D, exit code", t.end()); judge("the terminal is as before", t.mode() == t.before)
if "2" in PARTS:
    t = T("--system", "The secret word is Marwick. " + "The sky is blue. " * 1500, "--effort", "none"); t.until(READY, 30)
    t.send(b"What is the secret word?\r"); time.sleep(3); t.send(b"\x03"); show("Ctrl-C while reading", t.until(READY, 60))
    t.send(b"What is the secret word? One word.\r"); show("follow-up 3", t.until(READY, 90))
    os.kill(t.pid, signal.SIGTERM); show("exit code after a kill", t.end()); judge("the terminal is as before", t.mode() == t.before)
if "3" in PARTS:
    line = "Zwölf Boxkämpfer jagen Viktor 漢字 😀 quer. " * 60 + "What language is this?"
    t = T("-n", "3"); t.until(READY, 30); t.send(line.encode() + b"\r"); judge(f"a line of {len(line.encode())} bytes arrives whole", read(t.until(READY, 60)) == tokens(line))
    t.send(b"\x04"); t.end()
    text = "".join(f"{i}: def f{i}(x):\n\treturn x + {i}  # ä\n\n" for i in range(300)) + "What does f7 return?"
    t = T("-n", "3"); t.until(READY, 30); t.send(b"\x1b[200~" + text.replace("\n", "\r").encode() + b"\x1b[201~"); t.send(b"\r")
    judge(f"a pasted text of {text.count(chr(10)) + 1} lines is one question", read(t.until(READY, 60)) == tokens(text)); t.send(b"\x04"); t.end()
if "4" in PARTS:
    t = T(shell=True); time.sleep(.5); t.send(f"PS1='SH: '; '{B}' chat '{M}' --temp 0\r".encode()); t.until(READY)
    t.send(b"What is 2 plus "); t.until("plus ")
    for _ in range(3): t.send(b"\x1a"); t.until("SH: "); t.send(b"echo in-shell\r"); t.until("in-shell\r\n"); t.until("SH: "); t.send(b"fg\r"); t.until("What is 2 plus ")
    t.send(b"3? Reply with only the number.\r"); show("a question that Ctrl-Z stopped 3 times", t.until(READY)); t.send(b"\x04"); t.until("SH: "); t.send(b"exit\r"); t.end()
