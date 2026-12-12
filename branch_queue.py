#!/usr/bin/env python3
"""Entry point: python3 branch_queue.py"""
from branch.cli import BranchCLI


def main() -> None:
    BranchCLI().run()


if __name__ == "__main__":
    main()
