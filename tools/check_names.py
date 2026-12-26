"""Lightweight static check usable without Kivy installed.

1. Flags names that are read but never bound anywhere in the file (missing imports/typos).
2. Verifies every `from app.x import name` resolves to something defined in that module.
Run:  python tools/check_names.py
"""
from __future__ import annotations

import ast
import builtins
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def module_path(mod: str) -> str | None:
    base = os.path.join(ROOT, *mod.split("."))
    if os.path.isfile(base + ".py"):
        return base + ".py"
    if os.path.isfile(os.path.join(base, "__init__.py")):
        return os.path.join(base, "__init__.py")
    return None


def defined_top_level(tree: ast.Module) -> set[str]:
    names: set[str] = set()
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.ClassDef, ast.AsyncFunctionDef)):
            names.add(node.name)
        elif isinstance(node, (ast.Import, ast.ImportFrom)):
            for a in node.names:
                names.add((a.asname or a.name).split(".")[0])
        elif isinstance(node, (ast.Assign, ast.AnnAssign)):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            for t in targets:
                for n in ast.walk(t):
                    if isinstance(n, ast.Name):
                        names.add(n.id)
        elif isinstance(node, ast.If):  # e.g. TYPE_CHECKING blocks
            names |= defined_top_level(ast.Module(body=node.body, type_ignores=[]))
    return names


def check_file(path: str) -> list[str]:
    problems: list[str] = []
    with open(path, encoding="utf-8") as handle:
        tree = ast.parse(handle.read(), path)
    bound: set[str] = set(dir(builtins)) | {"__file__", "__name__"}
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            bound.add(node.name)
            if not isinstance(node, ast.ClassDef):
                a = node.args
                for arg in a.posonlyargs + a.args + a.kwonlyargs + [x for x in (a.vararg, a.kwarg) if x]:
                    bound.add(arg.arg)
        elif isinstance(node, ast.Lambda):
            a = node.args
            for arg in a.posonlyargs + a.args + a.kwonlyargs + [x for x in (a.vararg, a.kwarg) if x]:
                bound.add(arg.arg)
        elif isinstance(node, (ast.Import, ast.ImportFrom)):
            for al in node.names:
                bound.add((al.asname or al.name).split(".")[0])
        elif isinstance(node, ast.Name) and isinstance(node.ctx, (ast.Store, ast.Del)):
            bound.add(node.id)
        elif isinstance(node, ast.ExceptHandler) and node.name:
            bound.add(node.name)

    for node in ast.walk(tree):
        if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load) and node.id not in bound:
            problems.append(f"{path}:{node.lineno}: undefined name '{node.id}'")
        if isinstance(node, ast.ImportFrom) and node.module and node.module.startswith("app"):
            target = module_path(node.module)
            if target is None:
                problems.append(f"{path}:{node.lineno}: module '{node.module}' not found")
                continue
            with open(target, encoding="utf-8") as handle:
                exported = defined_top_level(ast.parse(handle.read()))
            for al in node.names:
                if al.name != "*" and al.name not in exported and module_path(f"{node.module}.{al.name}") is None:
                    problems.append(f"{path}:{node.lineno}: '{al.name}' not defined in {node.module}")
    return problems


def main() -> int:
    problems: list[str] = []
    for folder, _dirs, files in os.walk(ROOT):
        if any(skip in folder for skip in (".git", "__pycache__", "build", ".buildozer")):
            continue
        for f in files:
            if f.endswith(".py"):
                problems += check_file(os.path.join(folder, f))
    for p in problems:
        print(p)
    print(f"{len(problems)} problem(s) found")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
