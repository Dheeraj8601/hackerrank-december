"""Run local campaign analysis and write intermediate outputs."""
import argparse
from hashlib import file_digest, sha256
from pathlib import Path

from marketing.agent.ollama_client import Ollama
from marketing.agent.orchestrator import run
from marketing.creative import Inspector
from marketing.tools import Tools


def run_signature(repo, dataset, source_root=None):
    digest = sha256()
    sources = sorted((source_root or repo / "code").rglob("*.py"))
    inputs = sorted(p for p in dataset.rglob("*") if p.is_file())
    for root, paths in ((repo, sources), (dataset, inputs)):
        for path in paths:
            digest.update(path.relative_to(root).as_posix().encode())
            digest.update(b"\0")
            with path.open("rb") as stream:
                digest.update(file_digest(stream, "sha256").digest())
    return digest.hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--replay", action="store_true", help="test deterministic components without inference")
    parser.add_argument("--samples", action="store_true")
    parser.add_argument("--native", action="store_true")
    parser.add_argument("--case", action="append", help="select a case, repeat to select several")
    parser.add_argument("--directory", type=Path, help="intermediate run directory")
    parser.add_argument("--checkpoint", action="store_true", help="resume matching completed cases")
    parser.add_argument("--dataset", type=Path, help="path to the supplied challenge inputs")
    args = parser.parse_args()
    client = None if args.replay else Ollama()
    repo = Path(__file__).resolve().parents[1]
    dataset = (args.dataset or repo / "dataset").resolve()
    tools = Tools(dataset)
    requests = tools.samples if args.samples else tools.scored
    if args.case:
        missing = set(args.case) - requests.keys()
        if missing:
            parser.error("unknown case IDs " + ", ".join(sorted(missing)))
        requests = {key: requests[key] for key in dict.fromkeys(args.case)}
    root = repo / ".runs"
    mode = "replay" if args.replay else "live"
    name = ("selected" if len(args.case) > 1 else args.case[0]) if args.case else (
        "samples" if args.samples else "scored")
    directory = args.directory or root / mode / name
    signature = run_signature(repo, dataset, Path(__file__).resolve().parent) if args.checkpoint else None
    print(run(tools, requests, directory, client, native=args.native,
              inspector=Inspector(dataset), checkpoint=signature))


if __name__ == "__main__":
    main()
