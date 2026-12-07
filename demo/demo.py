"""Offline demonstration of two text utilities used by the Fatima prototype."""
import argparse

from dialect import emiratize
from normalize import normalize_transcript

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("text", help="Arabic sample text")
    parser.add_argument("--mode", choices=("dialect", "transcript"), default="dialect")
    args = parser.parse_args()
    transform = emiratize if args.mode == "dialect" else normalize_transcript
    print(transform(args.text))

if __name__ == "__main__":
    main()
