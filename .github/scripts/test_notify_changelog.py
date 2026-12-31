#!/usr/bin/env python3
import importlib.util
import hashlib
import io
import json
import os
import tempfile
import unittest
import urllib.error
from pathlib import Path
from unittest.mock import patch


MODULE_PATH = Path(__file__).with_name("notify_changelog.py")
SPEC = importlib.util.spec_from_file_location("notify_changelog", MODULE_PATH)
notify = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(notify)

CONFIG_VALUES = {
    "SENDGRID_MARKETING_API_KEY": "key",
    "SENDGRID_LIST_ID": "f2fe66a1-43f3-4e3a-87b1-c6a600d805f0",
    "SENDGRID_TEST_LIST_ID": "27c21bbf-a12c-440b-b8bf-c526975328ca",
    "SENDGRID_UNSUBSCRIBE_GROUP_ID": "123",
    "SENDGRID_TEST_UNSUBSCRIBE_GROUP_ID": "124",
    "SENDGRID_SENDER_ID": "456",
}


class NotifyChangelogTests(unittest.TestCase):
    def setUp(self):
        environment = patch.dict(os.environ, {}, clear=True)
        environment.start()
        self.addCleanup(environment.stop)

    def test_delivery_configuration_and_test_list(self):
        with patch.dict(os.environ, CONFIG_VALUES):
            self.assertEqual(notify.validate_delivery_config("production")[1:3],
                             (CONFIG_VALUES["SENDGRID_LIST_ID"], 123))
            self.assertEqual(notify.validate_delivery_config("test")[1:3],
                             (CONFIG_VALUES["SENDGRID_TEST_LIST_ID"], 124))
            self.assertEqual(notify.validate_delivery_config("dry-run")[1:3],
                             (CONFIG_VALUES["SENDGRID_LIST_ID"], 123))
        for key, invalid in (("SENDGRID_MARKETING_API_KEY", ""), ("SENDGRID_LIST_ID", "invalid"),
                             ("SENDGRID_TEST_LIST_ID", ""), ("SENDGRID_UNSUBSCRIBE_GROUP_ID", "0"),
                             ("SENDGRID_TEST_UNSUBSCRIBE_GROUP_ID", "abc"), ("SENDGRID_SENDER_ID", "abc")):
            with patch.dict(os.environ, {**CONFIG_VALUES, key: invalid}):
                with self.assertRaises(ValueError):
                    notify.validate_delivery_config("production")

    def test_legacy_api_key_is_never_a_fallback(self):
        with patch.dict(os.environ, {**CONFIG_VALUES, "SENDGRID_MARKETING_API_KEY": "",
                                  "SENDGRID_API_KEY": "legacy-key"}):
            with self.assertRaisesRegex(ValueError, "SENDGRID_MARKETING_API_KEY"):
                notify.validate_delivery_config("production")

    def test_identical_environment_ids_are_rejected(self):
        for changes in ({"SENDGRID_TEST_LIST_ID": CONFIG_VALUES["SENDGRID_LIST_ID"]},
                        {"SENDGRID_TEST_UNSUBSCRIBE_GROUP_ID": CONFIG_VALUES["SENDGRID_UNSUBSCRIBE_GROUP_ID"]}):
            with patch.dict(os.environ, {**CONFIG_VALUES, **changes}):
                with self.assertRaisesRegex(ValueError, "must differ"):
                    notify.validate_delivery_config("test")

    def test_invalid_mode_or_unintended_event_cannot_send(self):
        for env in ({"EXECUTION_MODE": "unknown"},
                    {"EXECUTION_MODE": "production", "GITHUB_EVENT_NAME": "pull_request"},
                    {"EXECUTION_MODE": "test", "GITHUB_EVENT_NAME": "schedule"},
                    {"EXECUTION_MODE": "production", "GITHUB_EVENT_NAME": "workflow_dispatch",
                     "MANUAL_PRODUCTION": "false"}):
            with patch.dict(os.environ, env, clear=True):
                with self.assertRaises(ValueError):
                    notify.execution_mode()

    def test_campaign_name_is_stable_for_production_and_unique_for_test(self):
        with patch.object(notify, "git", return_value="2026-12-21\n"), patch.dict(
            os.environ, {"GITHUB_RUN_ID": "100", "GITHUB_RUN_ATTEMPT": "1"}
        ):
            production = notify.campaign_name("chart", "before", "after", "production")
            self.assertEqual(production, notify.campaign_name("chart", "before", "after", "production"))
            test_first = notify.campaign_name("chart", "before", "after", "test")
            self.assertTrue(test_first.startswith("[TEST] "))
            self.assertLessEqual(len(notify.campaign_name("x" * 100, "before", "after", "test")), 100)
            with patch.dict(os.environ, {"GITHUB_RUN_ATTEMPT": "2"}):
                self.assertNotEqual(test_first, notify.campaign_name("chart", "before", "after", "test"))

    def test_main_targets_correct_environment_without_touching_checkpoint(self):
        config = {"charts": {"chart": {"changelog": "CHANGELOG.md"}}}
        for mode, expected_list, expected_group in (
            ("production", CONFIG_VALUES["SENDGRID_LIST_ID"], 123),
            ("test", CONFIG_VALUES["SENDGRID_TEST_LIST_ID"], 124),
        ):
            with self.subTest(mode=mode), patch.dict(os.environ, {
                **CONFIG_VALUES, "EXECUTION_MODE": mode, "GITHUB_EVENT_NAME": "workflow_dispatch",
                "MANUAL_PRODUCTION": "true" if mode == "production" else "false",
                "BEFORE_SHA": "before", "AFTER_SHA": "after", "GITHUB_RUN_ID": "100",
            }), patch("builtins.open", return_value=io.StringIO(json.dumps(config))), patch.object(
                notify, "git", return_value="2026-12-21\n"
            ), patch.object(notify, "changed", return_value=True), patch.object(
                notify, "added_lines", return_value="## [1.0.0]\n- Change"
            ), patch.object(notify, "combined_changelog_text", return_value="## [1.0.0]\n- Change"), patch.object(
                notify, "validate_sendgrid_resources"
            ), patch.object(notify, "reconcile_production_contacts"), patch.object(
                notify, "deliver_campaign", return_value="scheduled"
            ) as deliver:
                notify.main()
                payload = deliver.call_args.args[1]
                self.assertEqual(payload["send_to"]["list_ids"], [expected_list])
                self.assertEqual(payload["email_config"]["suppression_group_id"], expected_group)
                self.assertEqual(payload["email_config"]["sender_id"], 456)
                self.assertEqual(payload["email_config"]["subject"].startswith("[TEST] "), mode == "test")
                self.assertEqual(payload["name"].startswith("[TEST] "), mode == "test")

    def test_campaign_payload_targets_list_and_group(self):
        payload = notify.campaign_payload("name", "subject", "<p>html</p>", "plain", "list", 123, 456)
        self.assertEqual(payload["send_to"], {"list_ids": ["list"]})
        self.assertEqual(payload["email_config"]["suppression_group_id"], 123)
        self.assertEqual(payload["email_config"]["sender_id"], 456)
        self.assertEqual(payload["email_config"]["plain_content"], "plain")
        self.assertFalse(payload["email_config"]["generate_plain_content"])

    def test_sendgrid_resource_metadata_prevents_cross_environment_targeting(self):
        list_id = CONFIG_VALUES["SENDGRID_TEST_LIST_ID"]
        sender = {"id": 456, "verified": True,
                  "from": {"email": "releases@example.com", "name": "Kubex"},
                  "reply_to": {"email": "team@example.com", "name": ""}, "address": "123 Test Street",
                  "city": "Example", "state": "", "zip": "A1A 1A1", "country": "Canada"}
        responses = [{"id": list_id, "name": "Kubex Release Updates - Test"},
                     {"id": 124, "name": "Kubex Release Updates - Test"}, {"results": [sender]}]
        with patch.object(notify, "request", side_effect=responses) as api:
            notify.validate_sendgrid_resources("key", "test", list_id, 124, 456)
            self.assertEqual(api.call_count, 3)
            self.assertNotIn("contact_sample", api.call_args_list[0].args[2])
            self.assertTrue(api.call_args_list[2].args[2].endswith("/marketing/senders"))
        responses[0] = {"id": list_id, "name": "Kubex Weekly Release Updates"}
        with patch.object(notify, "request", side_effect=responses):
            with self.assertRaisesRegex(ValueError, "contact list"):
                notify.validate_sendgrid_resources("key", "test", list_id, 124, 456)
        responses[0] = {"id": list_id, "name": "Kubex Release Updates - Test"}
        responses[1] = {"id": 124, "name": "Kubex Weekly Release Updates"}
        with patch.object(notify, "request", side_effect=responses):
            with self.assertRaisesRegex(ValueError, "unsubscribe group"):
                notify.validate_sendgrid_resources("key", "test", list_id, 124, 456)
        responses[1] = {"id": 124, "name": "Kubex Release Updates - Test"}
        responses[2] = {"results": [{**sender, "verified": False}]}
        with patch.object(notify, "request", side_effect=responses):
            with self.assertRaisesRegex(ValueError, "unverified"):
                notify.validate_sendgrid_resources("key", "test", list_id, 124, 456)

        for senders, message in (
            ({"results": [{**sender, "id": 999}]}, "missing"),
            ({"results": []}, "missing"),
            ({"senders": [sender]}, "response structure"),
            ({"results": [None]}, "sender record structure"),
            ({"results": [{"id": None}]}, "sender record structure"),
            ({"results": [{**sender, "verified": 1}]}, "verification response structure"),
            ({"results": [{**sender, "verified": None}]}, "verification response structure"),
            ({"results": [{**sender, "verified": "true"}]}, "verification response structure"),
            ({"results": [{**sender, "from": None}]}, "identity response structure"),
            ({"results": [{**sender, "reply_to": []}]}, "identity response structure"),
            ({"results": [{**sender, "from": {"email": "", "name": "Kubex"}}]}, "From or Reply-To"),
            ({"results": [{**sender, "address": ""}]}, "physical mailing address"),
            ({"results": [sender, sender]}, "duplicate sender ID"),
        ):
            with self.subTest(senders=senders), patch.object(
                notify, "request", side_effect=[*responses[:2], senders]
            ):
                with self.assertRaisesRegex(ValueError, message):
                    notify.validate_sendgrid_resources("key", "test", list_id, 124, 456)

        with patch.object(notify, "request", side_effect=[*responses[:2], {"results": [{**sender, "id": "456"}]}]):
            notify.validate_sendgrid_resources("key", "test", list_id, 124, 456)
        nested_sender = {**sender, "verified": {"status": True}}
        with patch.object(notify, "request", side_effect=[*responses[:2], [nested_sender]]):
            notify.validate_sendgrid_resources("key", "test", list_id, 124, 456)
        with patch.object(notify, "request", side_effect=[*responses[:2], [{**sender, "verified": {"status": False}}]]):
            with self.assertRaisesRegex(ValueError, "unverified"):
                notify.validate_sendgrid_resources("key", "test", list_id, 124, 456)
        with patch.object(notify, "request", side_effect=[*responses[:2], [{**sender, "verified": {"status": "true"}}]]):
            with self.assertRaisesRegex(ValueError, "verification response structure"):
                notify.validate_sendgrid_resources("key", "test", list_id, 124, 456)
        for index, message in ((0, "contact list response structure"),
                               (1, "unsubscribe group response structure")):
            malformed = list(responses)
            malformed[index] = []
            with patch.object(notify, "request", side_effect=malformed):
                with self.assertRaisesRegex(ValueError, message):
                    notify.validate_sendgrid_resources("key", "test", list_id, 124, 456)

        zero_contacts = [*responses[:2], {"results": [sender]}]
        zero_contacts[0] = {"id": list_id, "name": "Kubex Release Updates - Test", "contact_count": 0}
        with patch.object(notify, "request", side_effect=zero_contacts):
            with self.assertRaisesRegex(ValueError, "no contacts"):
                notify.validate_sendgrid_resources("key", "test", list_id, 124, 456)

    def test_reconcile_legacy_opted_in_contacts_preserves_suppressions(self):
        with patch.dict(os.environ, {"SUBSCRIBERS_KUBEX_AUTOMATION_STACK": "A@example.com; b@example.com"}), patch.object(
            notify, "request", side_effect=[{"job_id": "job-123"}, {"status": "completed"}]
        ) as api:
            notify.reconcile_production_contacts("key", "list-id")
        self.assertEqual(api.call_args_list[0].args[1:3], (
            "PUT", "https://api.sendgrid.com/v3/marketing/contacts"))
        self.assertEqual(api.call_args_list[0].args[3], {
            "list_ids": ["list-id"],
            "contacts": [{"email": "a@example.com"}, {"email": "b@example.com"}],
        })
        self.assertEqual(api.call_args_list[1].args[1:3], (
            "GET", notify.CONTACT_IMPORT_URL + "/job-123"))

    def test_reconcile_skips_absent_legacy_secret_but_rejects_malformed_secret(self):
        with patch.object(notify, "request") as api:
            self.assertFalse(notify.reconcile_production_contacts("key", "list-id"))
            api.assert_not_called()
        with patch.dict(os.environ, {"SUBSCRIBERS_KUBEX_AUTOMATION_STACK": "not-an-email"}), \
                patch.object(notify, "request") as api:
            with self.assertRaisesRegex(ValueError, "no valid opted-in subscribers"):
                notify.reconcile_production_contacts("key", "list-id")
            api.assert_not_called()

    def test_contact_import_wait_fails_closed_on_import_error(self):
        with patch.object(notify, "request", return_value={"status": "errored"}):
            with self.assertRaisesRegex(ValueError, "contact import failed"):
                notify.wait_for_contact_import("key", "job-123")

    def test_create_and_schedule_campaign(self):
        payload = notify.campaign_payload("name", "subject", "html", "plain", "list", 123, 456)
        with patch.object(notify, "find_campaign", return_value=None), patch.object(
            notify, "request", side_effect=[{"id": "campaign-id", "status": "draft"}, {"status": "scheduled"}]
        ) as api:
            self.assertEqual(notify.deliver_campaign("key", payload), "scheduled")
            self.assertEqual(api.call_args_list[0].args[1:3], ("POST", notify.SINGLE_SEND_URL))
            self.assertEqual(api.call_args_list[1].args[1], "PUT")
            self.assertEqual(api.call_args_list[1].args[3], {"send_at": "now"})

    def test_rerun_skips_scheduled_and_resumes_draft(self):
        payload = notify.campaign_payload("name", "subject", "html", "plain", "list", 123, 456)
        existing = {"id": "campaign-id"}
        detail = {**payload, "id": "campaign-id", "status": "scheduled"}
        with patch.object(notify, "find_campaign", return_value=existing), patch.object(
            notify, "request", return_value=detail
        ) as api:
            self.assertEqual(notify.deliver_campaign("key", payload), "scheduled")
            self.assertEqual(api.call_count, 1)
        detail["status"] = "draft"
        with patch.object(notify, "find_campaign", return_value=existing), patch.object(
            notify, "request", side_effect=[detail, {"status": "scheduled"}]
        ) as api:
            notify.deliver_campaign("key", payload)
            self.assertEqual(api.call_args_list[1].args[1], "PUT")

    def test_recovery_rejects_all_contacts_target(self):
        payload = notify.campaign_payload("name", "subject", "html", "plain", "list", 123, 456)
        detail = {**payload, "id": "campaign-id", "status": "draft",
                  "send_to": {"list_ids": ["list"], "all": True}}
        with patch.object(notify, "find_campaign", return_value={"id": "campaign-id"}), patch.object(
            notify, "request", return_value=detail
        ) as api:
            with self.assertRaisesRegex(ValueError, "differs from the prepared payload"):
                notify.deliver_campaign("key", payload)
            self.assertEqual(api.call_count, 1)

    def test_ambiguous_search_response_fails_closed(self):
        with patch.object(notify, "request", return_value={}):
            with self.assertRaisesRegex(ValueError, "ambiguous response"):
                notify.find_campaign("key", "name")

    def test_durable_campaign_intent_blocks_retries(self):
        with patch.object(notify, "campaign_intent_exists", return_value=True):
            with self.assertRaisesRegex(ValueError, "campaign creation intent"):
                notify.assert_no_prior_production_attempt("b" * 40, "c" * 40, "campaign")

    def test_preflight_failure_without_intent_allows_fresh_dispatch(self):
        with patch.object(notify, "campaign_intent_exists", return_value=False), patch.object(
                notify, "campaign_intent_refs", return_value=[]):
            notify.assert_no_prior_production_attempt("b" * 40, "c" * 40, "campaign")

    def test_overlapping_intent_blocks_a_changed_after_sha(self):
        old_before = "a" * 40
        old_after = "b" * 40
        new_after = "c" * 40
        with patch.object(notify, "campaign_intent_exists", return_value=False), patch.object(
                notify, "campaign_intent_refs", return_value=[{
                    "ref": "refs/changelog-notify/in-flight/" + "1" * 64 +
                           f"/{old_before}-{old_after}",
                    "before": old_before,
                    "after": old_after,
                }]), patch.object(notify, "is_ancestor", return_value=True):
            with self.assertRaisesRegex(ValueError, "overlapping campaign creation intent"):
                notify.assert_no_prior_production_attempt(old_before, new_after, "campaign")

    def test_same_process_intents_do_not_block_other_charts(self):
        before = "a" * 40
        after = "b" * 40
        notify.INTENTS_CREATED_THIS_PROCESS.add((before, after))
        self.addCleanup(notify.INTENTS_CREATED_THIS_PROCESS.discard, (before, after))
        with patch.object(notify, "campaign_intent_exists", return_value=False), patch.object(
                notify, "campaign_intent_refs", return_value=[{
                    "ref": "refs/changelog-notify/in-flight/" + "1" * 64 +
                           f"/{before}-{after}",
                    "before": before,
                    "after": after,
                }]), patch.object(notify, "is_ancestor", return_value=True):
            notify.assert_no_prior_production_attempt(before, after, "another-chart")

    def test_adjacent_intent_ranges_do_not_overlap_at_checkpoint(self):
        shared = "b" * 40
        next_after = "c" * 40
        with patch.object(notify, "campaign_intent_exists", return_value=False), patch.object(
                notify, "campaign_intent_refs", return_value=[{
                    "ref": "refs/changelog-notify/in-flight/" + "1" * 64 +
                           f"/{'a' * 40}-{shared}",
                    "before": "a" * 40,
                    "after": shared,
                }]), patch.object(notify, "is_ancestor", return_value=True):
            notify.assert_no_prior_production_attempt(shared, next_after, "next-campaign")

    def test_campaign_intent_blocks_retries_before_campaign_search(self):
        with patch.dict(os.environ, {"GITHUB_REPOSITORY": "owner/repo", "GITHUB_TOKEN": "token"}), patch.object(
            notify, "github_get", return_value=[]
        ), patch.object(notify, "github_api", return_value={}) as api:
            notify.record_campaign_intent("campaign", "a" * 40)
            self.assertEqual(api.call_args.args[0], "POST")
            self.assertEqual(api.call_args.args[2]["sha"], "a" * 40)

    def test_campaign_intent_malformed_response_fails_closed(self):
        with patch.dict(os.environ, {"GITHUB_REPOSITORY": "owner/repo", "GITHUB_TOKEN": "token"}):
            for response in ({}, [None], [{"object": {}}]):
                with self.subTest(response=response), patch.object(
                        notify, "github_get", return_value=response):
                    with self.assertRaisesRegex(ValueError, "matching refs response"):
                        notify.campaign_intent_exists("campaign")

    def test_production_rerun_without_visible_campaign_fails_closed(self):
        payload = notify.campaign_payload("name", "subject", "html", "plain", "list", 123, 456)
        with patch.dict(os.environ, {"GITHUB_REPOSITORY": "owner/repo", "GITHUB_RUN_ID": "100",
                                  "GITHUB_RUN_ATTEMPT": "2", "GITHUB_EVENT_NAME": "schedule"}), patch.object(
            notify, "find_campaign", return_value=None
        ), patch.object(notify, "assert_no_prior_production_attempt", side_effect=ValueError(
            "Production rerun has no visible campaign; inspect SendGrid before retrying creation"
        )), patch.object(notify, "request") as api:
            with self.assertRaisesRegex(ValueError, "Production rerun"):
                notify.deliver_campaign("key", payload, "production", "before", "after")
            api.assert_not_called()

    def test_recovery_id_reuses_verified_draft(self):
        campaign_id = "27c21bbf-a12c-440b-b8bf-c526975328ca"
        payload = notify.campaign_payload("name", "subject", "html", "plain", "list", 123, 456)
        detail = {**payload, "id": campaign_id, "status": "draft"}
        with patch.dict(os.environ, {"RECOVERY_CAMPAIGN_ID": campaign_id}), patch.object(
            notify, "find_campaign", return_value=None
        ), patch.object(notify, "request", side_effect=[detail, detail, {"status": "scheduled"}]) as api:
            notify.deliver_campaign("key", payload, "production", "before", "after")
            self.assertEqual(api.call_args_list[0].args[1], "GET")
            self.assertEqual(api.call_args_list[1].args[1], "GET")
            self.assertEqual(api.call_args_list[2].args[1], "PUT")

    def test_prior_attempt_cannot_create_new_draft_with_override(self):
        payload = notify.campaign_payload("name", "subject", "html", "plain", "list", 123, 456)
        with patch.dict(os.environ, {"GITHUB_EVENT_NAME": "workflow_dispatch",
                                  "PRODUCTION_RECOVERY_APPROVED": "true"}), patch.object(
            notify, "find_campaign", return_value=None
        ), patch.object(notify, "assert_no_prior_production_attempt", side_effect=ValueError("prior attempt")), patch.object(
            notify, "request"
        ) as api:
            with self.assertRaisesRegex(ValueError, "prior attempt"):
                notify.deliver_campaign("key", payload, "production", "before", "after")
            api.assert_not_called()

    def test_ambiguous_create_or_schedule_never_retries_mutation(self):
        payload = notify.campaign_payload("name", "subject", "html", "plain", "list", 123, 456)
        with patch.object(notify, "find_campaign", return_value=None), patch.object(
            notify, "request", side_effect=notify.SendGridError("create", 429)
        ) as api:
            with self.assertRaisesRegex(ValueError, "Search for name"):
                notify.deliver_campaign("key", payload)
            self.assertEqual(api.call_count, 1)
        with patch.object(notify, "find_campaign", return_value=None), patch.object(
            notify, "request", side_effect=[{"id": "campaign-id", "status": "draft"},
                                           notify.SendGridError("schedule", 503),
                                           {"id": "campaign-id", "status": "draft"}]
        ) as api:
            with self.assertRaisesRegex(ValueError, "status is draft"):
                notify.deliver_campaign("key", payload)
            self.assertEqual(api.call_count, 3)

    def test_ambiguous_schedule_reconciles_scheduled_status(self):
        payload = notify.campaign_payload("name", "subject", "html", "plain", "list", 123, 456)
        with patch.object(notify, "find_campaign", return_value=None), patch.object(
            notify, "request", side_effect=[{"id": "campaign-id", "status": "draft"},
                                           notify.SendGridError("schedule"),
                                           {"id": "campaign-id", "status": "scheduled"}]
        ) as api:
            self.assertEqual(notify.deliver_campaign("key", payload), "scheduled")
            self.assertEqual([call.args[1] for call in api.call_args_list], ["POST", "PUT", "GET"])

    def test_production_draft_requires_explicit_recovery_id(self):
        payload = notify.campaign_payload("name", "subject", "html", "plain", "list", 123, 456)
        detail = {**payload, "id": "campaign-id", "status": "draft"}
        with patch.dict(os.environ, {"RECOVERY_CAMPAIGN_ID": ""}), patch.object(
            notify, "find_campaign", return_value={"id": "campaign-id"}
        ), patch.object(notify, "request", return_value=detail) as api:
            with self.assertRaisesRegex(ValueError, "recovery_campaign_id"):
                notify.deliver_campaign("key", payload, "production", "before", "after")
            self.assertEqual(api.call_count, 1)

    def test_recovery_id_does_not_override_another_chart(self):
        payload = notify.campaign_payload("first", "subject", "html", "plain", "list", 123, 456)
        other_id = "27c21bbf-a12c-440b-b8bf-c526975328ca"
        detail = {**payload, "id": "first-id", "status": "scheduled"}
        with patch.dict(os.environ, {"RECOVERY_CAMPAIGN_ID": other_id}), patch.object(
            notify, "find_campaign", return_value={"id": "first-id"}
        ), patch.object(notify, "request", side_effect=[{"id": other_id, "name": "second"}, detail]) as api:
            self.assertEqual(notify.deliver_campaign("key", payload, "production", "before", "after"), "scheduled")
            self.assertEqual([call.args[1] for call in api.call_args_list], ["GET", "GET"])

    def test_unrelated_recovery_id_cannot_create_campaign(self):
        recovery_id = "27c21bbf-a12c-440b-b8bf-c526975328ca"
        payload = notify.campaign_payload("missing", "subject", "html", "plain", "list", 123, 456)
        with patch.dict(os.environ, {"RECOVERY_CAMPAIGN_ID": recovery_id}), patch.object(
            notify, "find_campaign", return_value=None
        ), patch.object(notify, "request", return_value={"id": recovery_id, "name": "another-chart"}) as api:
            with self.assertRaisesRegex(ValueError, "does not match campaign"):
                notify.deliver_campaign("key", payload, "production", "before", "after")
            self.assertEqual([call.args[1] for call in api.call_args_list], ["GET"])

    def test_partial_multi_chart_failure_blocks_new_campaign_on_rerun(self):
        first = notify.campaign_payload("first", "subject", "html", "plain", "list", 123, 456)
        second = notify.campaign_payload("second", "subject", "html", "plain", "list", 123, 456)
        with patch.dict(os.environ, {"RECOVERY_CAMPAIGN_ID": ""}), patch.object(
            notify, "find_campaign", return_value=None
        ), patch.object(notify, "assert_no_prior_production_attempt"), patch.object(
            notify, "record_campaign_intent"
        ), patch.object(notify, "request", side_effect=[{"id": "first-id", "status": "draft"},
                                           {"status": "scheduled"},
                                           notify.SendGridError("create", 503)]
        ) as api:
            self.assertEqual(notify.deliver_campaign("key", first, "production", "before", "after"), "scheduled")
            with self.assertRaisesRegex(ValueError, "creation may have succeeded"):
                notify.deliver_campaign("key", second, "production", "before", "after")
            self.assertEqual([call.args[1] for call in api.call_args_list], ["POST", "PUT", "POST"])
        scheduled_first = {**first, "id": "first-id", "status": "triggered"}
        with patch.object(notify, "find_campaign", side_effect=[{"id": "first-id"}, None]), patch.object(
            notify, "request", return_value=scheduled_first
        ) as api, patch.object(notify, "assert_no_prior_production_attempt", side_effect=ValueError("prior run")):
            self.assertEqual(notify.deliver_campaign("key", first, "production", "before", "after"), "triggered")
            with self.assertRaisesRegex(ValueError, "prior run"):
                notify.deliver_campaign("key", second, "production", "before", "after")
            self.assertEqual([call.args[1] for call in api.call_args_list], ["GET"])

    def test_checkpoint_failure_rerun_reuses_scheduled_campaign(self):
        payload = notify.campaign_payload("name", "subject", "html", "plain", "list", 123, 456)
        detail = {**payload, "id": "campaign-id", "status": "scheduled"}
        with patch.dict(os.environ, {"RECOVERY_CAMPAIGN_ID": ""}), patch.object(
            notify, "find_campaign", return_value={"id": "campaign-id"}
        ), patch.object(notify, "request", return_value=detail) as api:
            self.assertEqual(notify.deliver_campaign("key", payload, "production", "before", "after"), "scheduled")
            self.assertEqual([call.args[1] for call in api.call_args_list], ["GET"])

    def test_http_contract_search_create_and_schedule(self):
        campaign_id = "f27d010c-b458-455d-a2dc-a2e026def5ba"
        payload = notify.campaign_payload("Kubex Weekly Release Updates - 2026-12-21", "subject",
                                          "<p>html</p>", "plain", CONFIG_VALUES["SENDGRID_TEST_LIST_ID"], 124, 456)
        class Response:
            def __init__(self, data):
                self.data = json.dumps(data).encode()
            def __enter__(self):
                return self
            def __exit__(self, *args):
                pass
            def read(self):
                return self.data
        replies = [Response({"result": [], "_metadata": {}}),
                   Response({"id": campaign_id, "status": "draft"}),
                   Response({"status": "scheduled"})]
        with patch.object(notify.urllib.request, "urlopen", side_effect=replies) as send:
            self.assertEqual(notify.deliver_campaign("test-key", payload), "scheduled")
            requests = [call.args[0] for call in send.call_args_list]
            self.assertEqual([req.get_method() for req in requests], ["POST", "POST", "PUT"])
            self.assertEqual([req.full_url for req in requests], [
                notify.SINGLE_SEND_URL + "/search", notify.SINGLE_SEND_URL,
                notify.SINGLE_SEND_URL + "/" + campaign_id + "/schedule"])
            self.assertEqual(json.loads(requests[1].data), payload)
            self.assertEqual(json.loads(requests[2].data), {"send_at": "now"})
            self.assertEqual(requests[1].get_header("Authorization"), "Bearer test-key")
            self.assertEqual(payload["send_to"], {"list_ids": [CONFIG_VALUES["SENDGRID_TEST_LIST_ID"]]})
            self.assertNotIn("all", payload["send_to"])

    def test_http_rate_limit_retries_reads_only(self):
        error = urllib.error.HTTPError("https://api.sendgrid.com", 429, "rate limit", {}, io.BytesIO(b"{}"))
        class Response:
            status = 200
            def __enter__(self):
                return self
            def __exit__(self, *args):
                pass
            def read(self):
                return b'{"result": []}'
        with patch.object(notify.urllib.request, "urlopen", side_effect=[error, Response()]) as urlopen, patch.object(
            notify.time, "sleep"
        ):
            self.assertEqual(notify.request("key", "POST", notify.SINGLE_SEND_URL + "/search",
                                            {"name": "name"}, read_only=True), {"result": []})
            self.assertEqual(urlopen.call_count, 2)
        error = urllib.error.HTTPError("https://api.sendgrid.com", 429, "rate limit", {}, io.BytesIO(b"{}"))
        with patch.object(notify.urllib.request, "urlopen", side_effect=error) as urlopen:
            with self.assertRaises(notify.SendGridError):
                notify.request("key", "POST", notify.SINGLE_SEND_URL, {"name": "name"})
            self.assertEqual(urlopen.call_count, 1)

    def test_no_changed_chart_does_not_call_sendgrid(self):
        config = {"charts": {"chart": {"changelog": "CHANGELOG.md"}}}
        with patch.dict(os.environ, {"BEFORE_SHA": "before", "AFTER_SHA": "after",
                                  "EXECUTION_MODE": "production", "GITHUB_EVENT_NAME": "schedule"}), patch(
            "builtins.open", return_value=io.StringIO(json.dumps(config))
        ), patch.object(notify, "changed", return_value=False), patch.object(notify, "request") as api:
            notify.main()
            api.assert_not_called()

    def test_dependency_metadata_is_read_from_yaml(self):
        chart = """
dependencies:
  - name: engine
    version: "1.2.3"
  - name: other
    version: 4.5.6
"""
        with patch.object(notify, "file_at", return_value=chart):
            self.assertEqual(
                notify.dependency_names("after", "Chart.yaml"),
                ["engine", "other"],
            )
            self.assertEqual(
                notify.dependency_version("after", "Chart.yaml", "engine"),
                "1.2.3",
            )

    def test_subchart_notes_require_a_stack_version_upgrade(self):
        chart_path = "charts/stack/Chart.yaml"
        engine_path = "charts/engine/CHANGELOG.md"
        old_chart = "dependencies:\n  - name: engine\n    version: 1.0.0\n"
        new_chart = "dependencies:\n  - name: engine\n    version: 1.1.0\n"
        engine_changelog = "## [1.1.0]\n\n### Fixed\n- A fix.\n"

        def fake_file_at(ref, path):
            if path == chart_path:
                return old_chart if ref == "before" else new_chart
            if path == engine_path:
                return engine_changelog
            return ""

        config = {
            "include_subcharts": True,
            "subchart_changelog_template": "charts/{dependency}/CHANGELOG.md",
            "includes": [],
        }
        with patch.object(notify, "file_at", side_effect=fake_file_at):
            result = notify.combined_changelog_text(
                "before", "after", "charts/stack/CHANGELOG.md", "", config,
                "https://github.com", "owner/repo",
            )
        self.assertIn("A fix.", result)

    def test_missing_subchart_changelog_is_skipped(self):
        config = {
            "include_subcharts": True,
            "subchart_changelog_template": "charts/{dependency}/CHANGELOG.md",
            "includes": [],
        }
        chart = "dependencies:\n  - name: engine\n    version: 1.1.0\n"

        def fake_file_at(ref, path):
            return chart if path.endswith("Chart.yaml") else ""

        with patch.object(notify, "file_at", side_effect=fake_file_at):
            result = notify.combined_changelog_text(
                "before", "after", "charts/stack/CHANGELOG.md", "", config,
                "https://github.com", "owner/repo",
            )
        self.assertEqual(result, "")

    def test_unsafe_link_scheme_is_removed(self):
        result = notify.build_html(
            "chart", "[unsafe](javascript:alert(1))", "https://example.com"
        )
        self.assertNotIn("javascript:", result)
        self.assertIn('<a rel="noopener noreferrer">unsafe</a>', result)

    def test_email_bodies_use_verified_sender_address_tags(self):
        text = notify.build_text("chart", "Notes", "https://example.com")
        html = notify.build_html("chart", "Notes", "https://example.com")
        for tag in ("{{Sender_Name}}", "{{Sender_Address}}", "{{Sender_City}}", "{{Sender_Country}}"):
            self.assertIn(tag, text)
            self.assertIn(tag, html)

    def test_html_email_starts_with_kubex_logo(self):
        result = notify.build_html("chart", "Notes", "https://example.com")
        logo = '<img src="https://kubex.ai/wp-content/uploads/kubex-logo.png"'
        self.assertLess(result.index(logo), result.index("<h2"))
        self.assertIn('width="144"', result)

    def test_marketing_footer_uses_supported_tags_and_privacy_link(self):
        result = notify.build_html("chart", "Notes", "https://example.com")
        self.assertIn('<a href="{{{unsubscribe}}}">', result)
        self.assertIn('{{{unsubscribe_preferences}}}', result)
        self.assertIn('https://kubex.ai/legal/privacy/', result)
        self.assertNotIn('<%asm_', result)
        self.assertIn('{{{unsubscribe}}}', notify.build_text("chart", "Notes", "https://example.com"))

    def test_markdown_is_rendered_before_sanitizing(self):
        result = notify.build_html(
            "chart", "`<release>-ai-cdi-reader`\n\n> **Breaking:** details\n\n<https://example.com>",
            "https://example.com",
        )
        self.assertIn("<code>&lt;release&gt;-ai-cdi-reader</code>", result)
        self.assertIn("<blockquote>", result)
        self.assertIn('href="https://example.com"', result)

    def test_component_headings_are_colorized(self):
        result = notify.build_html(
            "chart", "## gpu-process-exporter release notes\n\nDetails", "https://example.com"
        )
        color = notify.component_heading_color("gpu-process-exporter")
        self.assertIn(f"color:{color}", result)
        self.assertIn("gpu-process-exporter release notes</h2>", result)

    def test_related_components_share_a_color_and_other_stack_components_do_not(self):
        self.assertEqual(
            notify.component_heading_color("kubex-ai-cdi"),
            notify.component_heading_color("kubex-connector"),
        )
        components = [
            "container-optimization-data-forwarder",
            "kubex-automation-engine",
            "prometheus",
            "beyla",
            "k8s-ephemeral-storage-metrics",
            "gpu-process-exporter",
            "node-labeler",
        ]
        colors = [notify.component_heading_color(component) for component in components]
        self.assertEqual(len(colors), len(set(colors)))
        self.assertNotIn(colors[0], {
            notify.component_heading_color("kubex-ai-cdi"),
            notify.component_heading_color("kubex-connector"),
        })

    def test_component_heading_color_does_not_depend_on_order(self):
        first = notify.build_html(
            "chart",
            "## gpu-process-exporter release notes\n\nA\n\n## engine release notes\n\nB",
            "https://example.com",
        )
        second = notify.build_html(
            "chart",
            "## engine release notes\n\nB\n\n## gpu-process-exporter release notes\n\nA",
            "https://example.com",
        )
        for component in ("gpu-process-exporter", "engine"):
            color = notify.component_heading_color(component)
            self.assertEqual(first.count(f"color:{color}"), second.count(f"color:{color}"))

    def test_test_mode_subject_is_marked(self):
        self.assertEqual(
            notify.email_subject("chart", "1.2.3", True),
            "[TEST] chart v1.2.3: weekly release digest",
        )

    def test_html_preview_is_written(self):
        with tempfile.TemporaryDirectory() as directory, patch.dict(
            os.environ, {"PREVIEW_DIR": directory}
        ):
            notify.write_html_preview("kubex-automation-stack", "<html>preview</html>")
            preview = Path(directory) / "kubex-automation-stack.html"
            self.assertEqual(preview.read_text(encoding="utf-8"), "<html>preview</html>")

    def test_dry_run_previews_do_not_require_recipients(self):
        config = {
            "charts": {
                "chart": {
                    "changelog": "CHANGELOG.md",
                },
            },
        }
        with tempfile.TemporaryDirectory() as directory, patch.dict(
            os.environ,
            {
                **CONFIG_VALUES,
                "EXECUTION_MODE": "dry-run",
                "PREVIEW_DIR": directory,
                "BEFORE_SHA": "before",
                "AFTER_SHA": "after",
                "GITHUB_REPOSITORY": "owner/repo",
            },
            clear=False,
        ), patch.object(notify, "CONFIG_PATH", "config.json"), patch.object(
            notify, "git", return_value="2026-12-21\n"
        ), patch(
            "builtins.open", return_value=io.StringIO(json.dumps(config))
        ), patch.object(
            notify, "changed", return_value=True
        ), patch.object(
            notify, "added_lines", return_value="## [1.0.0]\n\n- Change"
        ), patch.object(notify, "combined_changelog_text", return_value="- Change"), patch.object(
            notify, "release_version", return_value="1.0.0"
        ), patch.object(notify, "request") as api, patch.object(notify, "deliver_campaign") as deliver:
            notify.main()
            api.assert_not_called()
            deliver.assert_not_called()
            self.assertTrue((Path(directory) / "chart.html").exists())
            payload = json.loads((Path(directory) / "chart-payload.json").read_text())
            self.assertIn("send_to", payload)
            self.assertNotIn("personalizations", payload)
            self.assertEqual(payload["send_to"]["list_ids"], ["<production contact list>"])

    def test_prerelease_and_build_metadata_are_matched(self):
        changelog = "## [1.2.0-rc.1+build.7]\n- Candidate\n"
        result = notify.release_notes_between(
            changelog, "1.1.0", "1.2.0-rc.1+build.7")
        self.assertIn("Candidate", result)

    def test_new_dependency_includes_notes_through_adopted_version(self):
        changelog = "## [1.2.0]\n- Candidate\n## [1.1.0]\n- Older\n"
        result = notify.release_notes_between(changelog, None, "1.2.0")
        self.assertIn("Candidate", result)

    def test_prerelease_sections_are_selected(self):
        changelog = """
## [1.2.0-rc.1]
- Candidate

## [1.1.0]
- Older
"""
        result = notify.release_notes_between(changelog, "1.1.0", "1.2.0-rc.1")
        self.assertIn("Candidate", result)

    def test_malformed_dependency_metadata_fails_clearly(self):
        with self.assertRaisesRegex(ValueError, "dependencies must be a list"):
            notify.chart_dependencies("dependencies: [engine]\n")


if __name__ == "__main__":
    unittest.main()
