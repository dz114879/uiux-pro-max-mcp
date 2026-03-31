import shutil
import subprocess
import sys
import tarfile
import tempfile
import unittest
import zipfile
from pathlib import Path

from uiux_pro_max_mcp.catalog import AVAILABLE_STACKS, iter_template_specs

PROJECT_ROOT = Path(__file__).resolve().parents[1]
EXPECTED_PACKAGE_DATA_SUFFIXES = (
    "uiux_pro_max_mcp/data/catalog-manifest.json",
    *(f"uiux_pro_max_mcp/data/stacks/{stack}.csv" for stack in AVAILABLE_STACKS),
    *(f"uiux_pro_max_mcp/templates/{spec['file']}" for spec in iter_template_specs()),
)


class BuildArtifactPackageDataTests(unittest.TestCase):
    maxDiff = None

    def test_python_build_outputs_wheel_and_sdist_with_manifest_and_all_stack_csvs(self) -> None:
        self.assertTrue({"angular", "laravel", "threejs"}.issubset(set(AVAILABLE_STACKS)))
        self.assertGreaterEqual(len(tuple(iter_template_specs())), 3)

        with tempfile.TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)
            copied_project_root = temp_path / "project"
            dist_dir = temp_path / "dist"
            self._copy_project_tree(copied_project_root)

            result = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "build",
                    "--wheel",
                    "--sdist",
                    "--no-isolation",
                    "--outdir",
                    str(dist_dir),
                ],
                cwd=copied_project_root,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(0, result.returncode, self._format_build_failure(result))

            wheel_path = self._single_artifact(dist_dir, "*.whl")
            sdist_path = self._single_artifact(dist_dir, "*.tar.gz")

            self._assert_archive_contains_required_package_data("wheel", self._wheel_members(wheel_path))
            self._assert_archive_contains_required_package_data("sdist", self._sdist_members(sdist_path))

    def _copy_project_tree(self, destination: Path) -> None:
        shutil.copytree(
            PROJECT_ROOT,
            destination,
            ignore=shutil.ignore_patterns(
                "__pycache__",
                "*.pyc",
                ".pytest_cache",
                ".mypy_cache",
                ".tox",
                ".venv",
                "build",
                "dist",
                "*.egg-info",
            ),
        )

    def _single_artifact(self, dist_dir: Path, pattern: str) -> Path:
        matches = sorted(dist_dir.glob(pattern))
        self.assertEqual(1, len(matches), f"Expected exactly one artifact matching {pattern!r}, found: {matches}")
        return matches[0]

    def _wheel_members(self, wheel_path: Path) -> tuple[str, ...]:
        with zipfile.ZipFile(wheel_path) as wheel_archive:
            return tuple(self._normalize_member_name(name) for name in wheel_archive.namelist())

    def _sdist_members(self, sdist_path: Path) -> tuple[str, ...]:
        with tarfile.open(sdist_path, "r:gz") as sdist_archive:
            return tuple(self._normalize_member_name(member.name) for member in sdist_archive.getmembers())

    def _assert_archive_contains_required_package_data(self, archive_name: str, members: tuple[str, ...]) -> None:
        missing_suffixes = sorted(
            suffix
            for suffix in EXPECTED_PACKAGE_DATA_SUFFIXES
            if not any(member.endswith(suffix) for member in members)
        )
        self.assertEqual([], missing_suffixes, f"Missing package data in {archive_name}: {missing_suffixes}")

    def _normalize_member_name(self, member_name: str) -> str:
        return member_name.replace("\\", "/")

    def _format_build_failure(self, result: subprocess.CompletedProcess[str]) -> str:
        stdout = result.stdout.strip() or "<empty>"
        stderr = result.stderr.strip() or "<empty>"
        return f"python -m build failed with exit code {result.returncode}\nSTDOUT:\n{stdout}\nSTDERR:\n{stderr}"


if __name__ == "__main__":
    unittest.main()
