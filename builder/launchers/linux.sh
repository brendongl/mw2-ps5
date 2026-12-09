#!/bin/sh
# MW2 for PS5 builder: opens the builder's window in your browser.
#   ./build-mw2-ps5.sh                      the window
#   ./build-mw2-ps5.sh --no-window --iso /path/to/your.iso     in this terminal
here=$(cd -- "$(dirname -- "$0")" && pwd)
python="$here/app/tools/python/bin/python3"
if [ ! -x "$python" ]; then
    echo "The builder's tools are missing ($python)."
    echo "Unpack the whole download and run this script from the unpacked folder."
    exit 1
fi
exec "$python" -u "$here/app/source/builder/app.py" "$@"
