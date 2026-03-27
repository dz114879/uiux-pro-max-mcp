import unittest

from uiux_pro_max_mcp.services import DesignSystemService


class DesignSystemToolContractTests(unittest.TestCase):
    def setUp(self) -> None:
        self.service = DesignSystemService()

    def test_generate_design_system_returns_structured_payload_by_default(self) -> None:
        response = self.service.generate(query="fintech dark dashboard", project_name="AI Search")

        self.assertTrue(response["ok"], response)
        payload = response["data"]
        self.assertEqual("structured", payload["output_format"])
        self.assertEqual("AI Search", payload["project_name"])
        self.assertIsNone(payload["rendered"])
        self.assertIn("pattern", payload)
        self.assertIn("style", payload)
        self.assertIn("colors", payload)
        self.assertIn("typography", payload)
        self.assertIn("severity", payload)

    def test_generate_design_system_can_render_markdown(self) -> None:
        response = self.service.generate(
            query="fintech dark dashboard",
            project_name="AI Search",
            output_format="markdown",
        )

        self.assertTrue(response["ok"], response)
        payload = response["data"]
        self.assertEqual("markdown", payload["output_format"])
        self.assertIsInstance(payload["rendered"], str)
        self.assertIn("## Design System: AI Search", payload["rendered"])
        self.assertIn("### Pattern", payload["rendered"])

    def test_generate_design_system_can_render_ascii(self) -> None:
        response = self.service.generate(
            query="fintech dark dashboard",
            project_name="AI Search",
            output_format="ascii",
        )

        self.assertTrue(response["ok"], response)
        payload = response["data"]
        self.assertEqual("ascii", payload["output_format"])
        self.assertIsInstance(payload["rendered"], str)
        self.assertIn("DESIGN SYSTEM", payload["rendered"].upper())
        self.assertIn("AI Search", payload["rendered"])

    def test_generate_design_system_rejects_unsupported_output_format(self) -> None:
        response = self.service.generate(
            query="fintech dark dashboard",
            project_name="AI Search",
            output_format="html",
        )

        self.assertFalse(response["ok"], response)
        self.assertEqual("unsupported_output_format", response["error"]["code"])
        self.assertIn("supported_output_formats", response["error"]["details"])


if __name__ == "__main__":
    unittest.main()
