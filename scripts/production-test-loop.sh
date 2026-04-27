#!/usr/bin/env bash
set -euo pipefail

usage() {
  cat <<'EOF'
Usage: production-test-loop.sh --config <path> [--report-dir <dir>] [--tester-bin <path>]

Runs ethernet production tests in a loop:
1. Prompt for serial number
2. Run ethernet-tester
3. Rename report to <serial>-ethernet-test-<timestamp>.json
4. Repeat until Ctrl+C

Options:
  --config <path>      YAML config passed to ethernet-tester run (required)
  --report-dir <dir>   Directory for final reports (default: reports)
  --tester-bin <path>  Path to ethernet-tester binary (default: ethernet-tester)
  -h, --help           Show this help
EOF
}

config_path=""
report_dir="reports"
tester_bin="${ETHERNET_TESTER_BIN:-ethernet-tester}"

while [[ $# -gt 0 ]]; do
  case "$1" in
    --config)
      config_path="${2:-}"
      shift 2
      ;;
    --report-dir)
      report_dir="${2:-}"
      shift 2
      ;;
    --tester-bin)
      tester_bin="${2:-}"
      shift 2
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    *)
      echo "Unknown argument: $1" >&2
      usage
      exit 2
      ;;
  esac
done

if [[ -z "$config_path" ]]; then
  echo "Missing required option: --config" >&2
  usage
  exit 2
fi

if [[ ! -f "$config_path" ]]; then
  echo "Config file not found: $config_path" >&2
  exit 1
fi

if [[ "$EUID" -ne 0 ]]; then
  echo "This script must run as root. Example:" >&2
  echo "  sudo ./scripts/production-test-loop.sh --config $config_path" >&2
  exit 1
fi

if [[ "$tester_bin" == */* ]]; then
  if [[ ! -x "$tester_bin" ]]; then
    echo "Tester binary is not executable: $tester_bin" >&2
    exit 1
  fi
else
  if ! command -v "$tester_bin" >/dev/null 2>&1; then
    echo "Could not find '$tester_bin' in PATH." >&2
    echo "Pass --tester-bin <path> or set ETHERNET_TESTER_BIN." >&2
    exit 1
  fi
fi

mkdir -p "$report_dir"

child_pid=""
current_tmp_dir=""

cleanup_run_state() {
  if [[ -n "$child_pid" ]] && kill -0 "$child_pid" 2>/dev/null; then
    kill -INT "$child_pid" 2>/dev/null || true
    wait "$child_pid" 2>/dev/null || true
  fi
  child_pid=""

  if [[ -n "$current_tmp_dir" ]] && [[ -d "$current_tmp_dir" ]]; then
    rm -rf -- "$current_tmp_dir"
  fi
  current_tmp_dir=""
}

on_interrupt() {
  echo
  echo "Interrupt received. Aborting production loop."
  cleanup_run_state
  exit 130
}

trap on_interrupt INT TERM
trap cleanup_run_state EXIT

sanitize_serial() {
  local raw="$1"
  # Limit serials to filename-safe characters used in production labels.
  if [[ "$raw" =~ ^[A-Za-z0-9._-]+$ ]]; then
    printf '%s' "$raw"
    return 0
  fi
  return 1
}

build_unique_destination() {
  local base_dir="$1"
  local serial="$2"
  local timestamp="$3"
  local candidate="$base_dir/${serial}-ethernet-test-${timestamp}.json"

  if [[ ! -e "$candidate" ]]; then
    printf '%s' "$candidate"
    return 0
  fi

  local n=1
  while :; do
    candidate="$base_dir/${serial}-ethernet-test-${timestamp}-${n}.json"
    if [[ ! -e "$candidate" ]]; then
      printf '%s' "$candidate"
      return 0
    fi
    n=$((n + 1))
  done
}

echo "Production test loop started. Press Ctrl+C to abort."

while :; do
  read -r -p "Enter serial (Ctrl+C to exit): " serial_input

  if [[ -z "$serial_input" ]]; then
    echo "Serial cannot be empty."
    continue
  fi

  if ! serial="$(sanitize_serial "$serial_input")"; then
    echo "Invalid serial '$serial_input'. Allowed: A-Z a-z 0-9 . _ -"
    continue
  fi

  current_tmp_dir="$(mktemp -d "$report_dir/.run-${serial}.XXXXXX")"

  echo "Running test for serial '$serial'..."
  "$tester_bin" run --config "$config_path" --report-dir "$current_tmp_dir" &
  child_pid=$!

  set +e
  wait "$child_pid"
  run_rc=$?
  set -e
  child_pid=""

  mapfile -t generated_reports < <(find "$current_tmp_dir" -maxdepth 1 -type f -name 'ethernet-test-*.json' -print | sort)

  if [[ ${#generated_reports[@]} -eq 0 ]]; then
    echo "No report generated for serial '$serial'. Exit code: $run_rc"
    rm -rf -- "$current_tmp_dir"
    current_tmp_dir=""
    continue
  fi

  report_src="${generated_reports[-1]}"
  report_name="$(basename "$report_src")"

  if [[ "$report_name" =~ ^ethernet-test-(.+)\.json$ ]]; then
    timestamp="${BASH_REMATCH[1]}"
  else
    timestamp="$(date -u +%Y%m%dT%H%M%SZ)"
  fi

  report_dst="$(build_unique_destination "$report_dir" "$serial" "$timestamp")"
  mv -- "$report_src" "$report_dst"

  rm -rf -- "$current_tmp_dir"
  current_tmp_dir=""

  if [[ "$run_rc" -eq 0 ]]; then
    echo "PASS: serial '$serial' -> $(basename "$report_dst")"
  else
    echo "FAIL (exit $run_rc): serial '$serial' -> $(basename "$report_dst")"
  fi

done
