import csv
import unittest

from uiux_pro_max_mcp.catalog import (
    AVAILABLE_STACKS,
    CATALOG_MANIFEST_FILE,
    STACK_COMMON_CONFIG,
    iter_domain_specs,
    iter_stack_specs,
    iter_template_specs,
    load_catalog_manifest,
)
from uiux_pro_max_mcp.config import DATA_DIR


class CatalogTests(unittest.TestCase):
    def test_catalog_manifest_matches_runtime_stack_directory(self) -> None:
        manifest = load_catalog_manifest()
        self.assertTrue(CATALOG_MANIFEST_FILE.exists())
        manifest_slugs = [entry["slug"] for entry in manifest["stacks"]]
        actual_stack_files = sorted(path.name for path in (DATA_DIR / "stacks").glob("*.csv"))
        expected_stack_files = sorted(f"{slug}.csv" for slug in AVAILABLE_STACKS)

        self.assertEqual(list(AVAILABLE_STACKS), manifest_slugs)
        self.assertEqual(expected_stack_files, actual_stack_files)
        self.assertTrue({"angular", "laravel", "threejs"}.issubset(set(manifest_slugs)))
        self.assertEqual(len(AVAILABLE_STACKS), manifest["validation"]["stack_count"])
        self.assertEqual("SKILL/cli/assets", manifest["source_of_truth"]["skill_root"])

    def test_stack_files_share_expected_columns(self) -> None:
        expected_headers = ["No", *STACK_COMMON_CONFIG["output_cols"]]
        for spec in iter_stack_specs():
            with self.subTest(stack=spec["slug"]):
                with open(DATA_DIR / spec["file"], "r", encoding="utf-8", newline="") as file_handle:
                    reader = csv.DictReader(file_handle)
                    self.assertEqual(expected_headers, reader.fieldnames)

    def test_domain_files_cover_required_columns(self) -> None:
        for spec in iter_domain_specs():
            with self.subTest(domain=spec["slug"]):
                with open(DATA_DIR / spec["file"], "r", encoding="utf-8", newline="") as file_handle:
                    reader = csv.DictReader(file_handle)
                    headers = set(reader.fieldnames or [])
                for column in spec["required_columns"]:
                    self.assertIn(column, headers)

    def test_template_manifest_and_package_directory_match(self) -> None:
        manifest = load_catalog_manifest()
        manifest_template_files = sorted(entry["file"] for entry in manifest.get("templates", []))
        actual_template_files = sorted(
            path.relative_to(DATA_DIR.parent / "templates").as_posix()
            for path in (DATA_DIR.parent / "templates").rglob("*")
            if path.is_file()
        )
        self.assertEqual(sorted(spec["file"] for spec in iter_template_specs()), manifest_template_files)
        self.assertEqual(manifest_template_files, actual_template_files)


if __name__ == "__main__":
    unittest.main()
