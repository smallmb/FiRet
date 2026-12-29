"""Independent stock collector entry point."""
import sys
from app.entrypoints.workers.market_scheduler import main as run


def main():
    if any(arg == "--scope" or arg.startswith("--scope=") for arg in sys.argv[1:]):
        raise SystemExit("Role is fixed by this entry point")
    sys.argv.extend(["--scope", "stock"])
    return run()


if __name__ == "__main__":
    raise SystemExit(main())
