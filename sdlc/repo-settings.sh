#!/usr/bin/env bash
# Applies the repository settings of the SDLC baseline (sdlc/README.md) to every repository of
# the project. Run it once by the Owner, from a terminal where `gh` is signed in with admin rights
# on the repositories. It is idempotent: running it again updates the same rulesets by name.
#
#   sdlc/repo-settings.sh --dry-run          # print what would change
#   sdlc/repo-settings.sh                    # apply to every repository
#   sdlc/repo-settings.sh docforge           # apply to the named repositories only
#
# What it sets on each repository:
#   - squash merge only, PR title as the commit title, delete the branch after merging;
#   - Dependabot alerts and security updates, secret scanning with push protection and private
#     vulnerability reporting;
#   - ruleset "main": pull request required, no force-push, no deletion, linear history;
#   - ruleset "release-tags": release tags (v*, toolkit-v*, template-v*) cannot be moved or
#     deleted; creating them stays allowed for the release workflows.
#   - required status checks on "main": each repository's own CI gate (REQUIRED_CHECKS below);
#     the hygiene checks join once a repository switches them to `enforce: true`.
#
#   sdlc/repo-settings.sh --report           # show classic branch protection left on "main"
set -euo pipefail

OWNER="cesarcastrocuba"
ALL_REPOS=(
  handbookforge handbooks-hub handbooks-template handbook-sample-01
  handbook-solutions-architecture handbook-software-architecture handbook-enterprise-architecture
  docforge docforge-solutions-architecture docforge-software-architecture
  docforge-enterprise-architecture
)

DRY_RUN=0
REPORT=0
REPOS=()
for arg in "$@"; do
  case "$arg" in
    --dry-run) DRY_RUN=1 ;;
    --report) REPORT=1 ;;
    -h|--help) sed -n '2,19p' "$0"; exit 0 ;;
    *) REPOS+=("$arg") ;;
  esac
done
[ ${#REPOS[@]} -eq 0 ] && REPOS=("${ALL_REPOS[@]}")

run() {
  if [ "$DRY_RUN" -eq 1 ]; then
    echo "  would run: gh api $*"
  else
    gh api "$@" > /dev/null
  fi
}

# Creates the named ruleset or replaces the one that already has that name.
apply_ruleset() {
  local repo="$1" name="$2" body="$3" id
  id=$(gh api "repos/$OWNER/$repo/rulesets" --jq ".[] | select(.name == \"$name\") | .id" || true)
  if [ -n "$id" ]; then
    if [ "$DRY_RUN" -eq 1 ]; then echo "  would update ruleset $name ($id)"; return; fi
    printf '%s' "$body" | gh api -X PUT "repos/$OWNER/$repo/rulesets/$id" --input - > /dev/null
  else
    if [ "$DRY_RUN" -eq 1 ]; then echo "  would create ruleset $name"; return; fi
    printf '%s' "$body" | gh api -X POST "repos/$OWNER/$repo/rulesets" --input - > /dev/null
  fi
}

# The check names each repository's CI reports on pull requests (job names, or job display names).
declare -A REQUIRED_CHECKS=(
  [handbookforge]="checks quickstart template-install publication-build"
  [handbooks-hub]="checks portal-preview"
  [handbooks-template]="Fast checks"
  [handbook-sample-01]="Fast checks"
  [handbook-solutions-architecture]="Fast checks"
  [handbook-software-architecture]="Fast checks"
  [handbook-enterprise-architecture]="Fast checks"
  [docforge]="tests sensitive-data"
  [docforge-solutions-architecture]="documents"
  [docforge-software-architecture]="documents"
  [docforge-enterprise-architecture]="documents"
)

# Prints the "main" ruleset for one repository, with its required checks.
main_ruleset() {
  local repo="$1" checks="" name
  local -a names=()
  case "${REQUIRED_CHECKS[$repo]:-}" in
    "Fast checks") names=("Fast checks") ;;
    *) read -r -a names <<< "${REQUIRED_CHECKS[$repo]:-}" ;;
  esac
  for name in "${names[@]}"; do
    checks+="${checks:+,}{\"context\": \"$name\"}"
  done
  printf '%s' "${MAIN_RULESET%]*}"
  if [ -n "$checks" ]; then
    printf ',\n    {"type": "required_status_checks", "parameters": {"strict_required_status_checks_policy": false, "do_not_enforce_on_create": false, "required_status_checks": [%s]}}' "$checks"
  fi
  printf '\n  ]\n}'
}

MAIN_RULESET='{
  "name": "main",
  "target": "branch",
  "enforcement": "active",
  "conditions": {"ref_name": {"include": ["~DEFAULT_BRANCH"], "exclude": []}},
  "rules": [
    {"type": "deletion"},
    {"type": "non_fast_forward"},
    {"type": "required_linear_history"},
    {"type": "pull_request", "parameters": {
      "required_approving_review_count": 0,
      "dismiss_stale_reviews_on_push": false,
      "require_code_owner_review": false,
      "require_last_push_approval": false,
      "required_review_thread_resolution": false,
      "allowed_merge_methods": ["squash"]
    }}
  ]
}'

TAG_RULESET='{
  "name": "release-tags",
  "target": "tag",
  "enforcement": "active",
  "conditions": {"ref_name": {"include": ["refs/tags/v*", "refs/tags/toolkit-v*", "refs/tags/template-v*"], "exclude": []}},
  "rules": [
    {"type": "deletion"},
    {"type": "non_fast_forward"},
    {"type": "update"}
  ]
}'

if [ "$REPORT" -eq 1 ]; then
  for repo in "${REPOS[@]}"; do
    if out=$(gh api "repos/$OWNER/$repo/branches/main/protection" 2>/dev/null); then
      echo "$repo: classic protection on main (remove it; the rulesets replace it):"
      printf '%s' "$out" | python3 -c 'import json,sys; d=json.load(sys.stdin); print("  checks:", (d.get("required_status_checks") or {}).get("contexts"), "| reviews:", bool(d.get("required_pull_request_reviews")), "| admins:", d["enforce_admins"]["enabled"])'
      echo "  remove: gh api -X DELETE repos/$OWNER/$repo/branches/main/protection"
    else
      echo "$repo: no classic protection on main"
    fi
  done
  exit 0
fi

for repo in "${REPOS[@]}"; do
  echo "== $OWNER/$repo"
  run -X PATCH "repos/$OWNER/$repo" \
    -F allow_squash_merge=true -F allow_merge_commit=false -F allow_rebase_merge=false \
    -F delete_branch_on_merge=true \
    -f squash_merge_commit_title=PR_TITLE -f squash_merge_commit_message=PR_BODY
  run -X PUT "repos/$OWNER/$repo/vulnerability-alerts"
  run -X PUT "repos/$OWNER/$repo/automated-security-fixes"
  run -X PUT "repos/$OWNER/$repo/private-vulnerability-reporting"
  run -X PATCH "repos/$OWNER/$repo" \
    -f "security_and_analysis[secret_scanning][status]=enabled" \
    -f "security_and_analysis[secret_scanning_push_protection][status]=enabled"
  apply_ruleset "$repo" main "$(main_ruleset "$repo")"
  apply_ruleset "$repo" release-tags "$TAG_RULESET"
done
echo "Done. Check one repository under Settings > Rules > Rulesets."
