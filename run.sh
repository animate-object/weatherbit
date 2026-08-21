
#!/usr/bin/env bash
# Local dev runner.
#
# Usage:
#   ./run.sh              # runs the Flask dev server (default)
#   ./run.sh --gunicorn   # runs gunicorn instead
#   ./run.sh -g           # short flag
#
# Env vars are loaded from .env via `uv run --env-file`.
 
set -euo pipefail
 
ENV_FILE=".env"
APP_MODULE="app:app"     # module:variable for gunicorn / flask CLI target
FLASK_APP="app.py"       # entry file for the Flask dev server
HOST="0.0.0.0"
PORT="${PORT:-5001}"
 
USE_GUNICORN=false
 
for arg in "$@"; do
  case "$arg" in
    -g|--gunicorn)
      USE_GUNICORN=true
      ;;
    -h|--help)
      echo "Usage: $0 [-g|--gunicorn]"
      echo "  (no flag)     run the Flask dev server"
      echo "  -g, --gunicorn   run gunicorn instead"
      exit 0
      ;;
    *)
      echo "Unknown option: $arg" >&2
      echo "Usage: $0 [-g|--gunicorn]" >&2
      exit 1
      ;;
  esac
done
 
if [ ! -f "$ENV_FILE" ]; then
  echo "Warning: $ENV_FILE not found — running with whatever is already in the environment." >&2
fi
 
if [ "$USE_GUNICORN" = true ]; then
  echo "Starting gunicorn on ${HOST}:${PORT} ..."
  exec uv run --env-file "$ENV_FILE" gunicorn "$APP_MODULE" \
    --bind "${HOST}:${PORT}" \
    --workers "${WEB_CONCURRENCY:-2}" \
    --reload
else
  echo "Starting Flask dev server on ${HOST}:${PORT} ..."
  export FLASK_APP="$FLASK_APP"
  export FLASK_DEBUG=1
  exec uv run --env-file "$ENV_FILE" flask run --host "$HOST" --port "$PORT"
fi
 
