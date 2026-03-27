import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from uiux_pro_max_mcp.engine.design_system import generate_design_system, persist_design_system
from uiux_pro_max_mcp.services import PersistenceService
from uiux_pro_max_mcp.utils.errors import FileConflictError, WorkspaceBoundaryError


def _sample_design_system(project_name: str = "Legacy Demo") -> dict:
    return {
        "project_name": project_name,
        "category": "Dashboard",
        "pattern": {
            "name": "Hero + Features + CTA",
            "sections": "Hero > Features > CTA",
            "cta_placement": "Above fold",
            "color_strategy": "",
            "conversion": "",
        },
        "style": {
            "name": "Minimalism",
            "type": "General",
            "effects": "",
            "keywords": "clean simple dashboard",
            "best_for": "Dashboards",
            "performance": "High",
            "accessibility": "Good",
        },
        "colors": {"primary": "#2563EB", "secondary": "#3B82F6", "cta": "#F97316", "background": "#F8FAFC", "text": "#1E293B", "notes": ""},
        "typography": {"heading": "Inter", "body": "Inter", "mood": "Clean", "best_for": "Interfaces", "google_fonts_url": "", "css_import": ""},
        "key_effects": "Subtle hover transitions",
        "anti_patterns": "",
        "decision_rules": {},
        "severity": "MEDIUM",
    }


class PersistenceServiceTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)
        self.workspace_root = Path(self.temp_dir.name)
        self.service = PersistenceService(workspace_root=self.workspace_root)

    def test_generate_and_persist_creates_workspace_scoped_files(self) -> None:
        response = self.service.generate_and_persist(
            query="fintech dark dashboard",
            project_name="AI Search",
            page="Home",
            output_dir="artifacts",
            overwrite=False,
        )

        self.assertTrue(response["ok"], response)
        payload = response["data"]

        self.assertEqual("success", payload["status"])
        self.assertEqual("artifacts/design-system/ai-search", payload["design_system_dir"])
        self.assertEqual(
            [
                "artifacts/design-system/ai-search/MASTER.md",
                "artifacts/design-system/ai-search/pages/home.md",
            ],
            payload["created_files"],
        )
        self.assertEqual([], payload["overwritten_files"])
        self.assertIn("artifacts/design-system/ai-search", payload["created_directories"])
        self.assertIn("artifacts/design-system/ai-search/pages", payload["created_directories"])

        self.assertTrue(
            (self.workspace_root / "artifacts" / "design-system" / "ai-search" / "MASTER.md").exists()
        )
        self.assertTrue(
            (self.workspace_root / "artifacts" / "design-system" / "ai-search" / "pages" / "home.md").exists()
        )

    def test_generate_and_persist_rejects_paths_outside_workspace(self) -> None:
        outside_dir = self.workspace_root.parent / "outside-output"
        response = self.service.generate_and_persist(
            query="fintech dark dashboard",
            project_name="Escape Attempt",
            output_dir=outside_dir,
            overwrite=False,
        )

        self.assertFalse(response["ok"], response)
        self.assertEqual("workspace_boundary_error", response["error"]["code"])
        self.assertEqual(
            "Target path must stay inside the workspace root. If this MCP is being used from another workspace, update UIUX_PRO_MAX_MCP_WORKSPACE_ROOT in the MCP client config to that workspace root. If the model selected the wrong write location, change output_dir to '.' or another path relative to the configured workspace root.",
            response["error"]["message"],
        )

    def test_generate_and_persist_requires_explicit_overwrite(self) -> None:
        first_response = self.service.generate_and_persist(
            query="fintech dark dashboard",
            project_name="Overwrite Demo",
            page="Home",
            overwrite=False,
        )
        self.assertTrue(first_response["ok"], first_response)

        second_response = self.service.generate_and_persist(
            query="fintech dark dashboard",
            project_name="Overwrite Demo",
            page="Home",
            overwrite=False,
        )
        self.assertFalse(second_response["ok"], second_response)
        self.assertEqual("file_conflict", second_response["error"]["code"])

        overwrite_response = self.service.generate_and_persist(
            query="fintech dark dashboard",
            project_name="Overwrite Demo",
            page="Home",
            overwrite=True,
        )
        self.assertTrue(overwrite_response["ok"], overwrite_response)
        self.assertEqual(
            [
                "design-system/overwrite-demo/MASTER.md",
                "design-system/overwrite-demo/pages/home.md",
            ],
            overwrite_response["data"]["overwritten_files"],
        )


class LegacyEnginePersistenceTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)
        self.workspace_root = Path(self.temp_dir.name)

    def test_legacy_persist_design_system_rejects_paths_outside_workspace(self) -> None:
        outside_dir = self.workspace_root.parent / "outside-output"

        with self.assertRaises(WorkspaceBoundaryError):
            persist_design_system(
                _sample_design_system("Escape Attempt"),
                output_dir=outside_dir,
                workspace_root=self.workspace_root,
            )

    def test_legacy_persist_design_system_requires_explicit_overwrite(self) -> None:
        design_system = _sample_design_system("Overwrite Demo")

        first_payload = persist_design_system(design_system, workspace_root=self.workspace_root)
        self.assertEqual("success", first_payload["status"])
        self.assertEqual("design-system/overwrite-demo", first_payload["design_system_dir"])

        with self.assertRaises(FileConflictError):
            persist_design_system(design_system, workspace_root=self.workspace_root)

        overwrite_payload = persist_design_system(design_system, workspace_root=self.workspace_root, overwrite=True)
        self.assertEqual(["design-system/overwrite-demo/MASTER.md"], overwrite_payload["overwritten_files"])

    def test_legacy_generate_design_system_persist_uses_workspace_guardrails(self) -> None:
        outside_dir = self.workspace_root.parent / "outside-generate"

        with self.assertRaises(WorkspaceBoundaryError):
            generate_design_system(
                query="fintech dark dashboard",
                project_name="Escape Attempt",
                persist=True,
                output_dir=outside_dir,
                workspace_root=self.workspace_root,
            )


if __name__ == "__main__":
    unittest.main()
