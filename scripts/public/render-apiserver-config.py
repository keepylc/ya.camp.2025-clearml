#!/usr/bin/env python3
"""Render public ClearML apiserver.conf from the tracked template.

Reads credentials from environment variables and writes a mode-600 file.
Passwords are never printed to stdout or stderr.
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent


def fail(message: str) -> None:
    print(f"error: {message}", file=sys.stderr)
    raise SystemExit(1)


def hocon_string(value: str) -> str:
    """Escape a value for a quoted HOCON string."""
    return (
        value.replace("\\", "\\\\")
        .replace('"', '\\"')
        .replace("\n", "\\n")
        .replace("\r", "\\r")
        .replace("\t", "\\t")
    )


def env_value(name: str, default: str | None = None) -> str:
    value = os.environ.get(name)
    if value is None or value == "":
        if default is not None:
            return default
        fail(f"{name} is required")
    assert value is not None
    return value


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Render public ClearML apiserver.conf (mode 600)."
    )
    parser.add_argument(
        "--template",
        type=Path,
        default=SCRIPT_DIR / "apiserver.public.conf.template",
        help="Path to the apiserver.public.conf.template file.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=SCRIPT_DIR / "generated" / "apiserver.conf",
        help="Ignored output path for the rendered apiserver.conf.",
    )
    args = parser.parse_args()

    admin_password = env_value("CLEARML_ADMIN_PASSWORD")
    teacher_password = env_value("CLEARML_TEACHER_PASSWORD")

    replacements = {
        "ADMIN_USER": env_value("CLEARML_ADMIN_USER", "kylc"),
        "ADMIN_PASSWORD": admin_password,
        "ADMIN_NAME": env_value("CLEARML_ADMIN_NAME", "Admin"),
        "TEACHER_USER": env_value("CLEARML_TEACHER_USER", "teacher"),
        "TEACHER_PASSWORD": teacher_password,
        "TEACHER_NAME": env_value("CLEARML_TEACHER_NAME", "Teacher"),
    }

    template_path = args.template.resolve()
    if not template_path.is_file():
        fail(f"template not found: {template_path}")

    rendered = template_path.read_text(encoding="utf-8")
    for key, value in replacements.items():
        placeholder = "{{" + key + "}}"
        rendered = rendered.replace(placeholder, hocon_string(value))
    if "{{" in rendered:
        fail("unresolved placeholder in rendered template")

    output_path = args.output.resolve()
    output_path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    tmp_path = output_path.with_name(output_path.name + ".tmp")
    if tmp_path.exists():
        tmp_path.unlink()
    fd = os.open(tmp_path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(rendered)
        os.chmod(tmp_path, 0o600)
        os.replace(tmp_path, output_path)
    except BaseException:
        if tmp_path.exists():
            tmp_path.unlink()
        raise

    print(f"Wrote {output_path} (mode 600).")


if __name__ == "__main__":
    main()
