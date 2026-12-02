#!/usr/bin/env python
"""Generate the seeded synthetic helpdesk demo data.

Usage: uv run python examples/helpdesk/generate.py --out examples/helpdesk
"""

from __future__ import annotations

import argparse
from pathlib import Path

from shadow_eval.demo import SEED, generate_demo


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=Path(__file__).parent)
    parser.add_argument("--seed", type=int, default=SEED)
    args = parser.parse_args()
    paths = generate_demo(args.out, seed=args.seed)
    print(f"Wrote demo data to {paths.agent.parent}")
    print(f"Expected counts: {paths.expected}")


if __name__ == "__main__":
    main()
