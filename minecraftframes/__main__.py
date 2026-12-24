import sys

from minecraftframes import bootstrap

if __name__ == "__main__":
    bootstrap.ready(sys.argv[1:])
    from minecraftframes.cli import main

    sys.exit(main())
