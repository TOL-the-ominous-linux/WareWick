#!/usr/bin/env python3
"""Static security checks for WareWick source (no network, no secrets)."""

from __future__ import annotations

import ast
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / "src"

problems: list[str] = []

for path in SOURCE.rglob("*.py"):
    try:
        tree = ast.parse(path.read_text(encoding="utf-8"))
    except (OSError, SyntaxError) as exc:
        problems.append(f"{path.relative_to(ROOT)}: cannot parse: {exc}")
        continue
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            name = ""
            if isinstance(node.func, ast.Attribute):
                name = node.func.attr
            elif isinstance(node.func, ast.Name):
                name = node.func.id
            if isinstance(node.func, ast.Name) and name in {"eval", "exec"}:
                problems.append(f"{path.relative_to(ROOT)}:{node.lineno}: unsafe builtin {name}()")
            if isinstance(node.func, ast.Attribute) and name == "system":
                problems.append(f"{path.relative_to(ROOT)}:{node.lineno}: os.system() is forbidden")
            for keyword in node.keywords:
                if keyword.arg == "shell" and isinstance(keyword.value, ast.Constant) and keyword.value.value is True:
                    problems.append(f"{path.relative_to(ROOT)}:{node.lineno}: shell=True")

for script_name in ("install.sh", "uninstall.sh"):
    text = (ROOT / script_name).read_text(encoding="utf-8")
    if "sudo pip" in text:
        problems.append(f"{script_name}: sudo pip is forbidden")

if problems:
    print("SECURITY_AUDIT: FAIL")
    for problem in problems:
        print(f"  - {problem}")
    sys.exit(1)

print("SECURITY_AUDIT: PASS")
