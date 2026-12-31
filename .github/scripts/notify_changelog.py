#!/usr/bin/env python3
"""Email release notes for primary charts released in a commit range.

For each primary chart in .github/changelog-notify.json whose Chart.yaml
changed in the selected commit range, email its changelog additions and any
dependency release notes adopted by the chart. When enabled, dependency notes
are automatically added for subcharts declared in Chart.yaml whenever their
CHANGELOG.md exists and the stack adopted a newer dependency version. Explicit
includes remain available for non-standard changelog paths.

SendGrid Marketing Campaigns owns list membership and suppression. Each release
is a Single Send addressed to a contact list, never to individual addresses.
"""
import html
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from functools import total_ordering
import urllib.error
import urllib.request
from urllib.parse import urljoin
import time
import uuid

import markdown
import nh3
import yaml

SINGLE_SEND_URL = "https://api.sendgrid.com/v3/marketing/singlesends"
CONTACT_IMPORT_URL = "https://api.sendgrid.com/v3/marketing/contacts/imports"
CONFIG_PATH = ".github/changelog-notify.json"
EMPTY_TREE = "4b825dc642cb6eb9a060e54bf8d69288fbee4904"  # git's empty tree
COMPONENT_HEADING_COLORS = (
    "#1d4ed8",  # blue
    "#047857",  # green
    "#b45309",  # amber
    "#7c3aed",  # violet
    "#be123c",  # rose
    "#0f766e",  # teal
    "#0369a1",  # sky
    "#a21caf",  # fuchsia
)

# Keep the two tightly coupled components visually grouped, while avoiding
# accidental collisions between the other stack dependencies.
COMPONENT_HEADING_COLOR_OVERRIDES = {
    "kubex-ai-cdi": "#7c3aed",
    "kubex-connector": "#7c3aed",
    "container-optimization-data-forwarder": "#1d4ed8",
    "kubex-automation-engine": "#047857",
    "prometheus": "#b45309",
    "beyla": "#be123c",
    "k8s-ephemeral-storage-metrics": "#0f766e",
    "gpu-process-exporter": "#0369a1",
    "node-labeler": "#a21caf",
}

INTENT_REF_PREFIX = "refs/changelog-notify/in-flight/"
INTENTS_CREATED_THIS_PROCESS = set()


def git(*args):
    return subprocess.run(["git", *args], check=True,
                          capture_output=True, text=True).stdout


def added_lines(before, after, path):
    """Return only the lines added to `path` between two commits."""
    diff = git("diff", "-U0", before, after, "--", path)
    lines = [l[1:] for l in diff.splitlines()
             if l.startswith("+") and not l.startswith("+++")]
    return "\n".join(lines).strip()


def changed(before, after, path):
    """Return whether a path changed in the selected commit range."""
    result = subprocess.run(
        ["git", "diff", "--quiet", before, after, "--", path],
        check=False,
    )
    if result.returncode not in (0, 1):
        raise subprocess.CalledProcessError(result.returncode, result.args)
    return result.returncode == 1


def file_at(ref, path):
    """Return a repository file at ref, or an empty string if it is absent."""
    if ref == EMPTY_TREE:
        return ""
    ref_check = subprocess.run(
        ["git", "rev-parse", "--verify", f"{ref}^{{commit}}"],
        check=False,
        capture_output=True,
        text=True,
    )
    if ref_check.returncode != 0:
        raise subprocess.CalledProcessError(ref_check.returncode, ref_check.args)
    result = subprocess.run(["git", "show", f"{ref}:{path}"], check=False,
                            capture_output=True, text=True)
    if result.returncode == 0:
        return result.stdout
    path_check = subprocess.run(
        ["git", "cat-file", "-e", f"{ref}:{path}"], check=False,
        capture_output=True,
    )
    # The revision was validated above, so any cat-file miss here means the
    # path is absent at that revision (Git uses 128 for this case).
    if path_check.returncode != 0:
        return ""
    raise subprocess.CalledProcessError(result.returncode, result.args)


def dependency_version(ref, chart_path, dependency):
    """Read a dependency version from a Chart.yaml."""
    chart = file_at(ref, chart_path)
    for item in chart_dependencies(chart):
        if item.get("name") == dependency:
            version = item.get("version")
            return str(version) if version is not None else None
    return None


def dependency_names(ref, chart_path):
    """Return dependency names declared in a Chart.yaml."""
    chart = file_at(ref, chart_path)
    return [item["name"] for item in chart_dependencies(chart)
            if item.get("name")]


def chart_dependencies(chart):
    """Return validated dependency mappings from Chart.yaml."""
    document = yaml.safe_load(chart) or {}
    dependencies = document.get("dependencies", [])
    if dependencies is None:
        return []
    if not isinstance(dependencies, list) or any(
            not isinstance(item, dict) for item in dependencies):
        raise ValueError("Chart.yaml dependencies must be a list of mappings")
    return dependencies


def primary_chart_path(changelog_path):
    return f"{changelog_path.rsplit('/', 1)[0]}/Chart.yaml"


