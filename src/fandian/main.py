"""The `fand` command."""

import argparse
import json
import pydoc
import signal
import sys
from contextlib import redirect_stdout

from . import charter, persona, target
from .api import ApiError, Unreachable
from .claude import PlanError, PlanLimit
from .header import HeaderError
from .instance import InstanceError
from .result import ResultError
from .run import run
from .target import TargetError

_EXAMPLES = """\
examples:
  fand run ~/projects/example newcomer                    a session of the newcomer persona
  fand run https://github.com/owner/example newcomer      the same, from the repository
  fand run ~/projects/example newcomer --check            start the instance, print the wiring, stop
  fand run ~/projects/example newcomer --charter          show the newcomer's charter
  fand run ~/projects/example newcomer --focus search     test only the project's search focus
  fand run ~/projects/example newcomer --focus /tmp/x.md  test only the focus in this file
  fand run ~/projects/example newcomer --local --json     use no GitHub, print the findings as JSON

exit codes of a --json run:
  0  the findings are on stdout
  1  the run failed: nothing on stdout, the reason and any run directory on stderr
  2  an option is missing, unknown or wrongly combined
  3  the Claude plan is too close to its limit to start a run
"""

_PLAN_LIMIT_CODE = 3


def _stop(signum: int, _frame) -> None:
    """A SIGTERM or SIGHUP ends the run as Ctrl-C does, so the instance is still removed."""
    raise SystemExit(f"\nStopped by {signal.Signals(signum).name}.")


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="fand", epilog=_EXAMPLES, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    sub = parser.add_subparsers(dest="command", metavar="command")
    p_run = sub.add_parser("run", help="test a fresh instance of a target as one persona")
    p_run.add_argument(
        "target", help="a checkout with a .fandian/ directory, or its repository's URL to clone"
    )
    p_run.add_argument("persona", help="a persona in the target's .fandian/personas/")
    p_run.add_argument(
        "--focus",
        metavar="focus",
        help="test only this feature: a focus in .fandian/focus/, or a path ending in .md",
    )
    only = p_run.add_mutually_exclusive_group()
    only.add_argument(
        "--check",
        action="store_true",
        help="start the instance, print the resolved wiring and stop, without starting Claude",
    )
    only.add_argument(
        "--charter",
        action="store_true",
        help="show the charter the tester would be given, in a pager, and stop",
    )
    p_run.add_argument(
        "--local",
        action="store_true",
        help="use no GitHub: needs --json, unless with --check or --charter",
    )
    p_run.add_argument(
        "--json",
        action="store_true",
        help="print a local run's findings as one JSON document on stdout, all else on stderr",
    )
    args = parser.parse_args()

    if args.command != "run":
        parser.print_help(sys.stderr)
        sys.exit(2)

    if args.json != (args.local and not (args.check or args.charter)):
        p_run.error("a run takes --local and --json together; --check and --charter take no --json")

    signal.signal(signal.SIGTERM, _stop)
    signal.signal(signal.SIGHUP, _stop)
    try:
        with redirect_stdout(sys.stderr if args.json else sys.stdout):
            found = _run(args)
        if found is not None:
            print(json.dumps(found, indent=2), flush=True)
    except PlanLimit as e:
        print(e, file=sys.stderr)
        sys.exit(_PLAN_LIMIT_CODE if args.json else 1)
    except (
        ApiError,
        Unreachable,
        PlanError,
        HeaderError,
        InstanceError,
        ResultError,
        TargetError,
    ) as e:
        sys.exit(str(e))
    except KeyboardInterrupt:
        sys.exit("\nStopped.")


def _run(args: argparse.Namespace) -> dict | None:
    """What `fand run` was asked for; a local run's findings are returned."""
    chosen = target.load(args.target)
    tester = persona.load(chosen, args.persona)
    focus = None
    if args.focus is not None:
        focus = target.load_focus(chosen, args.focus, tester.name)
    if args.charter:
        pydoc.pager(charter.compose(chosen, tester, focus, local=args.local))
        return None
    return run(chosen, tester, focus=focus, check=args.check, local=args.local)


if __name__ == "__main__":
    main()
