#!/usr/bin/env bash
# Checks a running deployment from the outside.
#
#   scripts/smoke_test.sh <base-url> [expected-git-sha]
#
# With a SHA, waits until that commit is the one being served.
# With API_TOKEN set, also creates, follows and deletes a link.
set -euo pipefail

base="${1%/}"
expected_sha="${2:-}"
deadline=$((SECONDS + ${TIMEOUT:-600}))

fail() {
  echo "FAIL: $*" >&2
  exit 1
}

status() { curl --silent --max-time 60 --output /dev/null --write-out '%{http_code}' "$@" || true; }

expect() {
  local want="$1" name="$2" got
  shift 2
  got="$(status "$@")"
  [[ "$got" == "$want" ]] || fail "$name returned $got, expected $want"
  echo "ok: $name ($got)"
}

echo "Waiting for $base ${expected_sha:+to serve $expected_sha}"
until version="$(curl --silent --fail --max-time 60 "$base/version")" &&
  [[ -z "$expected_sha" || "$version" == *"\"$expected_sha\""* ]]; do
  ((SECONDS < deadline)) || fail "timed out; last version response: ${version:-none}"
  sleep 5
done
echo "ok: version $version"

expect 200 "readiness" "$base/health/ready"
expect 401 "write without a token" -X POST "$base/api/links"

if [[ -n "${API_TOKEN:-}" ]]; then
  auth=(-H "Authorization: Bearer $API_TOKEN")
  alias="smoke-$RANDOM$RANDOM"
  expect 201 "create link" "${auth[@]}" -H 'Content-Type: application/json' \
    -d "{\"url\": \"https://example.com/\", \"alias\": \"$alias\"}" "$base/api/links"
  expect 307 "follow link" "$base/$alias"
  expect 204 "delete link" "${auth[@]}" -X DELETE "$base/api/links/$alias"
  expect 404 "deleted link" "$base/$alias"
fi

echo "Smoke test passed"
