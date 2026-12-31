#!/usr/bin/env python3
"""Build skills/session-flow/scripts/flow.py from src/flow.py and src/flowlib/.

  python3 src/build.py           write flow.py
  python3 src/build.py --check   exit 1 when flow.py is out of date (the tests run this)

The modules share one namespace, so a test or hook can patch flow.<name>. They are joined here,
once, instead of by exec() on every run, which skill scanners rightly distrust.
"""
import ast
import os
import sys

SRC = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(os.path.dirname(SRC), "skills", "session-flow", "scripts", "flow.py")
MODULES = ("base", "router", "notes", "sessions", "hooks", "commands", "admin", "tree")
MARK = "# @flowlib: build.py puts the modules of src/flowlib/ here\n"
NOTE = "# Built by src/build.py from src/flow.py and src/flowlib/. Edit those, then rebuild.\n"


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def build():
    main = read(os.path.join(SRC, "flow.py"))
    if main.count(MARK) != 1:
        sys.exit("src/flow.py must hold the @flowlib line exactly once")
    parts = [NOTE]
    for name in MODULES:
        text = read(os.path.join(SRC, "flowlib", name + ".py"))
        doc = ast.parse(text).body[0]  # each module opens with a docstring; it becomes a heading
        body = "\n".join(text.split("\n")[doc.end_lineno:]).strip("\n")
        parts.append(f"# ===== flowlib/{name}.py =====\n\n{body}\n")
    return main.replace(MARK, "\n\n".join(parts))


def main():
    text = build()
    if "--check" in sys.argv[1:]:
        if not os.path.exists(OUT) or read(OUT) != text:
            sys.exit("flow.py is out of date: run python3 src/build.py")
        return
    with open(OUT, "w", encoding="utf-8") as f:
        f.write(text)
    print("wrote", OUT)


if __name__ == "__main__":
    main()
