#!/usr/bin/env bash
# Applies the dependency bumps detected by detect-dependency-bumps.sh:
# updates Chart.yaml, patch-bumps the umbrella chart itself, regenerates
# Chart.lock, lints, inserts a CHANGELOG.md entry, and verifies only the
# expected three files changed.
#
# Env vars:
#   CHART_DIR          - required, path to the umbrella chart directory
#   BUMP_LIST          - required, "<name>=<version>" lines (from detect step)
#   CHANGELOG_BULLETS  - required, "- Updated ..." lines (from detect step)
#   CHANGELOG_STYLE    - optional, layout of the new CHANGELOG.md entry,
#                        matching what the chart's CHANGELOG already uses:
#                          compact (default) - bullets directly under
#                            "### Changed", entry closed by a "---" line
#                            (kubex-automation-stack)
#                          spaced - blank line after "### Changed", no
#                            "---" separator (kubex-autotuner)
#   GITHUB_OUTPUT      - required (set by the Actions runner)
#
# Outputs (via $GITHUB_OUTPUT):
#   next_chart_version - the new umbrella chart version
set -euo pipefail

: "${CHART_DIR:?CHART_DIR must be set}"
CHART_DIR="${CHART_DIR%/}"
: "${BUMP_LIST:?BUMP_LIST must be set}"
: "${CHANGELOG_BULLETS:?CHANGELOG_BULLETS must be set}"
: "${GITHUB_OUTPUT:?GITHUB_OUTPUT must be set}"
changelog_style="${CHANGELOG_STYLE:-compact}"
if [[ "${changelog_style}" != "compact" && "${changelog_style}" != "spaced" ]]; then
  echo "::error::CHANGELOG_STYLE must be 'compact' or 'spaced', got: ${changelog_style}"
  exit 1
fi

chart_file="${CHART_DIR}/Chart.yaml"

while IFS='=' read -r name version; do
  [[ -z "${name}" ]] && continue
  yq eval -i "(.dependencies[] | select(.name == \"${name}\") | .version) = \"${version}\"" "${chart_file}"
done <<< "${BUMP_LIST}"

current_chart_version="$(yq eval '.version' "${chart_file}")"
if [[ ! "${current_chart_version}" =~ ^([0-9]+)\.([0-9]+)\.([0-9]+)$ ]]; then
  echo "::error::unexpected chart version format: ${current_chart_version}"
  exit 1
fi
major="${BASH_REMATCH[1]}"; minor="${BASH_REMATCH[2]}"; patch="${BASH_REMATCH[3]}"
next_chart_version="${major}.${minor}.$((patch + 1))"
yq eval -i ".version = \"${next_chart_version}\"" "${chart_file}"
echo "next_chart_version=${next_chart_version}" >> "$GITHUB_OUTPUT"

# A patch release ships everything on master. Require a maintainer to
# promote or clear pending release notes before publishing.
unversioned_content="$(awk '
  /^## \[(Unversioned changes|Unreleased)\]/ { capture = 1; next }
  /^## \[|^---/ { capture = 0; next }
  capture && /^###/ { next }
  capture && NF > 0 { print }
' "${CHART_DIR}/CHANGELOG.md")"
if [[ -n "${unversioned_content}" ]]; then
  echo "::error::${CHART_DIR}/CHANGELOG.md has pending release notes. Promote or clear them before publishing ${next_chart_version}:" >&2
  echo "${unversioned_content}" >&2
  exit 1
fi

helm dependency update "${CHART_DIR}"
lint_args=()
if [[ -f "${CHART_DIR}/values-edit.yaml" ]]; then
  lint_args=(-f "${CHART_DIR}/values-edit.yaml")
fi
helm lint "${CHART_DIR}" "${lint_args[@]}"

changelog_date="$(date -u +%F)"
entry_file="$(mktemp)"
trap 'rm -f "$entry_file"' EXIT
{
  echo "## [${next_chart_version}] - ${changelog_date}"
  echo
  echo "### Changed"
  if [[ "${changelog_style}" == "spaced" ]]; then
    echo
  fi
  printf '%s\n' "${CHANGELOG_BULLETS%$'\n'}"
  if [[ "${changelog_style}" == "compact" ]]; then
    echo "---"
  fi
  echo
} > "${entry_file}"

awk -v entryfile="${entry_file}" '
  BEGIN { while ((getline line < entryfile) > 0) entry = entry line "\n"; inserted = 0 }
  /^## \[[0-9]/ && !inserted { printf "%s", entry; inserted = 1 }
  { print }
  END { if (!inserted) { print "ERROR: no versioned changelog entry found" > "/dev/stderr"; exit 1 } }
' "${CHART_DIR}/CHANGELOG.md" > "${CHART_DIR}/CHANGELOG.md.new"
mv "${CHART_DIR}/CHANGELOG.md.new" "${CHART_DIR}/CHANGELOG.md"

git add "${CHART_DIR}/Chart.yaml" "${CHART_DIR}/Chart.lock" "${CHART_DIR}/CHANGELOG.md"
changed="$(git diff --cached --name-only | sort | tr '\n' ' ')"
expected="${CHART_DIR}/CHANGELOG.md ${CHART_DIR}/Chart.lock ${CHART_DIR}/Chart.yaml "
if [[ "${changed}" != "${expected}" ]]; then
  echo "::error::unexpected file set staged: ${changed}"
  exit 1
fi
