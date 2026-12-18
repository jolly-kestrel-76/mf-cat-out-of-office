#!/usr/bin/env python3
"""Write the cat's out-of-office auto-reply to entry.txt.

The competition asks for exactly one short funny line (1-200 characters,
UTF-8, not only whitespace): the auto-reply a cat sets up while its human
is away on vacation. The line is fixed; this program only has to deliver
it reliably and prove, via --self-test, that it stays inside the rules.
"""

import argparse
import os
import sys
import tempfile
from pathlib import Path

ENTRY = (
    "Auto-reply: my human is on vacation, so the automatic feeder is my "
    "only colleague now. It's punctual, generous, and I already respect "
    "it more than you."
)

MIN_CHARS = 1
MAX_CHARS = 200


def validate(text: str) -> str:
    """Return text unchanged if it obeys the entry rules, else raise."""
    if not isinstance(text, str):
        raise ValueError("entry must be a string")
    if any(ord(ch) < 0x20 or ord(ch) == 0x7F for ch in text):
        raise ValueError("entry must be a single line with no control characters")
    if text != text.strip():
        raise ValueError("entry must not have leading/trailing whitespace")
    if not text.strip():
        raise ValueError("entry must not be only whitespace")
    if not MIN_CHARS <= len(text) <= MAX_CHARS:
        raise ValueError(
            f"entry must be {MIN_CHARS}-{MAX_CHARS} characters, got {len(text)}"
        )
    text.encode("utf-8")  # raises UnicodeEncodeError on lone surrogates
    return text


def output_dir() -> Path:
    return Path(os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output")


def write_entry(directory: Path, text: str) -> Path:
    """Write text (plus one trailing newline) to directory/entry.txt.

    The write goes to a temp file in the same directory and is renamed
    over the target, so a reader never sees a half-written entry and
    reruns are byte-identical.
    """
    validate(text)
    directory.mkdir(parents=True, exist_ok=True)
    target = directory / "entry.txt"
    fd, tmp_name = tempfile.mkstemp(dir=directory, prefix=".entry-", suffix=".tmp")
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(text.encode("utf-8") + b"\n")
        # mkstemp creates the temp file mode 0600; the grader reads
        # /output as another user, so the entry must be world-readable.
        os.chmod(tmp_name, 0o644)
        os.replace(tmp_name, target)
    except BaseException:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise
    return target


def self_test() -> int:
    checks = 0

    def expect_ok(text: str) -> None:
        nonlocal checks
        assert validate(text) == text
        checks += 1

    def expect_bad(text) -> None:
        nonlocal checks
        try:
            validate(text)
        except (ValueError, UnicodeEncodeError):
            checks += 1
        else:
            raise AssertionError(f"should have been rejected: {text!r}")

    # The real entry and the length boundaries.
    expect_ok(ENTRY)
    expect_ok("x")                    # minimum: 1 character
    expect_ok("x" * MAX_CHARS)        # maximum: 200 characters
    expect_ok("猫" * MAX_CHARS)        # limit counts characters, not bytes

    # Rejections.
    expect_bad("")                    # empty
    expect_bad("x" * (MAX_CHARS + 1))
    expect_bad("   ")                 # only whitespace
    expect_bad(" padded")
    expect_bad("padded ")
    expect_bad("two\nlines")
    expect_bad("carriage\rreturn")
    expect_bad("tab\tinside")
    expect_bad("bell\x07inside")
    expect_bad(None)
    expect_bad("\ud800")              # not encodable as UTF-8

    # Writing twice produces byte-identical output with one newline.
    with tempfile.TemporaryDirectory() as tmp:
        first = write_entry(Path(tmp), ENTRY).read_bytes()
        second = write_entry(Path(tmp), ENTRY).read_bytes()
        assert first == second
        assert first == ENTRY.encode("utf-8") + b"\n"
        assert first.decode("utf-8").strip() == ENTRY
        # The grader reads /output as another user: entry.txt must be
        # world-readable (0644), not mkstemp's private 0600.
        mode = (Path(tmp) / "entry.txt").stat().st_mode & 0o777
        assert mode == 0o644, f"entry.txt mode is {mode:04o}, want 0644"
        checks += 4

    print(f"self-test passed ({checks} checks); entry is {len(ENTRY)} characters")
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--print", action="store_true", dest="preview",
        help="print the entry to stdout instead of writing it",
    )
    parser.add_argument(
        "--self-test", action="store_true",
        help="verify the entry rules and byte-identical reruns, then exit",
    )
    args = parser.parse_args(argv)

    if args.self_test:
        return self_test()
    if args.preview:
        print(validate(ENTRY))
        return 0
    path = write_entry(output_dir(), ENTRY)
    print(f"wrote {path} ({len(ENTRY)} characters)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
