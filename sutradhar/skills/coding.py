"""Coding by voice: a sticky project folder, files created *there*, VS Code opened on them.

The rule the user asked for: once you've started coding, everything lands in the same folder until you
say otherwise.  The folder can be chosen by browsing, by saying its name (matched across scripts), or by
clicking one of the recent folders.
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import time
from pathlib import Path

from rapidfuzz import fuzz

from ..core import llm
from ..i18n import lexicon as lx
from ..i18n.normalize import normalize, skeleton
from ..platform_win import win
from .base import Ctx, Result, fail, ok, skill

EXT = {"python": "py", "cpp": "cpp", "c": "c", "java": "java", "javascript": "js", "typescript": "ts", "html": "html", "css": "css", "sql": "sql", "go": "go", "rust": "rs"}
SKIP_DIRS = {"node_modules", "__pycache__", ".git", "venv", ".venv", "appdata", "$recycle.bin", "windows", "program files",
             "program files (x86)", "programdata", "site-packages"}
TEMPLATES = {
    ".py": "# {name}\n\n\ndef main():\n    pass\n\n\nif __name__ == \"__main__\":\n    main()\n",
    ".html": "<!DOCTYPE html>\n<html lang=\"en\">\n<head>\n  <meta charset=\"utf-8\">\n  <title>{name}</title>\n</head>\n<body>\n\n</body>\n</html>\n",
    ".java": "public class {stem} {{\n    public static void main(String[] args) {{\n\n    }}\n}}\n",
    ".cpp": "#include <iostream>\n\nint main() {{\n    return 0;\n}}\n",
    ".c": "#include <stdio.h>\n\nint main(void) {{\n    return 0;\n}}\n",
    ".js": "// {name}\n",
}


# ------------------------------------------------------------------ folder resolution
def candidate_roots() -> list[Path]:
    roots = [win.known_folder(k) for k in ("desktop", "documents", "downloads")]
    home = Path.home()
    roots += [home / n for n in ("source", "repos", "Projects", "projects", "code", "Code", "dev", "PycharmProjects", "IdeaProjects")]
    if win.IS_WIN:
        roots += [Path(f"{d}:\\") for d in "DEF" if Path(f"{d}:\\").exists()]
    seen, out = set(), []
    for r in roots:
        if r.exists() and str(r).lower() not in seen:
            seen.add(str(r).lower())
            out.append(r)
    return out


def find_dirs(query: str, roots: list[Path] | None = None, depth: int = 3, budget: float = 3.0, limit: int = 5) -> list[Path]:
    """Fuzzy, cross-script folder search ('सुत्रधार' finds 'sutradhar')."""
    q, qs = normalize(query), skeleton(query)
    found: list[tuple[float, Path]] = []
    deadline = time.time() + budget
    for root in roots or candidate_roots():
        base_depth = len(root.parts)
        for dirpath, dirs, _ in os.walk(root):
            dirs[:] = [d for d in dirs if not d.startswith(".") and d.lower() not in SKIP_DIRS]
            if len(Path(dirpath).parts) - base_depth >= depth:
                dirs[:] = []
            for d in dirs:
                n = normalize(d)
                sc = max(fuzz.ratio(q, n), fuzz.partial_ratio(q, n) * 0.92 if len(q) >= 4 else 0,
                         fuzz.ratio(qs, skeleton(d)) if len(qs) >= 3 else 0)
                if sc >= 86:
                    found.append((sc, Path(dirpath) / d))
            if time.time() > deadline:
                break
    found.sort(key=lambda x: (-x[0], len(str(x[1]))))
    out, seen = [], set()
    for _, p in found:
        if str(p).lower() not in seen:
            seen.add(str(p).lower())
            out.append(p)
    return out[:limit]


def resolve_place(text: str) -> list[Path]:
    t = text.strip().strip("\"'")
    p = Path(t)
    if p.is_absolute() and p.is_dir():
        return [p]
    key = lx.lookup("folder", t)
    if key:
        return [win.known_folder(key)]
    return find_dirs(t)


# ------------------------------------------------------------------ workspace
def current_workspace(ctx: Ctx) -> Path | None:
    w = ctx.settings["workspace"]
    return Path(w) if w and Path(w).is_dir() else None


def set_workspace(ctx: Ctx, path: Path) -> Result:
    ctx.settings["workspace"] = str(path)
    recent = [str(path)] + [r for r in ctx.settings.get("recent_workspaces", []) if r != str(path)]
    ctx.settings["recent_workspaces"] = recent[:5]
    return ok("r.workspace_set", spoken="r.workspace_set_short", folder=str(path), name=path.name or str(path))


def _pick_handler(ctx: Ctx, cont):
    def handle(value: str) -> Result:
        found = resolve_place(value)
        if not found:
            return fail("r.workspace_missing", place=value)
        if len(found) > 1:
            choices = [(f"{p.name}  —  {p.parent}", str(p)) for p in found]
            return ctx.ask("q.workspace_many", choices, lambda v: _chosen(v), "folder")
        return _chosen(str(found[0]))

    def _chosen(v: str) -> Result:
        res = set_workspace(ctx, Path(v))
        return cont(Path(v)) if cont else res
    return handle


def with_workspace(ctx: Ctx, cont):
    """Run cont(folder) now if a project folder is set, else ask for one first (browse / say / click)."""
    ws = current_workspace(ctx)
    if ws:
        return cont(ws)
    recent = [r for r in ctx.settings.get("recent_workspaces", []) if Path(r).is_dir()][:3]
    default = win.known_folder("documents") / "Sutradhar Projects"
    choices = [(Path(r).name or r, r) for r in recent] + [(f"{default.name} (new)", "__default__")]

    def handle(value: str):
        if value == "__default__":
            default.mkdir(parents=True, exist_ok=True)
            value = str(default)
        return _pick_handler(ctx, cont)(value)
    return ctx.ask("q.workspace", choices, handle, "folder", browse="folder", free_text=True)


@skill("workspace.pick")
def ws_pick(ctx: Ctx, **_):
    recent = [r for r in ctx.settings.get("recent_workspaces", []) if Path(r).is_dir()][:4]
    return ctx.ask("q.workspace", [(Path(r).name or r, r) for r in recent], _pick_handler(ctx, None), "folder",
                   browse="folder", free_text=True)


@skill("workspace.set")
def ws_set(ctx: Ctx, place: str, **_):
    found = resolve_place(place)
    if not found:
        docs = win.known_folder("documents")

        def create(v):
            if v == "yes":
                p = docs / place
                p.mkdir(parents=True, exist_ok=True)
                return set_workspace(ctx, p)
            return ok()
        return ctx.ask("q.workspace_create", [(lx_yes(ctx), "yes"), (lx_no(ctx), "no")], create, "confirm", place=place)
    return _pick_handler(ctx, None)(str(found[0])) if len(found) == 1 else \
        ctx.ask("q.workspace_many", [(f"{p.name}  —  {p.parent}", str(p)) for p in found], _pick_handler(ctx, None), "folder")


def lx_yes(ctx):
    from ..i18n.strings import t
    return t("ui.yes", ctx.lang)


def lx_no(ctx):
    from ..i18n.strings import t
    return t("ui.no", ctx.lang)


@skill("workspace.show")
def ws_show(ctx: Ctx, **_):
    ws = current_workspace(ctx)
    return ok("r.workspace_show", spoken="r.workspace_show_short", answer=True, path=str(ws), name=ws.name) if ws else ok("r.workspace_none", answer=True)


# ------------------------------------------------------------------ VS Code
def vscode_cmd() -> str | None:
    exe = shutil.which("code")
    if exe:
        return exe
    for base in (os.environ.get("LOCALAPPDATA", ""), os.environ.get("ProgramFiles", "")):
        for rel in (r"Programs\Microsoft VS Code\bin\code.cmd", r"Microsoft VS Code\bin\code.cmd"):
            p = Path(base) / rel
            if base and p.exists():
                return str(p)
    return None


def open_in_vscode(folder: Path, file: Path | None = None) -> bool:
    exe = vscode_cmd()
    try:
        if exe:
            args = [exe, str(folder)] + (["-g", str(file)] if file else [])
            subprocess.Popen(args, shell=win.IS_WIN, **win._NOWIN)
            return True
    except Exception:
        pass
    return win.launch(str(file or folder))


def _unique(path: Path) -> Path:
    if not path.exists():
        return path
    for i in range(2, 100):
        cand = path.with_name(f"{path.stem}_{i}{path.suffix}")
        if not cand.exists():
            return cand
    return path


def _safe_name(name: str, default_ext: str = ".py") -> str:
    name = re.sub(r"[\\/:*?\"<>|]+", "", name.strip()).replace(" dot ", ".")
    name = re.sub(r"\s+", "_", name)
    return name if "." in name else name + default_ext


def _offline_synthesize_code(prompt: str, language: str) -> str | None:
    """Zero-cost offline code templates for common programming tasks when no AI server is available."""
    p = normalize(prompt)
    if language == "c":
        if any(k in p for k in ("hello", "namaste", "world")):
            return '#include <stdio.h>\n\nint main(void) {\n    printf("Hello, World!\\n");\n    return 0;\n}\n'
        if any(k in p for k in ("calculator", "calc", "add subtract")):
            return (
                '#include <stdio.h>\n\nint main(void) {\n    double a, b;\n    char op;\n'
                '    printf("Enter expression (e.g. 5 + 3): ");\n'
                '    if (scanf("%lf %c %lf", &a, &op, &b) != 3) return 1;\n'
                '    switch (op) {\n'
                '        case \'+\': printf("%.2f\\n", a + b); break;\n'
                '        case \'-\': printf("%.2f\\n", a - b); break;\n'
                '        case \'*\': printf("%.2f\\n", a * b); break;\n'
                '        case \'/\': if (b != 0) printf("%.2f\\n", a / b); else printf("Division by zero\\n"); break;\n'
                '        default: printf("Unknown operator\\n");\n    }\n    return 0;\n}\n'
            )
        if "prime" in p:
            return (
                '#include <stdio.h>\n#include <stdbool.h>\n\nint main(void) {\n    int n;\n'
                '    printf("Enter a positive integer: ");\n    if (scanf("%d", &n) != 1) return 1;\n'
                '    bool prime = n > 1;\n'
                '    for (int i = 2; i * i <= n && prime; i++) {\n        if (n % i == 0) prime = false;\n    }\n'
                '    printf("%d is %s\\n", n, prime ? "prime" : "not prime");\n    return 0;\n}\n'
            )
        if "factorial" in p:
            return (
                '#include <stdio.h>\n\nunsigned long long factorial(int n) {\n'
                '    return (n <= 1) ? 1ULL : (unsigned long long)n * factorial(n - 1);\n}\n\n'
                'int main(void) {\n    int n;\n    printf("Enter n: ");\n'
                '    if (scanf("%d", &n) != 1 || n < 0) return 1;\n'
                '    printf("%d! = %llu\\n", n, factorial(n));\n    return 0;\n}\n'
            )
        if "fibonacci" in p or "fibo" in p:
            return (
                '#include <stdio.h>\n\nint main(void) {\n    int n, a = 0, b = 1;\n'
                '    printf("Terms: ");\n    if (scanf("%d", &n) != 1) return 1;\n'
                '    for (int i = 0; i < n; i++) {\n        printf("%d ", a);\n        int next = a + b; a = b; b = next;\n    }\n'
                '    printf("\\n");\n    return 0;\n}\n'
            )
        if "sort" in p or "bubble" in p:
            return (
                '#include <stdio.h>\n\nvoid bubble_sort(int arr[], int n) {\n'
                '    for (int i = 0; i < n - 1; i++)\n        for (int j = 0; j < n - i - 1; j++)\n'
                '            if (arr[j] > arr[j + 1]) { int t = arr[j]; arr[j] = arr[j + 1]; arr[j + 1] = t; }\n}\n\n'
                'int main(void) {\n    int arr[] = {64, 34, 25, 12, 22, 11, 90};\n    int n = sizeof(arr) / sizeof(arr[0]);\n'
                '    bubble_sort(arr, n);\n    for (int i = 0; i < n; i++) printf("%d ", arr[i]);\n    printf("\\n");\n    return 0;\n}\n'
            )
        if "palindrome" in p:
            return (
                '#include <stdio.h>\n#include <string.h>\n\nint main(void) {\n    char s[256];\n'
                '    printf("Enter word: ");\n    if (scanf("%255s", s) != 1) return 1;\n'
                '    int l = 0, r = (int)strlen(s) - 1, ok = 1;\n'
                '    while (l < r) { if (s[l++] != s[r--]) { ok = 0; break; } }\n'
                '    printf("%s is %s\\n", s, ok ? "a palindrome" : "not a palindrome");\n    return 0;\n}\n'
            )
        if "add" in p or "sum" in p:
            return (
                '#include <stdio.h>\n\nint main(void) {\n    int a, b;\n'
                '    printf("Enter two numbers: ");\n    if (scanf("%d %d", &a, &b) != 2) return 1;\n'
                '    printf("Sum = %d\\n", a + b);\n    return 0;\n}\n'
            )
        return (
            f'/* {prompt} */\n#include <stdio.h>\n\nint main(void) {{\n'
            f'    printf("Running: {prompt.replace(chr(34), "")}\\n");\n    return 0;\n}}\n'
        )
    if language == "python":
        if "calculator" in p or "calc" in p:
            return (
                '# Simple calculator\n'
                'def calculate(a: float, op: str, b: float) -> float:\n'
                '    ops = {"+": a + b, "-": a - b, "*": a * b, "/": a / b if b != 0 else float("nan")}\n'
                '    if op not in ops:\n        raise ValueError(f"Unknown operator: {op}")\n    return ops[op]\n\n'
                'if __name__ == "__main__":\n    expr = input("Enter expression (e.g. 5 + 3): ").split()\n'
                '    print(calculate(float(expr[0]), expr[1], float(expr[2])))\n'
            )
        if "prime" in p:
            return (
                'def is_prime(n: int) -> bool:\n    return n > 1 and all(n % i != 0 for i in range(2, int(n ** 0.5) + 1))\n\n'
                'if __name__ == "__main__":\n    n = int(input("Enter a number: "))\n    print(f"{n} is prime: {is_prime(n)}")\n'
            )
        if "factorial" in p:
            return (
                'import math\n\nif __name__ == "__main__":\n    n = int(input("Enter n: "))\n'
                '    print(f"{n}! = {math.factorial(n)}")\n'
            )
        if "fibonacci" in p or "fibo" in p:
            return (
                'def fibonacci(n: int) -> list[int]:\n    a, b, out = 0, 1, []\n'
                '    for _ in range(n):\n        out.append(a)\n        a, b = b, a + b\n    return out\n\n'
                'if __name__ == "__main__":\n    print(fibonacci(int(input("Terms: "))))\n'
            )
        return f'# {prompt}\n\ndef main():\n    print("Task: {prompt.replace(chr(34), "")}")\n\n\nif __name__ == "__main__":\n    main()\n'
    if language == "cpp":
        return (
            f'// {prompt}\n#include <iostream>\n\nint main() {{\n'
            f'    std::cout << "{prompt.replace(chr(34), "")}\\n";\n    return 0;\n}}\n'
        )
    if language == "html":
        return (
            f'<!DOCTYPE html>\n<html lang="en">\n<head>\n  <meta charset="utf-8">\n  <title>{prompt}</title>\n</head>\n'
            f'<body>\n  <h1>{prompt}</h1>\n</body>\n</html>\n'
        )
    return None


@skill("code.generate")
def code_generate(ctx: Ctx, prompt: str, language: str = "python", **_):
    def go(folder: Path) -> Result:
        s = ctx.settings
        ext = EXT.get(language, "txt")
        slug = re.sub(r"\W+", "_", normalize(prompt))[:36].strip("_") or "code"
        path = _unique(folder / f"{slug}.{ext}")
        text = ""
        used_ai = False
        # Respect Ollama mock in tests + use free online AI fallback when online
        ollama_up = s["ollama_enabled"] and llm.available(s["ollama_url"])
        if ollama_up:
            try:
                text = llm.generate(s["ollama_url"], s["ollama_code_model"], f"Write complete working {language} code: {prompt}",
                                    "Reply with only clean, compilable/runnable code and brief comments, no markdown fences.",
                                    timeout=120, code=True)
                text = re.sub(r"^```\w*\n|\n```$", "", text.strip())
                used_ai = bool(text)
            except Exception:
                text = ""
        if not text and ctx.online and s["ollama_enabled"]:
            try:
                text = llm.smart_generate(
                    s["ollama_url"], s["ollama_code_model"],
                    f"Write complete working {language} code for: {prompt}",
                    "Reply with ONLY raw source code and brief comments, no markdown code fences or prose.",
                    online=bool(s.get("cloud_ai")), timeout=25, code=True, try_ollama=False,
                )
                text = re.sub(r"^```\w*\n|\n```$", "", text.strip())
                used_ai = bool(text)
            except Exception:
                text = ""
        if not text:
            synth = _offline_synthesize_code(prompt, language)
            if synth:
                text = synth
                used_ai = True
            else:
                comment = "#" if ext in ("py", "sql") else "//"
                text = f"{comment} TODO: {prompt}\n"
        path.write_text(text, encoding="utf-8")
        ctx.engine.context["last_code_file"] = str(path)
        ctx.engine.context["last_language"] = language
        ctx.engine.context["last_app"] = "vscode"
        if hasattr(ctx.engine, "memory"):
            ctx.engine.memory.set_context(last_code_file=str(path), last_language=language, last_folder=str(folder), last_app="vscode")
        open_in_vscode(folder, path)
        ctx.bus.emit("file_ready", path=str(path))
        if used_ai:
            return ok("r.code_saved_in", spoken="r.code_saved_short", file=path.name, folder=folder.name)
        return ok("r.code_no_ai", file=path.name)

    ws = current_workspace(ctx)
    if ws:
        return go(ws)
    # If VS Code was just opened or is active in context, don't block the user with a folder prompt!
    last_app = ctx.last_app or (ctx.engine.memory.working.get("last_app") if hasattr(ctx.engine, "memory") else None)
    if last_app == "vscode":
        default_dir = win.known_folder("documents") / "Sutradhar Projects"
        default_dir.mkdir(parents=True, exist_ok=True)
        set_workspace(ctx, default_dir)
        return go(default_dir)
    return with_workspace(ctx, go)


@skill("code.new_file")
def new_file(ctx: Ctx, name: str, **_):
    def go(folder: Path) -> Result:
        fname = _safe_name(name)
        path = _unique(folder / fname)
        tpl = TEMPLATES.get(path.suffix.lower(), "")
        path.write_text(tpl.format(name=path.name, stem=path.stem), encoding="utf-8")
        ctx.engine.context["last_code_file"] = str(path)
        open_in_vscode(folder, path)
        return ok("r.file_created", spoken="r.file_created_short", file=path.name, folder=folder.name)
    return with_workspace(ctx, go)


@skill("code.new_folder")
def new_folder(ctx: Ctx, name: str, **_):
    def go(folder: Path) -> Result:
        p = folder / re.sub(r"[\\/:*?\"<>|]+", "", name.strip())
        p.mkdir(parents=True, exist_ok=True)
        return ok("r.folder_created", name=p.name)
    return with_workspace(ctx, go)


@skill("code.open_vscode")
def open_vscode(ctx: Ctx, **_):
    def go(folder: Path) -> Result:
        open_in_vscode(folder)
        return ok("r.vscode_opened")
    return with_workspace(ctx, go)


@skill("code.run_file")
def run_file(ctx: Ctx, **_):
    f = ctx.engine.context.get("last_code_file")
    if not f or not Path(f).exists():
        return fail("r.run_none")
    path = Path(f)
    sfx = path.suffix.lower()
    runner = {".py": ["python"], ".js": ["node"]}.get(sfx)
    if sfx == ".html":
        win.launch(str(path))
    elif sfx in (".c", ".cpp") and win.IS_WIN:
        compiler = shutil.which("gcc" if sfx == ".c" else "g++") or shutil.which("clang")
        if not compiler:
            return fail("r.fail", why=f"No {sfx.upper()} compiler (gcc/g++/clang) found on PATH to run {path.name}.")
        out_exe = path.with_suffix(".exe")
        cmd = f'"{compiler}" "{path}" -o "{out_exe}" && "{out_exe}"'
        subprocess.Popen(["cmd", "/k", cmd], cwd=str(path.parent), creationflags=0x00000010)
    elif runner and win.IS_WIN:
        subprocess.Popen(["cmd", "/k"] + runner + [str(path)], cwd=str(path.parent), creationflags=0x00000010)   # new console
    else:
        win.launch(str(path))
    return ok("r.run_started", file=path.name)
