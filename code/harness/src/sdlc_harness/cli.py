"""Command line entry point: sdlc-harness b3 ..."""

import sys

USAGE = "usage: sdlc-harness b3 {build,run,status,...} (see sdlc-harness b3 --help)"


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] == ["b3"]:
        from sdlc_harness.b3.cli import main as b3_main

        return b3_main(argv[1:])
    print(USAGE, file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
