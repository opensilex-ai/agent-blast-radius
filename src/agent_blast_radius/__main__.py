import sys

from .cli import main

try:
    raise SystemExit(main())
except BrokenPipeError:  # e.g. piped into `head`
    sys.stderr.close()
    raise SystemExit(0)
