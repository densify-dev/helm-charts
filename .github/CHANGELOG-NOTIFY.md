# Weekly Kubex release email operations

## Architecture

`.github/workflows/changelog-notify.yml` runs each Monday at 09:00 UTC. The Python script compares the last successful checkpoint with the current commit, selects primary charts whose `Chart.yaml` changed, and composes their changelog and adopted dependency notes. If no notification has content, it makes no SendGrid request. A successful production run advances `refs/changelog-notify/last-successful` as before.

For each prepared notification the script creates a [Marketing Campaigns Single Send](https://www.twilio.com/docs/sendgrid/api-reference/single-sends/create-single-send) addressed to one contact list, then [schedules it with `send_at: now`](https://www.twilio.com/docs/sendgrid/api-reference/single-sends/schedule-single-send). Scheduling is not proof of delivery. Inspect Marketing > Single Sends for campaign history and [statistics](https://www.twilio.com/docs/sendgrid/api-reference/marketing-campaign-stats/get-single-send-stats-by-id). The subject, release content and branding are generated as before. The footer uses the [Marketing Campaigns code editor unsubscribe tags](https://www.twilio.com/docs/sendgrid/ui/sending-email/code-editor), plus the verified sender's mailing address and [Kubex Privacy Policy](https://kubex.ai/legal/privacy/). The older `<%asm_*%>` tags are Email API tags and must not be used in Marketing Campaigns.

SendGrid applies list membership, group unsubscribes, global unsubscribes and applicable suppressions. There is no suppression bypass in the payload. Unsubscribed contacts can remain in the contact list while SendGrid suppresses delivery; list size is not the active, deliverable subscriber count. Keep the verified sender's From name, From email, Reply-To email and physical address accurate; the workflow reads that sender record and uses its sender replacement tags in the footer.

## Configure GitHub and SendGrid

Configure repository **Secrets**: `SENDGRID_MARKETING_API_KEY` and `SUBSCRIBERS_KUBEX_AUTOMATION_STACK`. Use the dedicated Marketing Campaigns key: Marketing Full Access for list, sender, contact-list membership and Single Send read, creation and scheduling; Sender Authentication Read and Unsubscribe Groups Read for metadata checks. The workflow does not need Mail Send, Scheduled Sends or suppression writes. The SendGrid permissions reference lists `marketing.read`, contact management write and `asm.groups.read`; confirm the effective scopes of this key through the test campaign before production. Verify these operations against the dedicated test list before production use; the [API key permissions page](https://www.twilio.com/docs/sendgrid/ui/account-and-settings/api-keys) distinguishes Marketing from legacy Marketing Campaigns permissions. Avoid granting Mail Send or suppression-management write access solely for this workflow. The legacy `SENDGRID_API_KEY` is not used by this workflow; assess other workflows before removing it. An authentication or permission failure appears as HTTP 401 or 403.

Configure repository **Variables**:

| Variable | Value |
| --- | --- |
| `SENDGRID_LIST_ID` | UUID of `Kubex Weekly Release Updates` |
| `SENDGRID_TEST_LIST_ID` | UUID of `Kubex Release Updates - Test` |
| `SENDGRID_UNSUBSCRIBE_GROUP_ID` | Positive integer ID of production `Kubex Weekly Release Updates` group |
| `SENDGRID_TEST_UNSUBSCRIBE_GROUP_ID` | Positive integer ID of `Kubex Release Updates - Test` group |
| `SENDGRID_SENDER_ID` | Positive integer ID of the verified sender identity |

Find list UUIDs under Marketing > Contacts or the [Lists API](https://www.twilio.com/docs/sendgrid/api-reference/lists/get-all-lists). Find group IDs under Marketing > Unsubscribe Groups or the [group API](https://www.twilio.com/docs/sendgrid/api-reference/suppressions-unsubscribe-groups/get-information-on-a-single-suppression-group). Find the sender ID under Settings > Sender Authentication or the [Marketing Senders API](https://www.twilio.com/docs/sendgrid/api-reference/senders/get-all-senders). The workflow reads the sender array and requires the configured sender's `verified.status` to be `true`, plus a From name, From email, Reply-To email and physical mailing address. Its record is the source of truth; no sender identity or address is duplicated in repository configuration. The workflow reads resource metadata and checks list/group names before live creation; it does not request contact records. Configure the production signup form under Marketing > Signup Forms so **Add contacts to** is exactly `Kubex Weekly Release Updates`. A form set to All Contacts alone does not enroll contacts in this campaign. Manage internal test recipients only in `Kubex Release Updates - Test`; keep its unsubscribe group hidden from the public subscription preferences page.

Keep `SUBSCRIBERS_KUBEX_AUTOMATION_STACK` until production cutover is complete. Before the first production campaign, the workflow upserts these legacy opted-in addresses into the production list; this changes list membership only and does not clear group or global suppressions. `SUBSCRIBERS_TEST` is no longer read by this workflow and may be removed after test validation. The prior hardcoded unsubscribe group ID and subscriber secret mapping have been removed from the repository config. Other SendGrid users should be assessed separately before changing a shared API key.

## Safe preview and test

Manual `workflow_dispatch` has `execution_mode` choices `test` (the default), `dry-run`, and `production`. Scheduled Monday runs always use `production`. The `before` input selects a comparison baseline for `test` and `dry-run`; use a prior release commit to test even when the production checkpoint has no new releases. Test and dry-run runs never advance that checkpoint.

Select `dry-run` to export HTML and a redacted JSON Single Send payload in the `changelog-email-preview-*` artifact. Dry run checks both environments' ID formats and separation but needs no API key and makes no SendGrid requests. The payload replaces account IDs with labels and contains no subscriber addresses. SendGrid replaces footer tags only on delivery.

Select `test` for an authorized live test. It uses only the test list and test unsubscribe group, and prefixes the subject and campaign name with `[TEST]`. Each workflow attempt gets a separate test campaign so the same range can be tested repeatedly. Select `production` explicitly for a manual production run on the default branch; it uses the production checkpoint and production list/group. Production runs never fall back to test resources, and test runs never fall back to production resources.

Validate the lifecycle with a dedicated test contact and list:

1. Add an internal address to `Kubex Release Updates - Test` in SendGrid.
2. Trigger `dry-run` with a known release range and inspect the HTML and redacted payload artifact.
3. Trigger `test` with that range; confirm the campaign appears under Marketing > Single Sends.
4. Confirm only test-list recipients receive it. Verify subject, From name/email, Reply-To address, content, branding, privacy link, physical address and unsubscribe link.
5. Unsubscribe using the test email and confirm the contact appears under `Kubex Release Updates - Test` unsubscribes.
6. Trigger another `test` campaign and verify SendGrid suppresses delivery to that address. Check suppression records and statistics; absence from an inbox alone is inconclusive.
7. Confirm the production unsubscribe group, public preferences page and `refs/changelog-notify/last-successful` were unaffected.
8. Use the production signup form with a separate internal address and confirm it appears in `Kubex Weekly Release Updates`. Do not send a production campaign solely for this check.
9. Try subscribing again after a test-group unsubscribe. A form submission may leave suppression in place; verify group status. After validation, restore the internal test recipient by removing its **test group** suppression in SendGrid with that recipient's explicit consent, then confirm a later test delivery. Never clear suppressions automatically. Do not test global unsubscribe with an address that must continue to receive production updates.

## Failures and recovery

The script validates UUID and integer formats, requires separate production/test IDs, and checks list/group names and sender verification before live creation. HTTP 400/404 can indicate an invalid resource or payload. HTTP 401/403 indicates a key or scope problem. HTTP 429 or 5xx may be rate limiting or a transient SendGrid failure. Metadata reads and campaign searches retry transient errors; create and schedule calls do not, because their outcome can be ambiguous. Check the SendGrid Single Sends dashboard and API status after such a failure.

Production campaign names contain the release commit date and a deterministic digest of the comparison range. Immediately before creation, the script records a durable in-flight intent under `refs/changelog-notify/in-flight/…`; both reruns and fresh dispatches fail closed on that marker until the operator reconciles SendGrid. On rerun the script searches for that exact name. It skips an already scheduled or triggered campaign and permits explicit draft recovery only after comparing its name, list, subject, content, group and sender with the prepared payload. Multiple matches or a mismatch stop the run. Workflow concurrency serializes runs. Before creating a new production campaign, the GitHub Actions history check requests all job attempts, inspects delivery steps before Git ancestry, and considers only the Marketing Campaigns production step. This protects against SendGrid search lag and legacy Mail Send history; campaign names are not treated as unique API keys.

If creation or scheduling failed, inspect the logged campaign ID or name in Marketing > Single Sends. A manual production recovery supplies both `recovery_campaign_id` and `recovery_after`, where `recovery_after` is the original release commit from the draft campaign. The workflow verifies that commit is reachable from the current default branch, rebuilds the exact original digest, and advances the checkpoint only to that commit after recovery succeeds. The script checks the name, content, target list, suppression group, sender and status. For a partial multi-chart run, select the draft campaign ID for the chart needing recovery; already scheduled campaigns are skipped. If another chart has no visible campaign after a prior attempt, the workflow stops before creating one. If no campaign is found, the workflow fails closed after a prior attempt. Do not rerun a new production creation based only on a missing search result: SendGrid search can lag. Investigate the SendGrid dashboard and API, then perform any exceptional recovery outside this workflow under a separate reviewed procedure. If a campaign is already scheduled or triggered, do not schedule it again. The production checkpoint advances only after the notify step succeeds. If campaign scheduling succeeded but the checkpoint push failed, rerun that workflow on the same release commit. It verifies every existing campaign and skips scheduling them, then retries the checkpoint push. If the default branch has moved or a chart campaign remains invisible after an ambiguous failure, stop and inspect every chart's Single Send and the checkpoint before any manual ref repair. Advance the checkpoint manually only to a commit for which every expected chart campaign is confirmed scheduled or triggered; use a reviewed, lease-protected ref update. Do not advance it past an unsent release. GitHub Actions history must remain readable for automated deduplication; if it cannot be checked, the workflow stops before creating a new production campaign.

The Basic 5K plan currently includes [5,000 contacts and 15,000 sends per month](https://www.twilio.com/en-us/products/marketing-campaigns/pricing), with paid overages under Twilio's current terms. Contacts retained after unsubscribe can continue to count toward contact storage. Check the account's current plan before growing the list.

## Local validation

From the repository root, install the pinned Python dependencies in a temporary virtual environment and run the notification tests. The workflow uses the same `.github/scripts/requirements.txt` file. For workflow syntax, install the pinned `actionlint` release with Go and run it against the workflow:

```shell
python3 -m venv /tmp/kubex-notify-venv
/tmp/kubex-notify-venv/bin/pip install -r .github/scripts/requirements.txt
/tmp/kubex-notify-venv/bin/python .github/scripts/test_notify_changelog.py
GOBIN=/tmp/kubex-actionlint-bin go install github.com/rhysd/actionlint/cmd/actionlint@v1.7.12
/tmp/kubex-actionlint-bin/actionlint .github/workflows/changelog-notify.yml
```
