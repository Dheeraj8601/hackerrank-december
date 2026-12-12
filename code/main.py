"""Run local campaign analysis. All Phase 3 outputs are intermediate."""
import argparse
from pathlib import Path

from marketing.agent.ollama_client import Ollama
from marketing.agent.orchestrator import run
from marketing.tools import Tools


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--replay", action="store_true", help="test deterministic components without inference")
    parser.add_argument("--samples", action="store_true")
    parser.add_argument("--native", action="store_true")
    parser.add_argument("--case")
    args = parser.parse_args()
    client = None if args.replay else Ollama()
    tools = Tools()
    requests = tools.samples if args.samples else tools.scored
    if args.case:
        requests = {args.case: requests[args.case]}
    root = Path(__file__).resolve().parents[1] / ".runs"
    mode = "replay" if args.replay else "live"
    name = args.case or ("samples" if args.samples else "scored")
    print(run(tools, requests, root / mode / name, client, native=args.native))


if __name__ == "__main__":
    main()
