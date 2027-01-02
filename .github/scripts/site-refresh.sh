#!/usr/bin/env bash
# Perfect Nations - ask the site to refresh, and pass only when it confirms that it holds this version.
# Used by .github/workflows/site-refresh.yml. Test: tools/tests/test_site_refresh.py
set -u
PUBLIC_SHA="${PUBLIC_SHA:-}"
TRIES="${TRIES:-10}"        # at most this many questions
LIMIT="${LIMIT:-1200}"      # no new question after this many seconds
NAP="${NAP:-1}"             # the tests set 0 to skip the waits
rest() { sleep $(( $1 * NAP )); }
SOURCE_SHA="${SOURCE_SHA:-$GITHUB_SHA}"   # the version of main that was copied
# Live Pages 1.23 reads the public copy; 1.22 and older read this repository. The site's answer may name a commit of
# either one, so the change can be installed, or undone, at any time.
holds() { # repository, the commit wanted, the commit the site named: is it that one, or a newer one?
  [ -n "$2" ] || return 1
  [ "$3" = "$2" ] && return 0
  place=$(gh api "repos/$1/compare/$2...$3" --jq .status 2>/dev/null) || return 1
  [ "$place" = identical ] || [ "$place" = ahead ]
}
why="the site was not asked"

rest 10
n=0
while [ "$n" -lt "$TRIES" ] && [ "$SECONDS" -lt "$LIMIT" ]; do
  n=$((n + 1))
  body=$(mktemp)
  code=$(curl -s -m 180 -X POST -H 'Content-Type: application/json' -d '{}' -o "$body" -w '%{http_code}' "$REFRESH_URL")
  status=$(jq -r '.status // empty' "$body" 2>/dev/null)
  sha=$(jq -r '.sha // empty' "$body" 2>/dev/null)
  failed=$(jq -r '(.failed // []) | length' "$body" 2>/dev/null)
  wait=20
  if [ "$code" = 200 ] && { [ "$status" = updated ] || [ "$status" = unchanged ]; }; then
    [ "$status" = updated ] && warm=yes
    if [ "${failed:-0}" != 0 ]; then
      why="the site could not read $failed file(s): $(jq -r '.failed | .[0:5] | join(", ")' "$body")"
    elif [ -z "$sha" ]; then
      why="the site could not read the newest version from GitHub"
    else
      if holds "${PUBLIC_REPO:-}" "${PUBLIC_SHA:-}" "$sha" || holds "$GITHUB_REPOSITORY" "$SOURCE_SHA" "$sha"; then
        echo "Try $n: $status, the site holds ${sha:0:8}."
        [ "${warm:-}" = yes ] && echo "warm=yes" >> "$GITHUB_OUTPUT"
        echo "The site is up to date (${sha:0:8}, try $n)." >> "$GITHUB_STEP_SUMMARY"
        exit 0
      fi
      why="the site holds ${sha:0:8}, not ${PUBLIC_SHA:0:8} of the public copy or ${SOURCE_SHA:0:8} of main"
    fi
    wait=65
  elif [ "$code" = 200 ] && [ "$status" = working ]; then
    # Live Pages 1.22: a refresh goes in turns; each answer says how many files are left. Not a failed try.
    left=$(jq -r '.left // 0' "$body" 2>/dev/null)
    [ "$(jq -r '.changed // 0' "$body" 2>/dev/null)" != 0 ] && warm=yes
    why="the refresh was still under way, with $left files left"
    echo "Working: $left files left."
    n=$((n - 1))
    rest 3
    continue
  elif [ "$status" = unreachable ]; then
    why="the site could not reach GitHub"
  elif [ "$status" = off ]; then
    why="Perfect Nations Live is switched off in the site's settings"
    echo "Try $n: $why."
    break
  elif [ "$code" = 429 ] || [ "$status" = busy ]; then
    why="the site was busy with another refresh"
    wait=65
  elif [ "$code" = 000 ]; then
    why="the site did not answer"
  else
    why="the site answered with error $code"
  fi
  echo "Try $n: $why."
  rest "$wait"
done

echo "::error title=The site did not refresh::After $n tries: $why. The change is on main, but the site may still show the older version. Run site-refresh again, or use Settings > Perfect Nations Live > Refresh now."
echo "The site did NOT refresh after $n tries: $why." >> "$GITHUB_STEP_SUMMARY"
exit 1
