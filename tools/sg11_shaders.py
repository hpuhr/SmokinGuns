#!/usr/bin/env python3
"""Put the Daemon versions of 1.1 shaders (tools/sg11_shaders.shader) into copies of 1.1's script files.

    tools/sg11_shaders.py SG_PAK0 SCRIPTS_DIR

Daemon reads one shader name from whichever script file it lists first, in no fixed order, so a second
definition in another file doesn't reliably win. A file of the same name in a package loaded earlier
does: sgpx loads before its dependency sg-pak0. So this writes scripts/<file>.shader of 1.1 with the
replaced shaders into SCRIPTS_DIR (the sgpx package's scripts/), only when the text changed.
run-sgpx.sh links calls it; the written files are build products, ignored by git.
"""
import re, sys, zipfile
from pathlib import Path

OVERRIDES = Path(__file__).resolve().with_suffix(".shader")
HEADER = ("// Smokin' Guns 1.1's {name} with the shaders of tools/sg11_shaders.shader in Daemon's terms,\n"
          "// written by tools/sg11_shaders.py (run-sgpx.sh links). Don't edit: edit those.\n\n")


def blocks(text):
    """(name, start, end) of each top-level shader in text; end is after its closing brace"""
    out, i, n = [], 0, len(text)
    while i < n:
        if text.startswith("//", i):
            i = text.find("\n", i) + 1 or n
            continue
        if text.startswith("/*", i):
            i = text.find("*/", i) + 2 if text.find("*/", i) >= 0 else n
            continue
        m = re.compile(r"[^\s{}]+").match(text, i)
        if not m:
            i += 1
            continue
        name, start = m.group(), m.start()
        j = m.end()
        while j < n and (text[j].isspace() or text.startswith("//", j)):
            j = text.find("\n", j) + 1 if text.startswith("//", j) else j + 1
        if j >= n or text[j] != "{":
            i = m.end()
            continue
        depth = 0
        while j < n:
            if text.startswith("//", j):
                j = text.find("\n", j) + 1 or n
                continue
            if text[j] == "{":
                depth += 1
            elif text[j] == "}":
                depth -= 1
                if depth == 0:
                    break
            j += 1
        out.append((name, start, j + 1))
        i = j + 1
    return out


def main():
    pak, outdir = sys.argv[1], Path(sys.argv[2])
    text = OVERRIDES.read_text()
    new = {name.lower(): text[s:e] for name, s, e in blocks(text)}
    found = set()
    with zipfile.ZipFile(pak) as z:
        files = sorted(n for n in z.namelist() if n.lower().startswith("scripts/") and n.lower().endswith(".shader"))
        for f in files:
            src = z.read(f).decode("latin-1")
            hits = [(s, e, new[name.lower()]) for name, s, e in blocks(src) if name.lower() in new]
            if not hits:
                continue
            for s, e, rep in reversed(hits):
                src = src[:s] + rep + src[e:]
            found |= {rep.split(None, 1)[0].lower() for *_, rep in hits}
            out = outdir / Path(f).name
            data = HEADER.format(name=f) + src
            if not out.exists() or out.read_text(encoding="latin-1") != data:
                out.write_text(data, encoding="latin-1")
                print(f"wrote {out}")
    missing = set(new) - found
    if missing:
        sys.exit(f"not in {pak}: {', '.join(sorted(missing))}")


if __name__ == "__main__":
    main()
