"""Holds two conversations with `mlx-blood chat` on a pseudo terminal, with Ctrl-C and Ctrl-D, and prints what the terminal shows.

Run: python3 check/terminal.py ./mlx-blood MODEL_DIR
"""
import os
import pty
import re
import select
import sys
import time

B, M = sys.argv[1:]
class T:
    def __init__(s, *a):
        s.pid, s.fd = pty.fork()
        if s.pid == 0: os.execv(B, [B, "chat", M, "--temp", "0", *a])
        s.buf = ""; s.t = time.time()
    def until(s, want, limit=40):
        end = time.time() + limit; start = len(s.buf)
        while want not in s.buf[start:]:
            if time.time() > end: print("TIMEOUT waiting for", repr(want), "got", repr(s.buf[start:][-600:])); os.kill(s.pid, 9); sys.exit(1)
            if select.select([s.fd], [], [], .2)[0]:
                try: d = os.read(s.fd, 65536)
                except OSError: d = b""
                if not d: print("ENDED early", repr(s.buf[-600:])); sys.exit(1)
                s.buf += d.decode("utf8", "replace")
        return s.buf[start:]
    def send(s, b): os.write(s.fd, b)
    def end(s):
        t = time.time()
        while time.time() - t < 10:
            p, st = os.waitpid(s.pid, os.WNOHANG)
            if p: return os.waitstatus_to_exitcode(st)
            if select.select([s.fd], [], [], .05)[0]:
                try: s.buf += os.read(s.fd, 65536).decode("utf8", "replace")
                except OSError: pass
        os.kill(s.pid, 9); return "did not end"
def show(name, x): print(f"--- {name}\n" + (re.sub(r"\x1b\[\d*m", "", x) if isinstance(x, str) else str(x)))
t = T(); t.until("> ")
t.send(b"abc\x03"); show("Ctrl-C at the prompt", t.until("\n> "))
t.send(b"Write a 600 word story about a cat named Pontifex.\n"); t.until("Thinking"); time.sleep(1.5)
t.send(b"\x03"); show("Ctrl-C in the thinking", t.until("\n> ")[-260:])
t.send(b"What was the name of the cat? One word.\n"); show("follow-up", t.until("\n> "))
t.send(b"List the numbers from 1 to 300, separated by spaces.\n"); t.until(" 40 "); t.send(b"\x03"); show("Ctrl-C in the answer", t.until("\n> ")[-200:])
t.send(b"At which number did you stop? Reply with only the number.\n"); show("follow-up 2", t.until("\n> "))
t.send(b"\x04"); show("Ctrl-D, exit code", t.end())
t = T("--system", "The secret word is Marwick. " + "The sky is blue. " * 1500, "--effort", "none"); t.until("> ", 30)
t.send(b"What is the secret word?\n"); time.sleep(3); t.send(b"\x03"); show("Ctrl-C while reading", t.until("\n> ", 60))
t.send(b"What is the secret word? One word.\n"); show("follow-up 3", t.until("\n> ", 90)); t.send(b"\x04"); show("exit code", t.end())
