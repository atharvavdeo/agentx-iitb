#!/bin/sh
# Pack the agent (runtime files only) into public/py/bundle.zip for Pyodide.
set -e
cd "$(dirname "$0")"
ROOT=..
STAGE=$(mktemp -d)
mkdir -p "$STAGE/anticipate" "$STAGE/ps1-anticipatory-commerce"
cp $ROOT/anticipate/*.py $ROOT/anticipate/*.json "$STAGE/anticipate/"
cp $ROOT/ps1-anticipatory-commerce/search.py $ROOT/ps1-anticipatory-commerce/catalogue.csv "$STAGE/ps1-anticipatory-commerce/"
cp live.py "$STAGE/live.py"
rm -f public/py/bundle.zip
(cd "$STAGE" && zip -qr9 - .) > public/py/bundle.zip
rm -rf "$STAGE"
ls -lh public/py/bundle.zip