def release_version(changelog_text):
    """Return the first release version in a primary changelog addition."""
    match = re.search(r"^## \[((?:\d+\.){2}\d+(?:-[0-9A-Za-z.-]+)?(?:\+[0-9A-Za-z.-]+)?)\]", changelog_text,
                      re.MULTILINE)
    return match.group(1) if match else None


@total_ordering
class SemVer:
    """Minimal SemVer value supporting release-note range comparisons."""

    def __init__(self, value):
        match = re.fullmatch(
            r"v?((?:\d+\.){2}\d+)(?:-([0-9A-Za-z.-]+))?(?:\+([0-9A-Za-z.-]+))?",
            str(value),
        )
        if not match:
            raise ValueError(f"invalid semantic version: {value}")
        self.base = tuple(map(int, match.group(1).split(".")))
        self.prerelease = match.group(2).split(".") if match.group(2) else None

    def __eq__(self, other):
        return isinstance(other, SemVer) and self.base == other.base and self.prerelease == other.prerelease

    def __lt__(self, other):
        if not isinstance(other, SemVer):
            return NotImplemented
        if self.base != other.base:
            return self.base < other.base
        if self.prerelease is None:
            return False
        if other.prerelease is None:
            return True
        for left, right in zip(self.prerelease, other.prerelease):
            if left == right:
                continue
            if left.isdigit() and right.isdigit():
                return int(left) < int(right)
            if left.isdigit() != right.isdigit():
                return left.isdigit()
            return left < right
        return len(self.prerelease) < len(other.prerelease)


def version_tuple(version):
    try:
        return SemVer(version) if version else None
    except ValueError:
        return None


def release_notes_between(changelog, old_version, new_version):
    """Return complete release sections in (old_version, new_version]."""
    old = version_tuple(old_version)
    new = version_tuple(new_version)
    if not new or (old_version and not old) or (old and old >= new):
        return ""

    sections = re.findall(
        r"(?ms)^## \[(?:\d+\.){2}\d+(?:-[0-9A-Za-z.-]+)?(?:\+[0-9A-Za-z.-]+)?\].*?(?=^## \[|\Z)", changelog)
    selected = []
    for section in sections:
        version = re.search(
            r"^## \[((?:\d+\.){2}\d+(?:-[0-9A-Za-z.-]+)?(?:\+[0-9A-Za-z.-]+)?)\]",
            section,
            re.MULTILINE,
        )
        if version and (not old or old < version_tuple(version.group(1)) <= new):
            selected.append(section.strip())
    return "\n\n".join(selected)


def resolve_links(text, source_path, server, repo, ref):
    """Make relative Markdown links point to files beside source_path on GitHub."""
    base = f"{server}/{repo}/blob/{ref}/{source_path.rsplit('/', 1)[0]}/"

    def replace(match):
        target = match.group(1)
        if (target.startswith(("#", "/", "//")) or
                re.match(r"^[a-z][a-z0-9+.-]*:", target, re.IGNORECASE)):
            return match.group(0)
        return match.group(0).replace(target, urljoin(base, target), 1)

    return re.sub(r"\]\(([^)\s]+)", replace, text)


def combined_changelog_text(before, after, primary_path, text, config,
                            server, repo):
    """Combine primary notes with dependency releases adopted by the chart."""
    sections = []
    if text:
        sections.append(resolve_links(text, primary_path, server, repo, after))

    chart_path = primary_chart_path(primary_path)
    includes = list(config.get("includes", []))
    configured_dependencies = {
        included.get("dependency") for included in includes
        if included.get("dependency")
    }
    if config.get("include_subcharts"):
        template = config.get(
            "subchart_changelog_template", "charts/{dependency}/CHANGELOG.md")
        paths = config.get("subchart_changelog_paths", {})
        for dependency in dependency_names(after, chart_path):
            if dependency in configured_dependencies:
                continue
            includes.append({
                "chart": dependency,
                "dependency": dependency,
                "changelog": paths.get(
                    dependency, template.format(dependency=dependency)),
            })

    for included in includes:
        dependency = included.get("dependency")
        included_text = ""
        if dependency:
            old_version = dependency_version(before, chart_path, dependency)
            new_version = dependency_version(after, chart_path, dependency)
            changelog = file_at(after, included["changelog"])
            if changelog:
                included_text = release_notes_between(
                    changelog, old_version, new_version)
        else:
            included_text = added_lines(before, after, included["changelog"])
        if included_text:
            included_text = resolve_links(
                included_text, included["changelog"], server, repo, after)
            sections.append(
                f"## {included['chart']} release notes\n\n{included_text}"
            )
    return "\n\n".join(sections)


class SendGridError(Exception):
    def __init__(self, operation, status=None):
        self.status = status
        super().__init__(f"SendGrid {operation} failed: HTTP {status}" if status else
                         f"SendGrid {operation} outcome is unknown (network error/timeout)")


