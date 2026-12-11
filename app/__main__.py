"""Local text interface for the independently runnable core."""
import argparse
import os
import sys
from pathlib import Path

from app.core.builtin import register_core
from app.core.engine import Engine, Registry
from app.core.plugins import load_example
from app.core.providers import FreeProvider, LocalProvider, load_key
from app.core.storage import Storage


def main():
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')
    p = argparse.ArgumentParser(prog='Sutradhar')
    p.add_argument('command', nargs='*')
    p.add_argument('--data', type=Path, default=Path(os.environ.get('LOCALAPPDATA', Path.home())) / 'SutradharRebuild')
    p.add_argument('--dotenv', type=Path)
    p.add_argument('--dry-run', action='store_true')
    args = p.parse_args()
    storage = Storage(args.data / 'local.sqlite3')
    registry = Registry()
    register_core(registry, storage)
    load_example(Path(__file__).resolve().parents[1] / 'plugins' / 'example_plugin.py', registry, storage)
    models = tuple(m.strip() for m in os.environ.get('SUTRADHAR_FREE_MODELS','').split(',') if m.strip())
    def show(event, **data):
        if event == 'contract':
            for row in data['echoes']:
                print(' / '.join(row.values()))
    local = LocalProvider(os.environ.get('SUTRADHAR_OLLAMA_MODEL', ''))
    engine = Engine(storage, registry, providers=(FreeProvider(load_key(args.dotenv), models),), local_provider=local, emit=show)
    if not args.dry_run:
        for item, _, label in storage.due():
            print(f'Reminder due: {label or "Timer"}', flush=True)
            storage.acknowledge(item)
    if args.command:
        result = engine.submit(' '.join(args.command), dry_run=args.dry_run)
        if result.token and input('Approve this action? [y/N] ').strip().lower() == 'y':
            result = engine.confirm(result.token, trusted_local=True)
        print(result.message or result.status)
        return 0 if result.status in ('done','preview','cancelled') else 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
