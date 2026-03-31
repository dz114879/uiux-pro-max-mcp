import unittest

from uiux_pro_max_mcp.catalog import (
    AVAILABLE_STACKS,
    CATALOG_MANIFEST_FILE,
    DOMAIN_CONFIG,
    iter_stack_specs,
    iter_template_specs,
)
from uiux_pro_max_mcp.config import DATA_DIR


class PackageDataTests(unittest.TestCase):
    def test_required_catalog_and_csv_assets_exist_in_package_data_directory(self) -> None:
        required_files = [
            CATALOG_MANIFEST_FILE,
            DATA_DIR / "ui-reasoning.csv",
            *(DATA_DIR / config["file"] for config in DOMAIN_CONFIG.values()),
            *(DATA_DIR / spec["file"] for spec in iter_stack_specs()),
            *((DATA_DIR.parent / "templates") / spec["file"] for spec in iter_template_specs()),
        ]

        missing_files = [str(path) for path in required_files if not path.exists()]
        self.assertEqual([], missing_files)

    def test_stack_directory_matches_catalog(self) -> None:
        actual_stack_files = sorted(path.stem for path in (DATA_DIR / "stacks").glob("*.csv"))
        self.assertEqual(sorted(AVAILABLE_STACKS), actual_stack_files)


if __name__ == "__main__":
    unittest.main()