def request(api_key, method, url, payload=None, read_only=False):
    """Retry reads only. Creating or scheduling can have ambiguous outcomes."""
    data = json.dumps(payload).encode() if payload is not None else None
    for attempt in range(3 if read_only else 1):
        req = urllib.request.Request(
            url, data=data, method=method,
            headers={"Authorization": f"Bearer {api_key}",
                     "Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                body = resp.read()
                return json.loads(body) if body else {}
        except urllib.error.HTTPError as err:
            err.read()  # Never log response bodies: they may contain account data.
            if read_only and err.code in (429, 500, 502, 503, 504) and attempt < 2:
                time.sleep(2 ** attempt)
                continue
            raise SendGridError(method + " " + url.split("/v3/")[-1], err.code) from err
        except (urllib.error.URLError, TimeoutError, OSError) as err:
            if read_only and attempt < 2:
                time.sleep(2 ** attempt)
                continue
            raise SendGridError(method + " " + url.split("/v3/")[-1]) from err


def execution_mode():
    mode = os.environ.get("EXECUTION_MODE", "").strip()
    event = os.environ.get("GITHUB_EVENT_NAME", "")
    if mode not in ("production", "test", "dry-run"):
        raise ValueError(f"Invalid execution mode: {mode!r}")
    if event and event not in ("schedule", "workflow_dispatch"):
        raise ValueError(f"Notification delivery is not allowed for {event}")
    if event == "schedule" and mode != "production":
        raise ValueError("Scheduled runs must use production mode")
    if event == "workflow_dispatch" and mode == "production" and os.environ.get("MANUAL_PRODUCTION", "") != "true":
        raise ValueError("Manual production requires explicit production selection")
    return mode


def validate_delivery_config(mode):
    """Check both environments so a misrouted campaign fails before creation."""
    values = {}
    for label in ("SENDGRID_LIST_ID", "SENDGRID_TEST_LIST_ID"):
        raw = os.environ.get(label, "").strip()
        try:
            values[label] = str(uuid.UUID(raw))
        except (ValueError, AttributeError):
            raise ValueError(f"{label} must be a UUID") from None
    for label in ("SENDGRID_UNSUBSCRIBE_GROUP_ID", "SENDGRID_TEST_UNSUBSCRIBE_GROUP_ID",
                  "SENDGRID_SENDER_ID"):
        raw = os.environ.get(label, "").strip()
        if not re.fullmatch(r"[1-9][0-9]*", raw):
            raise ValueError(f"{label} must be a positive integer")
        values[label] = int(raw)
    if values["SENDGRID_LIST_ID"] == values["SENDGRID_TEST_LIST_ID"]:
        raise ValueError("Production and test contact list IDs must differ")
    if values["SENDGRID_UNSUBSCRIBE_GROUP_ID"] == values["SENDGRID_TEST_UNSUBSCRIBE_GROUP_ID"]:
        raise ValueError("Production and test unsubscribe group IDs must differ")
    api_key = os.environ.get("SENDGRID_MARKETING_API_KEY", "").strip()
    if mode != "dry-run" and not api_key:
        raise ValueError("SENDGRID_MARKETING_API_KEY secret is missing")
    if mode == "test":
        return api_key, values["SENDGRID_TEST_LIST_ID"], values["SENDGRID_TEST_UNSUBSCRIBE_GROUP_ID"], values["SENDGRID_SENDER_ID"]
    return api_key, values["SENDGRID_LIST_ID"], values["SENDGRID_UNSUBSCRIBE_GROUP_ID"], values["SENDGRID_SENDER_ID"]


def campaign_name(chart, before, after, mode):
    date = git("show", "-s", "--format=%cs", after).strip()
    digest = hashlib.sha256(
        f"{chart}\0{before}\0{after}".encode()).hexdigest()[:12]
    prefix = "[TEST] Kubex Weekly Release Updates" if mode == "test" else "Kubex Weekly Release Updates"
    # Test runs may deliberately repeat the same range. Each attempt gets its own campaign.
    run_identity = f"{os.environ.get('GITHUB_RUN_ID') or uuid.uuid4().hex}.{os.environ.get('GITHUB_RUN_ATTEMPT', '1')}"
    suffix = f" - {hashlib.sha256(run_identity.encode()).hexdigest()[:10]}" if mode == "test" else ""
    chart_limit = 20 if mode == "test" else 35  # SendGrid names are at most 100 characters.
    return f"{prefix} - {date} - {chart[:chart_limit]} - {digest}{suffix}"


def campaign_payload(name, subject, html_body, plain_body, list_id, group_id, sender_id):
    return {"name": name, "send_to": {"list_ids": [list_id]},
            "email_config": {"subject": subject, "html_content": html_body,
                             "plain_content": plain_body,
                             "generate_plain_content": False, "editor": "code",
                             "suppression_group_id": group_id, "sender_id": sender_id},
            "categories": ["helm-changelog"]}


def validate_sendgrid_resources(api_key, mode, list_id, group_id, sender_id, allow_empty=False):
    """Read metadata only; never request or log contacts."""
    expected_list = ("Kubex Release Updates - Test" if mode == "test" else
                     "Kubex Weekly Release Updates")
    expected_group = expected_list
    contact_list = request(api_key, "GET", f"https://api.sendgrid.com/v3/marketing/lists/{list_id}",
                           read_only=True)
    group = request(api_key, "GET", f"https://api.sendgrid.com/v3/asm/groups/{group_id}",
                    read_only=True)
    senders = request(api_key, "GET", "https://api.sendgrid.com/v3/marketing/senders",
                      read_only=True)
    if not isinstance(contact_list, dict):
        raise ValueError("Unexpected SendGrid contact list response structure")
    if not isinstance(group, dict):
        raise ValueError("Unexpected SendGrid unsubscribe group response structure")
    if contact_list.get("id") != list_id or contact_list.get("name") != expected_list:
        raise ValueError(f"Configured {mode} contact list does not match {expected_list}")
    contact_count = contact_list.get("contact_count")
    if not allow_empty and contact_count is not None and (
            type(contact_count) is not int or contact_count < 1):
        raise ValueError(f"Configured {mode} contact list has no contacts")
    if group.get("id") != group_id or group.get("name") != expected_group:
        raise ValueError(f"Configured {mode} unsubscribe group does not match {expected_group}")
    if isinstance(senders, list):
        sender_records = senders
    elif isinstance(senders, dict) and isinstance(senders.get("results"), list):
        sender_records = senders["results"]
    else:
        raise ValueError("Unexpected SendGrid senders response structure")
    if any(not isinstance(item, dict) or
           not isinstance(item.get("id"), (int, str)) or
           isinstance(item.get("id"), bool) for item in sender_records):
        raise ValueError("Unexpected SendGrid sender record structure")
    matches = [item for item in sender_records if str(item["id"]) == str(sender_id)]
    if not matches:
        raise ValueError("Configured sender ID is missing from SendGrid senders")
    if len(matches) != 1:
        raise ValueError("Unexpected SendGrid senders response structure: duplicate sender ID")
    sender = matches[0]
    verified = sender.get("verified")
    if isinstance(verified, dict):
        verified = verified.get("status")
    if type(verified) is not bool:
        raise ValueError("Unexpected SendGrid sender verification response structure")
    if not verified:
        raise ValueError("Configured sender ID is unverified")
    actual_from = sender.get("from")
    reply_to = sender.get("reply_to")
    if not isinstance(actual_from, dict) or not isinstance(reply_to, dict):
        raise ValueError("Unexpected SendGrid sender identity response structure")
    if not actual_from.get("email") or not actual_from.get("name") or not reply_to.get("email"):
        raise ValueError("Verified sender lacks From or Reply-To identity")
    if not sender.get("address") or not sender.get("city") or not sender.get("zip") or not sender.get("country"):
        raise ValueError("Verified sender lacks a physical mailing address")


def parse_emails(raw):
    """Parse the legacy opted-in subscriber secret without logging addresses."""
    candidates = (email.strip().lower() for email in re.split(r"[,\s;]+", raw or ""))
    return sorted({email for email in candidates
                   if re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email)})


def reconcile_production_contacts(api_key, list_id):
    """Ensure legacy opted-in subscribers are members of the production list.

    Contact upsert changes list membership only. It does not clear group or
    global suppressions, so opted-out contacts remain suppressed by SendGrid.
    """
    raw_subscribers = os.environ.get("SUBSCRIBERS_KUBEX_AUTOMATION_STACK")
    if raw_subscribers is None or not raw_subscribers.strip():
        print("Legacy subscriber secret is absent; retaining the live SendGrid list.")
        return False
    subscribers = parse_emails(raw_subscribers)
    if not subscribers:
        raise ValueError("SUBSCRIBERS_KUBEX_AUTOMATION_STACK has no valid opted-in subscribers")
    response = request(api_key, "PUT", "https://api.sendgrid.com/v3/marketing/contacts", {
        "list_ids": [list_id],
        "contacts": [{"email": email} for email in subscribers],
    })
    if not isinstance(response, dict) or not isinstance(response.get("job_id"), str):
        raise ValueError("SendGrid contact upsert returned an ambiguous response")
    wait_for_contact_import(api_key, response["job_id"])
    return True


def wait_for_contact_import(api_key, job_id):
    """Wait for SendGrid's asynchronous contact-list upsert to finish."""
    if not re.fullmatch(r"[^/\s]+", job_id):
        raise ValueError("SendGrid contact upsert returned an invalid job ID")
    for attempt in range(10):
        response = request(api_key, "GET", f"{CONTACT_IMPORT_URL}/{job_id}",
                           read_only=True)
        if not isinstance(response, dict) or not isinstance(response.get("status"), str):
            raise ValueError("SendGrid contact import status returned an ambiguous response")
        status = response["status"].lower()
        if status == "completed":
            return
        if status in ("errored", "failed"):
            raise ValueError(f"SendGrid contact import failed with status {status}")
        if status not in ("pending", "processing"):
            raise ValueError(f"SendGrid contact import returned unexpected status {status}")
        if attempt < 9:
            time.sleep(min(2 ** attempt, 30))
    raise ValueError("SendGrid contact import did not complete before the timeout")


def find_campaign(api_key, name):
    url = SINGLE_SEND_URL + "/search"
    matches = []
    while url:
        response = request(api_key, "POST", url, {"name": name}, read_only=True)
        if not isinstance(response, dict) or not isinstance(response.get("result"), list):
            raise ValueError("SendGrid campaign search returned an ambiguous response")
        matches.extend(item for item in response["result"] if isinstance(item, dict) and item.get("name") == name)
        next_url = response.get("_metadata", {}).get("next")
        if next_url and not next_url.startswith(SINGLE_SEND_URL + "/search?"):
            raise ValueError("Unexpected SendGrid search pagination URL")
        url = next_url
    if len(matches) > 1:
        raise ValueError(f"Multiple Single Sends named {name}; inspect SendGrid before retrying")
    return matches[0] if matches else None


def github_get(url):
    """Read Actions history; fail closed when it cannot establish prior attempts."""
    token = os.environ.get("GITHUB_TOKEN", "")
    if not token:
        raise ValueError("GITHUB_TOKEN is required for production deduplication")
    for attempt in range(3):
        req = urllib.request.Request(url, headers={"Authorization": f"Bearer {token}",
                                                  "Accept": "application/vnd.github+json"})
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                return json.load(resp)
        except urllib.error.HTTPError as err:
            err.read()
            if err.code in (429, 500, 502, 503, 504) and attempt < 2:
                time.sleep(2 ** attempt)
                continue
            raise ValueError(f"GitHub Actions history lookup failed: HTTP {err.code}") from err
        except (urllib.error.URLError, TimeoutError, OSError) as err:
            if attempt < 2:
                time.sleep(2 ** attempt)
                continue
            raise ValueError("GitHub Actions history lookup failed: network error") from err


def github_api(method, url, payload=None):
    """Call the GitHub API without exposing response bodies in logs."""
    token = os.environ.get("GITHUB_TOKEN", "")
    if not token:
        raise ValueError("GITHUB_TOKEN is required for production deduplication")
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(
        url, data=data, method=method,
        headers={"Authorization": f"Bearer {token}",
                 "Accept": "application/vnd.github+json",
                 "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            body = resp.read()
            return json.loads(body) if body else {}
    except urllib.error.HTTPError as err:
        err.read()
        raise ValueError(f"GitHub API request failed: HTTP {err.code}") from err
    except (urllib.error.URLError, TimeoutError, OSError) as err:
        raise ValueError("GitHub API request failed: network error") from err


def is_ancestor(before, after):
    result = subprocess.run(["git", "merge-base", "--is-ancestor", before, after], check=False)
    if result.returncode not in (0, 1):
        raise ValueError("Could not verify prior workflow commit ancestry")
    return result.returncode == 0


def campaign_intent_ref(name, before=None, after=None):
    digest = hashlib.sha256(name.encode()).hexdigest()
    ref = f"{INTENT_REF_PREFIX}{digest}"
    if before is not None or after is not None:
        if (not re.fullmatch(r"[0-9a-f]{40}", before or "") or
                not re.fullmatch(r"[0-9a-f]{40}", after or "")):
            raise ValueError("Campaign intent range must contain full commit SHAs")
        ref += f"/{before}-{after}"
    return ref


def campaign_intent_refs():
    """Return validated durable campaign intents, including their ranges."""
    repo = os.environ.get("GITHUB_REPOSITORY", "")
    if not re.fullmatch(r"[^/\s]+/[^/\s]+", repo):
        raise ValueError("GITHUB_REPOSITORY is required for production deduplication")
    try:
        response = github_get(
            f"https://api.github.com/repos/{repo}/git/matching-refs/"
            f"{INTENT_REF_PREFIX[5:]}")
    except ValueError as err:
        if "HTTP 404" not in str(err):
            raise
        return []
    if not isinstance(response, list):
        raise ValueError("GitHub matching refs response has unexpected structure")
    records = []
    for item in response:
        ref = item.get("ref") if isinstance(item, dict) else None
        if not isinstance(ref, str) or not ref.startswith(INTENT_REF_PREFIX):
            raise ValueError("GitHub matching refs response has unexpected structure")
        suffix = ref[len(INTENT_REF_PREFIX):]
        match = re.fullmatch(
            r"[0-9a-f]{64}/([0-9a-f]{40})-([0-9a-f]{40})", suffix)
        if match:
            records.append({"ref": ref, "before": match.group(1), "after": match.group(2)})
            continue
        if re.fullmatch(r"[0-9a-f]{64}", suffix):
            # Legacy markers identify an exact campaign but have no range
            # metadata, so they cannot safely participate in overlap checks.
            records.append({"ref": ref, "before": None, "after": None})
            continue
        raise ValueError("GitHub matching refs response has unexpected structure")
    return records


def campaign_intent_exists(name):
    prefix = campaign_intent_ref(name)
    return any(record["ref"] == prefix or record["ref"].startswith(prefix + "/")
               for record in campaign_intent_refs())


def record_campaign_intent(name, after, before=None):
    repo = os.environ.get("GITHUB_REPOSITORY", "")
    ref = campaign_intent_ref(name, before, after) if before else campaign_intent_ref(name)
    if campaign_intent_exists(name):
        raise ValueError(
            f"A prior run recorded campaign creation intent for {name}; inspect SendGrid before retrying")
    github_api(
        "POST", f"https://api.github.com/repos/{repo}/git/refs",
        {"ref": ref, "sha": after})
    if before:
        INTENTS_CREATED_THIS_PROCESS.add((before, after))


def overlapping_campaign_intent(before, after):
    """Find a prior durable intent whose release range overlaps this range."""
    for record in campaign_intent_refs():
        intent_before = record["before"]
        intent_after = record["after"]
        if not intent_before or not intent_after:
            continue
        if (intent_before, intent_after) in INTENTS_CREATED_THIS_PROCESS:
            continue
        if (intent_before != after and before != intent_after and
                (intent_before == EMPTY_TREE or is_ancestor(intent_before, after)) and
                (before == EMPTY_TREE or is_ancestor(before, intent_after))):
            return record["ref"]
    return None


def production_step_attempted(jobs):
    for job in jobs.get("jobs", []):
        for step in job.get("steps", []):
            # The old Mail Send step had the shorter name and must not block
            # the first Marketing Campaigns delivery after cutover.
            if (step.get("name") == "Send changelog emails (production)" and
                    step.get("started_at") and step.get("conclusion") != "skipped"):
                return True
    return False


def assert_no_prior_production_attempt(before, after, campaign_name=None):
    """Block only when a prior run durably reached campaign creation intent.

    Actions step history cannot distinguish a preflight failure from a run that
    may have created a campaign. The intent ref is written immediately before
    the non-idempotent create request, so it is the authoritative fail-closed
    marker while old Mail Send and preflight-only runs remain retryable.
    """
    if not campaign_name:
        raise ValueError("Campaign name is required for production deduplication")
    if campaign_intent_exists(campaign_name):
        raise ValueError(
            f"A prior run recorded campaign creation intent for {campaign_name}; inspect SendGrid before retrying")
    overlapping_ref = overlapping_campaign_intent(before, after)
    if overlapping_ref:
        raise ValueError(
            f"A prior run recorded an overlapping campaign creation intent ({overlapping_ref}); "
            "inspect SendGrid before creating a new campaign")


def deliver_campaign(api_key, payload, mode="test", before=None, after=None):
    name = payload["name"]
    existing = find_campaign(api_key, name)
    recovery_id = os.environ.get("RECOVERY_CAMPAIGN_ID", "").strip() if mode == "production" else ""
    recovering_this_campaign = False
    if recovery_id:
        try:
            uuid.UUID(recovery_id)
        except ValueError:
            raise ValueError("RECOVERY_CAMPAIGN_ID must be a UUID") from None
        recovery = request(api_key, "GET", f"{SINGLE_SEND_URL}/{recovery_id}", read_only=True)
        if recovery.get("name") == name:
            if existing and existing["id"] != recovery_id:
                raise ValueError("Recovery campaign ID conflicts with the campaign found by name")
            existing = {"id": recovery_id}
            recovering_this_campaign = True
    if existing:
        campaign_id = existing["id"]
        campaign = request(api_key, "GET", f"{SINGLE_SEND_URL}/{campaign_id}", read_only=True)
        target = campaign.get("send_to") or {}
        if (campaign.get("id") != campaign_id or campaign.get("name") != name or
                target.get("all") is True or target.get("segment_ids") or
                target.get("list_ids") != payload["send_to"]["list_ids"] or
                any(campaign.get("email_config", {}).get(key) != payload["email_config"][key]
                    for key in ("subject", "html_content", "plain_content",
                                "suppression_group_id", "sender_id"))):
            raise ValueError(f"Existing campaign {campaign_id} differs from the prepared payload; inspect SendGrid")
        if campaign.get("status") in ("scheduled", "triggered"):
            print(f"Campaign {name} ({campaign_id}) already {campaign['status']}; no schedule request made.")
            return campaign["status"]
        if campaign.get("status") != "draft":
            raise ValueError(f"Campaign {campaign_id} has unexpected status {campaign.get('status')}")
        if mode == "production" and not recovering_this_campaign:
            raise ValueError(f"Campaign {campaign_id} is a draft; verify it in SendGrid and rerun with recovery_campaign_id")
    else:
        if mode == "production":
            if recovery_id:
                raise ValueError(f"Recovery ID {recovery_id} does not match campaign {name}; no new campaign created")
            assert_no_prior_production_attempt(before, after, name)
            record_campaign_intent(name, after, before)
        try:
            campaign = request(api_key, "POST", SINGLE_SEND_URL, payload)
        except SendGridError as err:
            raise ValueError(f"{err}; creation may have succeeded. Search for {name} before rerunning") from err
        campaign_id = campaign.get("id")
        if not campaign_id or campaign.get("status") != "draft":
            raise ValueError(f"Create response for {name} is ambiguous; inspect SendGrid before rerunning")
        print(f"Created campaign {name} ({campaign_id}); status={campaign.get('status', 'unknown')}")
    try:
        scheduled = request(api_key, "PUT", f"{SINGLE_SEND_URL}/{campaign_id}/schedule",
                            {"send_at": "now"})
    except SendGridError as err:
        try:
            current = request(api_key, "GET", f"{SINGLE_SEND_URL}/{campaign_id}", read_only=True)
        except SendGridError:
            raise ValueError(f"{err}; campaign {name} ({campaign_id}) status cannot be determined. Inspect SendGrid before recovery") from err
        if current.get("id") == campaign_id and current.get("status") in ("scheduled", "triggered"):
            print(f"Campaign {name} ({campaign_id}) is {current['status']} after an ambiguous schedule response.")
            return current["status"]
        raise ValueError(f"{err}; campaign {name} ({campaign_id}) status is {current.get('status', 'unknown')}. Inspect SendGrid before recovery") from err
    if scheduled.get("status") != "scheduled":
        raise ValueError(f"Campaign {name} ({campaign_id}) schedule response is ambiguous: {scheduled.get('status')}; inspect SendGrid before recovery")
    print(f"Campaign {name} ({campaign_id}) scheduled; delivery is not yet confirmed.")
    return "scheduled"


def sanitize_html(fragment):
    """Allow only safe URL schemes in generated link and image attributes."""
    def replace(match):
        prefix, target, suffix = match.groups()
        if target.startswith(("http://", "https://", "mailto:", "#")):
            return match.group(0)
        return f"{prefix}#{suffix}"

    return re.sub(
        r"(\b(?:href|src)\s*=\s*[\"'])(.*?)([\"'])",
        replace,
        fragment,
        flags=re.IGNORECASE,
    )


def build_html(chart, body_md, link):
    # CHANGELOG.md uses `---` as an entry separator. Remove it before Markdown
    # conversion so it cannot be interpreted as a setext heading underline.
    markdown_body = re.sub(r"(?m)^---\s*$", "", body_md).strip()
    rendered = markdown.markdown(markdown_body, extensions=["extra"])
    body = nh3.clean(
        rendered,
        tags={"a", "blockquote", "code", "em", "h1", "h2", "h3", "h4",
              "h5", "h6", "hr", "li", "ol", "p", "pre", "strong", "ul"},
        attributes={"a": {"href", "title"}},
        url_schemes={"http", "https", "mailto"},
        strip_comments=True,
    )
    body = sanitize_html(body)
    body = colorize_component_headings(body)
    safe_chart = html.escape(chart)
    safe_link = html.escape(link, quote=True)
    return f"""<html><body style="font-family:Arial,sans-serif;max-width:640px;margin:auto">
<p style="margin:0 0 24px"><picture><source type="image/svg+xml" srcset="https://kubex.ai/wp-content/uploads/kubex-logo-landscape.svg"><img src="https://kubex.ai/wp-content/uploads/kubex-logo.png" alt="Kubex" width="144" style="display:block;width:144px;max-width:100%;height:auto;border:0"></picture></p>
<h2 style="color:#1e3a8a;border-bottom:2px solid #1e3a8a;padding-bottom:6px">{safe_chart}: changelog update</h2>
{body}
<p><a href="{safe_link}">View the full CHANGELOG on GitHub</a></p>
<hr>
<p style="font-size:12px;color:#666">
You're receiving this because you subscribed to {safe_chart} release notes.<br>
<a href="{{{{{{unsubscribe}}}}}}">Unsubscribe from {safe_chart} updates</a> |
<a href="{{{{{{unsubscribe_preferences}}}}}}">Manage subscription preferences</a> |
<a href="https://kubex.ai/legal/privacy/">Kubex Privacy Policy</a><br>
{{{{Sender_Name}}}}<br>{{{{Sender_Address}}}}<br>{{{{Sender_City}}}}, {{{{Sender_State}}}} {{{{Sender_Zip}}}}<br>{{{{Sender_Country}}}}
</p></body></html>"""


def colorize_component_headings(fragment):
    """Give generated dependency-note headings stable, accessible colors."""
    def replace(match):
        title = match.group(1)
        if not title.endswith(" release notes"):
            return match.group(0)
        component = title[:-len(" release notes")]
        color = component_heading_color(component)
        return (
            f'<h2 style="color:{color};border-bottom:2px solid {color};'
            f'padding-bottom:4px">{title}</h2>'
        )

    return re.sub(r"<h2>([^<]+)</h2>", replace, fragment)


def component_heading_color(component):
    """Return a stable heading color, with intentional stack groupings."""
    if component in COMPONENT_HEADING_COLOR_OVERRIDES:
        return COMPONENT_HEADING_COLOR_OVERRIDES[component]
    digest = hashlib.sha256(component.encode()).digest()
    return COMPONENT_HEADING_COLORS[digest[0] % len(COMPONENT_HEADING_COLORS)]


def write_html_preview(chart, html_body):
    """Write a dry-run HTML message when a preview directory is configured."""
    preview_dir = os.environ.get("PREVIEW_DIR", "").strip()
    if not preview_dir:
        return
    safe_chart = re.sub(r"[^A-Za-z0-9._-]+", "-", chart).strip("-")
    path = Path(preview_dir) / f"{safe_chart}.html"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(html_body, encoding="utf-8")
    print(f"HTML preview: {path}")


def email_subject(chart, version, test_mode):
    prefix = "[TEST] " if test_mode else ""
    release = f" v{version}" if version else ""
    return f"{prefix}{chart}{release}: weekly release digest"


def build_text(chart, body_md, link):
    return (f"{chart}: changelog update\n\n{body_md}\n\n"
            f"Full changelog: {link}\n\n"
            "Unsubscribe: {{{unsubscribe}}}\n"
            "Manage subscription preferences: {{{unsubscribe_preferences}}}\n"
            "Kubex Privacy Policy: https://kubex.ai/legal/privacy/\n"
            "{{Sender_Name}}\n{{Sender_Address}}\n"
            "{{Sender_City}}, {{Sender_State}} {{Sender_Zip}}\n{{Sender_Country}}\n")


def main():
    mode = execution_mode()
    before = os.environ.get("BEFORE_SHA", "").strip()
    after = os.environ.get("AFTER_SHA", "HEAD").strip()
    if not before or set(before) == {"0"}:   # first push to a new branch
        before = EMPTY_TREE

    with open(CONFIG_PATH) as fh:
        config = json.load(fh)

    repo = os.environ.get("GITHUB_REPOSITORY", "")
    server = os.environ.get("GITHUB_SERVER_URL", "https://github.com")
    scheduled_count = 0
    prepared = 0
    changed_charts = []
    contacts_reconciled = False
    recovery_campaign_id = os.environ.get("RECOVERY_CAMPAIGN_ID", "").strip()
    recovery_verified = False
    if recovery_campaign_id and mode == "production":
        try:
            uuid.UUID(recovery_campaign_id)
        except ValueError:
            raise ValueError("RECOVERY_CAMPAIGN_ID must be a UUID") from None

    print(f"Execution mode: {mode}; comparing: {before} → {after}")

    for chart, cfg in config["charts"].items():
        # Embedded charts are delivered through their primary chart's release
        # notification, after the dependency bump has been published.
        if cfg.get("notification") == "embedded":
            continue

        path = cfg["changelog"]
        # Dependency notes are sent only when the stack Chart.yaml changed, so
        # a subchart release is announced after the stack adopts that version.
        if not changed(before, after, primary_chart_path(path)):
            continue
        changed_charts.append(chart)
        text = added_lines(before, after, path)
        primary_version = release_version(text)
        text = combined_changelog_text(
            before, after, path, text, cfg, server, repo)
        if not text:
            continue

        subject = email_subject(chart, primary_version, mode == "test")
        link = f"{server}/{repo}/blob/{after}/{path}"
        name = campaign_name(chart, before, after, mode)
        html_body = build_html(chart, text, link)
        plain_body = build_text(chart, text, link)

        prepared += 1
        print(f"--- {chart}: notification prepared")
        print(f"Subject: {subject}")
        print(f"Campaign: {name}")
        api_key, list_id, group_id, sender_id = validate_delivery_config(mode)
        payload = campaign_payload(name, subject, html_body, plain_body,
                                   list_id, group_id, sender_id)
        if mode == "dry-run":
            write_html_preview(chart, html_body)
            preview_dir = Path(os.environ.get("PREVIEW_DIR", "email-previews"))
            preview_dir.mkdir(parents=True, exist_ok=True)
            preview_payload = {**payload, "send_to": {"list_ids": ["<production contact list>"]},
                               "email_config": {**payload["email_config"],
                                                "suppression_group_id": "<production unsubscribe group>",
                                                "sender_id": "<verified sender>"}}
            (preview_dir / f"{chart}-payload.json").write_text(
                json.dumps(preview_payload, indent=2), encoding="utf-8")
            continue
        if mode == "production" and not contacts_reconciled:
            validate_sendgrid_resources(api_key, mode, list_id, group_id, sender_id,
                                        allow_empty=True)
            reconcile_production_contacts(api_key, list_id)
            contacts_reconciled = True
        validate_sendgrid_resources(api_key, mode, list_id, group_id, sender_id)
        recovery_matches_payload = False
        if recovery_campaign_id and mode == "production":
            recovery_detail = request(
                api_key, "GET", f"{SINGLE_SEND_URL}/{recovery_campaign_id}", read_only=True)
            recovery_matches_payload = recovery_detail.get("name") == name
        deliver_campaign(api_key, payload, mode, before, after)
        if recovery_matches_payload:
            recovery_verified = True
        scheduled_count += 1

    if recovery_campaign_id and mode == "production" and not recovery_verified:
        raise ValueError("Recovery campaign was not found in the prepared release range; checkpoint will not advance")

    print("Changed primary charts: " + (", ".join(changed_charts) or "(none)"))
    print(f"Notifications prepared: {prepared}")
    print(f"Done. Campaigns scheduled or previously triggered for {scheduled_count} chart(s) ({mode}).")


if __name__ == "__main__":
    main()

