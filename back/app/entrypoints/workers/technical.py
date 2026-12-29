"""Independent technical collector entry point."""
import sys
from app.entrypoints.workers.queue_worker import main as run


def main():
    if any(arg == "--role" or arg.startswith("--role=") for arg in sys.argv[1:]):
        raise SystemExit("Role is fixed by this entry point")
    sys.argv.extend(["--role", "technical"])
    return run()


if __name__ == "__main__":
    raise SystemExit(main())
