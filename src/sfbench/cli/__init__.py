"""Command-line interface for sfbench."""

import argparse


def main() -> None:
    parser = argparse.ArgumentParser(prog="sfbench", description="Spoken-form benchmark scaffold")
    parser.parse_args()
    parser.print_help()


if __name__ == "__main__":
    main()
