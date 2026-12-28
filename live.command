#!/bin/zsh
set -eu
cd "${0:A:h}"
exec "$HOME/miniconda3/envs/caq/bin/python" -m airwrite.live "$@"
