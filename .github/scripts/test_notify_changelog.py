#!/usr/bin/env python3
import importlib.util
import hashlib
import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch


MODULE_PATH = Path(__file__).with_name("notify_changelog.py")
SPEC = importlib.util.spec_from_file_location("notify_changelog", MODULE_PATH)
notify = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(notify)


class NotifyChangelogTests(unittest.TestCase):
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

    def test_email_bodies_include_postal_address(self):
        address = "200 – 120 East Beaver Creek Rd Richmond Hill, ON L4B 4V1 Canada."
        text = notify.build_text("chart", "Notes", "https://example.com")
        html = notify.build_html("chart", "Notes", "https://example.com")
        self.assertIn(address, text)
        self.assertIn(address, html)

    def test_html_email_starts_with_kubex_logo(self):
        result = notify.build_html("chart", "Notes", "https://example.com")
        logo = '<img src="https://kubex.ai/wp-content/uploads/kubex-logo-1.png"'
        self.assertLess(result.index(logo), result.index("<h2"))
        self.assertIn('width="240"', result)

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
            "from": {"email": "releases@example.com"},
            "charts": {
                "chart": {
                    "changelog": "CHANGELOG.md",
                    "subscribers_secret": "SUBSCRIBERS_CHART",
                    "unsubscribe_group_id": 123,
                },
            },
        }
        with tempfile.TemporaryDirectory() as directory, patch.dict(
            os.environ,
            {
                "DRY_RUN": "true",
                "PREVIEW_DIR": directory,
                "SUBSCRIBERS_CHART": "not-an-email",
                "BEFORE_SHA": "before",
                "AFTER_SHA": "after",
                "GITHUB_REPOSITORY": "owner/repo",
            },
            clear=False,
        ), patch.object(notify, "CONFIG_PATH", "config.json"), patch(
            "builtins.open", return_value=io.StringIO(json.dumps(config))
        ), patch.object(notify, "configured_postal_address", return_value=""), patch.object(
            notify, "changed", return_value=True
        ), patch.object(
            notify, "added_lines", return_value="## [1.0.0]\n\n- Change"
        ), patch.object(notify, "combined_changelog_text", return_value="- Change"), patch.object(
            notify, "release_version", return_value="1.0.0"
        ):
            notify.main()
            self.assertTrue((Path(directory) / "chart.html").exists())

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
