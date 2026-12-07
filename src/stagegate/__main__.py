"""python -m stagegate serve | reset | seed"""
import shutil
import sys
from pathlib import Path

from .config import Config
from .server import serve


def main(argv=None):
    cmd = (argv or sys.argv[1:] or ["serve"])[0]
    cfg = Config()
    if cmd == "serve":
        serve(cfg)
    elif cmd == "reset":
        shutil.rmtree(Path(cfg.state_dir), ignore_errors=True)
        print(f"removed {cfg.state_dir}; next 'serve' creates a fresh demo database")
    else:
        print("usage: python -m stagegate [serve|reset]")
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
