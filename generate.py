"""Invoke the installed extension without a package installation."""

import json
import sys

from c4doc import generate

if __name__ == "__main__":
    try:
        result = generate(json.loads(sys.stdin.buffer.read().decode("utf-8")))
        sys.stdout.buffer.write(json.dumps(result, ensure_ascii=False).encode("utf-8"))
    except (ValueError, KeyError, TypeError, RecursionError):
        sys.exit("Invalid or oversized C4 request")
