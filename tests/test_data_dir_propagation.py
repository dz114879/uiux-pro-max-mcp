import csv
import shutil
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from uiux_pro_max_mcp.config import DATA_DIR
from uiux_pro_max_mcp.services import DesignSystemService, MetadataService, PersistenceService, SearchService
from uiux_pro_max_mcp.utils.paths import to_portable_path


class DataDirPropagationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)
        self.temp_root = Path(self.temp_dir.name)
        self.data_dir = self.temp_root / "custom-data"
        shutil.copytree(DATA_DIR, self.data_dir)
        self._write_custom_data()

    def test_search_service_uses_custom_data_dir_for_search_preload_metadata_and_multiple_stack_queries(self) -> None:
        service = SearchService(data_dir=self.data_dir)
        metadata_service = MetadataService(data_dir=self.data_dir, search_service=service)

        knowledge_response = service.search_knowledge(
            query="orbital analytics cockpit",
            domain="style",
            max_results=1,
        )
        self.assertTrue(knowledge_response["ok"], knowledge_response)
        knowledge_payload = knowledge_response["data"]
        self.assertEqual("Nebula Grid", knowledge_payload["results"][0]["Style Category"])
        self.assertEqual(
            to_portable_path(self.data_dir / "styles.csv"),
            knowledge_payload["source"]["path"],
        )

        html_tailwind_response = service.search_stack_guidelines(
            query="orbital tailwind animation",
            stack="html-tailwind",
            max_results=1,
        )
        self.assertTrue(html_tailwind_response["ok"], html_tailwind_response)
        html_tailwind_payload = html_tailwind_response["data"]
        self.assertEqual("Use orbital-safe transition utilities", html_tailwind_payload["results"][0]["Guideline"])
        self.assertEqual(
            to_portable_path(self.data_dir / "stacks" / "html-tailwind.csv"),
            html_tailwind_payload["source"]["path"],
        )

        react_native_response = service.search_stack_guidelines(
            query="orbital list virtualization",
            stack="react-native",
            max_results=1,
        )
        self.assertTrue(react_native_response["ok"], react_native_response)
        react_native_payload = react_native_response["data"]
        self.assertEqual(
            "Use orbital list virtualization",
            react_native_payload["results"][0]["Guideline"],
        )
        self.assertEqual(
            to_portable_path(self.data_dir / "stacks" / "react-native.csv"),
            react_native_payload["source"]["path"],
        )

        metadata_response = metadata_service.get_metadata()
        self.assertTrue(metadata_response["ok"], metadata_response)
        metadata_payload = metadata_response["data"]
        self.assertEqual(to_portable_path(self.data_dir / "styles.csv"), metadata_payload["domain_files"]["style"]["path"])
        self.assertEqual(1, metadata_payload["stack_files"]["html-tailwind"]["row_count"])
        self.assertEqual(1, metadata_payload["stack_files"]["react"]["row_count"])
        self.assertEqual(1, metadata_payload["stack_files"]["react-native"]["row_count"])

        preload_response = service.preload_indexes(include_stacks=True, force_reload=True)
        self.assertTrue(preload_response["ok"], preload_response)
        preload_payload = preload_response["data"]
        html_tailwind_index = next(index for index in preload_payload["indexes"] if index["kind"] == "stack" and index["name"] == "html-tailwind")
        react_native_index = next(index for index in preload_payload["indexes"] if index["kind"] == "stack" and index["name"] == "react-native")
        self.assertEqual(to_portable_path(self.data_dir / "stacks" / "html-tailwind.csv"), html_tailwind_index["path"])
        self.assertEqual(to_portable_path(self.data_dir / "stacks" / "react-native.csv"), react_native_index["path"])

    def test_design_system_service_uses_custom_data_dir_for_generation_and_warmup(self) -> None:
        service = DesignSystemService(data_dir=self.data_dir)

        response = service.generate(
            query="orbital analytics cockpit",
            project_name="Orbital Ops",
        )
        self.assertTrue(response["ok"], response)
        payload = response["data"]
        self.assertEqual("Orbital Analytics", payload["category"])
        self.assertEqual("Telemetry Landing", payload["pattern"]["name"])
        self.assertEqual("Nebula Grid", payload["style"]["name"])
        self.assertEqual("#101522", payload["colors"]["primary"])
        self.assertEqual("Orbitron", payload["typography"]["heading"])
        self.assertEqual("Neon motion trail", payload["key_effects"])
        self.assertEqual({"density": "high"}, payload["decision_rules"])

        warmup_response = service.warmup(force_reload=True)
        self.assertTrue(warmup_response["ok"], warmup_response)
        self.assertEqual(1, warmup_response["data"]["reasoning_rule_count"])

    def test_persistence_service_uses_design_system_service_data_dir_for_page_overrides(self) -> None:
        design_system_service = DesignSystemService(data_dir=self.data_dir)
        service = PersistenceService(
            design_system_service=design_system_service,
            workspace_root=self.temp_root,
        )

        response = service.generate_and_persist(
            query="orbital analytics cockpit",
            project_name="Orbital Ops",
            page="Dashboard",
            overwrite=False,
        )
        self.assertTrue(response["ok"], response)

        page_file = self.temp_root / "design-system" / "orbital-ops" / "pages" / "dashboard.md"
        page_content = page_file.read_text(encoding="utf-8")
        self.assertIn("Effects: Neon motion trail", page_content)
        self.assertIn("CTA Placement: Control bar", page_content)

    def _write_custom_data(self) -> None:
        self._write_csv(
            self.data_dir / "styles.csv",
            [
                "Style Category",
                "Type",
                "Keywords",
                "Primary Colors",
                "Effects & Animation",
                "Best For",
                "Performance",
                "Accessibility",
                "Framework Compatibility",
                "Complexity",
                "AI Prompt Keywords",
                "CSS/Technical Keywords",
                "Implementation Checklist",
                "Design System Variables",
            ],
            [
                {
                    "Style Category": "Nebula Grid",
                    "Type": "Dashboard",
                    "Keywords": "orbital analytics cockpit neon telemetry",
                    "Primary Colors": "#101522 #6EE7F9",
                    "Effects & Animation": "Neon motion trail",
                    "Best For": "Orbital Analytics",
                    "Performance": "GPU-friendly",
                    "Accessibility": "AA",
                    "Framework Compatibility": "React, Vue",
                    "Complexity": "Medium",
                    "AI Prompt Keywords": "nebula grid orbital analytics cockpit",
                    "CSS/Technical Keywords": "grid backdrop-blur shadow-cyan",
                    "Implementation Checklist": "contrast motion density",
                    "Design System Variables": "--surface-orbit --accent-cyan",
                }
            ],
        )
        self._write_csv(
            self.data_dir / "products.csv",
            [
                "Product Type",
                "Keywords",
                "Primary Style Recommendation",
                "Secondary Styles",
                "Landing Page Pattern",
                "Dashboard Style (if applicable)",
                "Color Palette Focus",
                "Key Considerations",
            ],
            [
                {
                    "Product Type": "Orbital Analytics",
                    "Keywords": "orbital analytics cockpit telemetry mission control",
                    "Primary Style Recommendation": "Nebula Grid",
                    "Secondary Styles": "Minimal Futurism",
                    "Landing Page Pattern": "Telemetry Landing",
                    "Dashboard Style (if applicable)": "Dense command center",
                    "Color Palette Focus": "Electric cyan on deep navy",
                    "Key Considerations": "Real-time visibility and dense monitoring",
                }
            ],
        )
        self._write_csv(
            self.data_dir / "colors.csv",
            [
                "Product Type",
                "Primary",
                "On Primary",
                "Secondary",
                "On Secondary",
                "Accent",
                "On Accent",
                "Background",
                "Foreground",
                "Card",
                "Card Foreground",
                "Muted",
                "Muted Foreground",
                "Border",
                "Destructive",
                "On Destructive",
                "Ring",
                "Notes",
            ],
            [
                {
                    "Product Type": "Orbital Analytics",
                    "Primary": "#101522",
                    "On Primary": "#F8FAFC",
                    "Secondary": "#172554",
                    "On Secondary": "#E0F2FE",
                    "Accent": "#6EE7F9",
                    "On Accent": "#082F49",
                    "Background": "#020617",
                    "Foreground": "#E2E8F0",
                    "Card": "#0F172A",
                    "Card Foreground": "#E2E8F0",
                    "Muted": "#1E293B",
                    "Muted Foreground": "#94A3B8",
                    "Border": "#1D4ED8",
                    "Destructive": "#DC2626",
                    "On Destructive": "#FFFFFF",
                    "Ring": "#38BDF8",
                    "Notes": "Electric cyan accents for telemetry emphasis",
                }
            ],
        )
        self._write_csv(
            self.data_dir / "landing.csv",
            [
                "Pattern Name",
                "Keywords",
                "Section Order",
                "Primary CTA Placement",
                "Color Strategy",
                "Conversion Optimization",
            ],
            [
                {
                    "Pattern Name": "Telemetry Landing",
                    "Keywords": "orbital analytics cockpit telemetry dashboard",
                    "Section Order": "Hero > Mission Metrics > Alert Stream > CTA",
                    "Primary CTA Placement": "Control bar",
                    "Color Strategy": "Deep navy base with cyan highlights",
                    "Conversion Optimization": "Drive demo requests from hero and sticky CTA",
                }
            ],
        )
        self._write_csv(
            self.data_dir / "typography.csv",
            [
                "Font Pairing Name",
                "Category",
                "Heading Font",
                "Body Font",
                "Mood/Style Keywords",
                "Best For",
                "Google Fonts URL",
                "CSS Import",
                "Tailwind Config",
                "Notes",
            ],
            [
                {
                    "Font Pairing Name": "Orbitron + Inter",
                    "Category": "Sans Serif",
                    "Heading Font": "Orbitron",
                    "Body Font": "Inter",
                    "Mood/Style Keywords": "futuristic precise orbital",
                    "Best For": "Orbital Analytics",
                    "Google Fonts URL": "https://fonts.google.com/specimen/Orbitron",
                    "CSS Import": "@import url('https://fonts.googleapis.com/css2?family=Orbitron:wght@500;700&family=Inter:wght@400;600;700&display=swap');",
                    "Tailwind Config": "fontFamily: { heading: ['Orbitron'], body: ['Inter'] }",
                    "Notes": "High-legibility telemetry pairing",
                }
            ],
        )
        self._write_csv(
            self.data_dir / "ux-guidelines.csv",
            [
                "Category",
                "Issue",
                "Platform",
                "Description",
                "Do",
                "Don't",
                "Code Example Good",
                "Code Example Bad",
                "Severity",
            ],
            [
                {
                    "Category": "Dashboard",
                    "Issue": "Telemetry overload",
                    "Platform": "Web",
                    "Description": "Balance dense telemetry with scanning speed for orbital analytics cockpit flows.",
                    "Do": "Highlight critical signals with progressive emphasis",
                    "Don't": "Flatten all metrics to identical weight",
                    "Code Example Good": "good example",
                    "Code Example Bad": "bad example",
                    "Severity": "high",
                }
            ],
        )
        self._write_csv(
            self.data_dir / "stacks" / "html-tailwind.csv",
            [
                "No",
                "Category",
                "Guideline",
                "Description",
                "Do",
                "Don't",
                "Code Good",
                "Code Bad",
                "Severity",
                "Docs URL",
            ],
            [
                {
                    "No": "1",
                    "Category": "Animation",
                    "Guideline": "Use orbital-safe transition utilities",
                    "Description": "Prefer concise Tailwind transition utilities for telemetry hover states.",
                    "Do": "Use transition-colors duration-200 for dashboard controls",
                    "Don't": "Author bespoke keyframes for simple hover polish",
                    "Code Good": "class='transition-colors duration-200'",
                    "Code Bad": "@keyframes orbitalGlow { ... }",
                    "Severity": "medium",
                    "Docs URL": "https://example.com/orbital-tailwind-transitions",
                }
            ],
        )
        self._write_csv(
            self.data_dir / "stacks" / "react.csv",
            [
                "No",
                "Category",
                "Guideline",
                "Description",
                "Do",
                "Don't",
                "Code Good",
                "Code Bad",
                "Severity",
                "Docs URL",
            ],
            [
                {
                    "No": "1",
                    "Category": "Performance",
                    "Guideline": "Memoize orbital dashboard selectors",
                    "Description": "Stabilize expensive telemetry derivations with memoization.",
                    "Do": "Use useMemo for derived mission metrics",
                    "Don't": "Recompute heavy selectors on every render",
                    "Code Good": "const stats = useMemo(() => deriveStats(events), [events])",
                    "Code Bad": "const stats = deriveStats(events)",
                    "Severity": "high",
                    "Docs URL": "https://example.com/orbital-react-memo",
                }
            ],
        )
        self._write_csv(
            self.data_dir / "stacks" / "react-native.csv",
            [
                "No",
                "Category",
                "Guideline",
                "Description",
                "Do",
                "Don't",
                "Code Good",
                "Code Bad",
                "Severity",
                "Docs URL",
            ],
            [
                {
                    "No": "1",
                    "Category": "Lists",
                    "Guideline": "Use orbital list virtualization",
                    "Description": "Optimize long telemetry feeds with stable keys and virtualization.",
                    "Do": "Use FlashList for dense orbital event streams",
                    "Don't": "Render every row eagerly",
                    "Code Good": "<FlashList data={events} />",
                    "Code Bad": "{events.map(renderRow)}",
                    "Severity": "high",
                    "Docs URL": "https://example.com/orbital-list-virtualization",
                }
            ],
        )
        self._write_csv(
            self.data_dir / "ui-reasoning.csv",
            [
                "UI_Category",
                "Recommended_Pattern",
                "Style_Priority",
                "Color_Mood",
                "Typography_Mood",
                "Key_Effects",
                "Anti_Patterns",
                "Decision_Rules",
                "Severity",
            ],
            [
                {
                    "UI_Category": "Orbital Analytics",
                    "Recommended_Pattern": "Telemetry Landing",
                    "Style_Priority": "Nebula Grid + Data Dense",
                    "Color_Mood": "Electric focus",
                    "Typography_Mood": "Precision tech",
                    "Key_Effects": "Animated telemetry glow",
                    "Anti_Patterns": "Muted dashboards + flat hierarchy",
                    "Decision_Rules": '{"density": "high"}',
                    "Severity": "HIGH",
                }
            ],
        )

    def _write_csv(self, path: Path, fieldnames: list[str], rows: list[dict[str, str]]) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "w", encoding="utf-8", newline="") as file_handle:
            writer = csv.DictWriter(file_handle, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(rows)


if __name__ == "__main__":
    unittest.main()
