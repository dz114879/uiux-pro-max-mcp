import tomllib
import unittest
from pathlib import Path

from uiux_pro_max_mcp import __version__


class ReleaseMetadataTests(unittest.TestCase):
    def test_pyproject_uses_dynamic_version_from_package(self) -> None:
        pyproject_path = Path(__file__).resolve().parents[1] / "pyproject.toml"
        pyproject_data = tomllib.loads(pyproject_path.read_text(encoding="utf-8"))

        self.assertIn("version", pyproject_data["project"]["dynamic"])
        self.assertEqual(
            "uiux_pro_max_mcp.__version__",
            pyproject_data["tool"]["setuptools"]["dynamic"]["version"]["attr"],
        )
        self.assertRegex(__version__, r"^\d+\.\d+\.\d+$")

    def test_readme_documents_release_cleanup_strategy_and_asset_sync_flow(self) -> None:
        readme_path = Path(__file__).resolve().parents[1] / "README.md"
        readme_text = readme_path.read_text(encoding="utf-8")

        self.assertIn("src/uiux_pro_max_mcp.egg-info", readme_text)
        self.assertIn("python -m build", readme_text)
        self.assertIn("python -m twine check dist/*", readme_text)
        self.assertIn("SKILL/cli/assets", readme_text)
        self.assertIn("python scripts/sync_cli_skill_assets.py --dry-run", readme_text)
        self.assertIn("html-tailwind", readme_text)
        self.assertIn("threejs", readme_text)
        self.assertIn("react-native", readme_text)
        self.assertIn("uiux://skill-quick-reference", readme_text)


if __name__ == "__main__":
    unittest.main()
