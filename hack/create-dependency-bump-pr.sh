#!/usr/bin/env bash
# Creates the umbrella chart's dependency bump PR, or updates it in place
# if one is already open for this branch.
#
# Env vars:
#   CHART_DIR          - required, path to the umbrella chart directory
#   BRANCH             - required, the pushed branch name
#   NEXT_CHART_VERSION - required, the new umbrella chart version
#   CHANGELOG_BULLETS  - required, "- Updated ..." lines (from detect step)
#   GH_TOKEN           - required, token with pull-request write access
#   GITHUB_REPOSITORY  - required, "owner/repo" (set by the Actions runner)
set -euo pipefail

: "${CHART_DIR:?CHART_DIR must be set}"
: "${BRANCH:?BRANCH must be set}"
: "${NEXT_CHART_VERSION:?NEXT_CHART_VERSION must be set}"
: "${CHANGELOG_BULLETS:?CHANGELOG_BULLETS must be set}"
: "${GH_TOKEN:?GH_TOKEN must be set}"
: "${GITHUB_REPOSITORY:?GITHUB_REPOSITORY must be set}"

chart_name="$(basename "${CHART_DIR}")"
title="Update ${chart_name} dependencies"
body_file="$(mktemp)"
{
  echo "This PR was created automatically after Release Charts published a new version of one or more subcharts used by ${chart_name}."
  echo
  echo "Changes:"
  printf '%s' "${CHANGELOG_BULLETS}"
  # GitHub Actions strips the trailing newline from a multiline step
  # output, so CHANGELOG_BULLETS may not end with one — without this,
  # the next line gets appended directly onto the last bullet.
  echo
  echo "- Regenerated Chart.lock"
  echo "- Bumped ${chart_name} to ${NEXT_CHART_VERSION}"
} > "${body_file}"

existing="$(gh pr list --repo "${GITHUB_REPOSITORY}" --head "${BRANCH}" --state open --json number --jq '.[0].number // empty')"
if [[ -n "${existing}" ]]; then
  gh pr edit "${existing}" --repo "${GITHUB_REPOSITORY}" --title "${title}" --body-file "${body_file}"
  echo "updated PR #${existing}"
else
  gh pr create --repo "${GITHUB_REPOSITORY}" --base master --head "${BRANCH}" --title "${title}" --body-file "${body_file}"
fi
