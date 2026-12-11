import sys

from .app import main

if __name__ == "__main__":          # `python -m sutradhar` only: importing this module must not start the app
    sys.exit(main())
