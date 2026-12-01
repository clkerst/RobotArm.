"""Record the hash of the reviewed verification plan."""

import argparse
from pathlib import Path

from ci_support import sha256
from run_ci import BASELINE, CONFIG, read_config


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    root = parser.parse_args().root.resolve()
    read_config(root)
    (root / BASELINE).write_text(sha256(root / CONFIG) + "  " + CONFIG + "\n")
    print(f"Froze {CONFIG} in {BASELINE}")


if __name__ == "__main__":
    main()
