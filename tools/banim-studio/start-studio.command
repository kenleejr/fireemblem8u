#!/bin/zsh
set -e

STUDIO_DIR="${0:A:h}"
cd "$STUDIO_DIR"

if [[ ! -d node_modules ]]; then
  npm install
fi

(sleep 2; open "http://localhost:3000") &
npm run dev
