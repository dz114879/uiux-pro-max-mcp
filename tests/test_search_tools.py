import unittest

from uiux_pro_max_mcp.catalog import AVAILABLE_STACKS, DOMAIN_CONFIG
from uiux_pro_max_mcp.services import DesignSystemService, MetadataService, SearchService


STACK_QUERY_FIXTURES = {
    "angular": "standalone components",
    "html-tailwind": "animate pulse transition",
    "laravel": "blade components",
    "react": "useState local state",
    "react-native": "StyleSheet inline styles",
    "swiftui": "@State local state",
    "threejs": "CDN version lock",
}


class SearchToolContractTests(unittest.TestCase):
    def setUp(self) -> None:
        self.search_service = SearchService()
        self.design_system_service = DesignSystemService()
        self.metadata_service = MetadataService(
            search_service=self.search_service,
            design_system_service=self.design_system_service,
        )

    def test_search_uiux_knowledge_returns_structured_payload(self) -> None:
        response = self.search_service.search_knowledge(
            query="fintech dark dashboard",
            domain="style",
            max_results=3,
        )

        self.assertTrue(response["ok"], response)
        payload = response["data"]
        self.assertEqual("knowledge_search", payload["kind"])
        self.assertEqual("style", payload["domain"])
        self.assertEqual("style", payload["requested_domain"])
        self.assertLessEqual(payload["count"], 3)
        self.assertIsInstance(payload["results"], list)
        self.assertTrue(payload["source"]["file"].endswith(".csv"))
        self.assertIn("cache_hit", payload["diagnostics"])

    def test_search_stack_guidelines_returns_payload_for_multiple_stacks(self) -> None:
        for stack, query in STACK_QUERY_FIXTURES.items():
            with self.subTest(stack=stack):
                response = self.search_service.search_stack_guidelines(
                    query=query,
                    stack=stack,
                    max_results=2,
                )

                self.assertTrue(response["ok"], response)
                payload = response["data"]
                self.assertEqual("stack_guideline_search", payload["kind"])
                self.assertEqual("stack", payload["domain"])
                self.assertEqual(stack, payload["stack"])
                self.assertGreaterEqual(payload["count"], 1)
                self.assertLessEqual(payload["count"], 2)
                self.assertTrue(payload["source"]["file"].endswith(f"{stack}.csv"))
                self.assertIn("query_duration_ms", payload["diagnostics"])

    def test_search_uiux_knowledge_rejects_unsupported_domain(self) -> None:
        response = self.search_service.search_knowledge(query="test query", domain="unknown-domain")

        self.assertFalse(response["ok"], response)
        self.assertEqual("unsupported_domain", response["error"]["code"])
        self.assertIn("available_domains", response["error"]["details"])

    def test_search_service_can_preload_and_report_cache_stats(self) -> None:
        preload_response = self.search_service.preload_indexes(include_stacks=True, force_reload=True)
        self.assertTrue(preload_response["ok"], preload_response)
        preload_payload = preload_response["data"]
        self.assertEqual("success", preload_payload["status"])
        self.assertEqual(0, preload_payload["failed_count"])
        self.assertEqual(len(DOMAIN_CONFIG) + len(AVAILABLE_STACKS), preload_payload["preloaded_count"])

        cache_response = self.search_service.get_cache_stats()
        self.assertTrue(cache_response["ok"], cache_response)
        cache_payload = cache_response["data"]
        self.assertGreater(cache_payload["entry_count"], 0)
        self.assertGreaterEqual(cache_payload["preload_runs"], 1)
        self.assertTrue(any(index["path"].endswith("styles.csv") for index in cache_payload["indexes"]))
        self.assertTrue(any(index["path"].endswith("html-tailwind.csv") for index in cache_payload["indexes"]))

    def test_get_uiux_metadata_returns_supported_capabilities(self) -> None:
        response = self.metadata_service.get_metadata()

        self.assertTrue(response["ok"], response)
        payload = response["data"]
        self.assertIn("style", payload["domains"])
        self.assertEqual(list(AVAILABLE_STACKS), payload["stacks"])
        self.assertIn("structured", payload["output_formats"])
        self.assertTrue(payload["domain_files"]["style"]["exists"])
        self.assertGreater(payload["domain_files"]["style"]["row_count"], 0)
        self.assertTrue(payload["stack_files"]["html-tailwind"]["exists"])
        self.assertTrue(payload["stack_files"]["threejs"]["exists"])
        self.assertGreater(payload["stack_files"]["react-native"]["row_count"], 0)
        self.assertEqual(len(AVAILABLE_STACKS), payload["catalog"]["stack_count"])
        self.assertIn("SKILL/cli/assets", payload["catalog"]["source_of_truth"])
        self.assertGreater(payload["catalog"]["template_count"], 0)
        self.assertTrue(payload["template_files"]["base/quick-reference.md"]["exists"])
        self.assertTrue(any(resource["uri"] == "uiux://quick-reference" for resource in payload["resources"]))
        self.assertTrue(any(resource["uri"] == "uiux://skill-quick-reference" for resource in payload["resources"]))
        self.assertTrue(any(tool["name"] == "refresh_uiux_cache" for tool in payload["tools"]))

    def test_get_uiux_diagnostics_and_refresh_runtime_include_cache_and_resources(self) -> None:
        diagnostics_response = self.metadata_service.get_diagnostics()
        self.assertTrue(diagnostics_response["ok"], diagnostics_response)
        diagnostics_payload = diagnostics_response["data"]
        self.assertIn("search_cache", diagnostics_payload)
        self.assertIn("design_system_runtime", diagnostics_payload)
        self.assertTrue(any(resource["uri"] == "uiux://diagnostics" for resource in diagnostics_payload["resources"]))

        refresh_response = self.metadata_service.refresh_runtime(force_reload=True, include_stacks=False)
        self.assertTrue(refresh_response["ok"], refresh_response)
        refresh_payload = refresh_response["data"]
        self.assertEqual("success", refresh_payload["status"])
        self.assertFalse(refresh_payload["include_stacks"])
        self.assertEqual("success", refresh_payload["search"]["status"])
        self.assertEqual("success", refresh_payload["design_system"]["status"])

        quick_reference = self.metadata_service.render_quick_reference_markdown()
        diagnostics_markdown = self.metadata_service.render_diagnostics_markdown()
        self.assertIn("search_uiux_knowledge", quick_reference)
        self.assertIn("html-tailwind", quick_reference)
        self.assertIn("react-native", quick_reference)
        self.assertIn("threejs", quick_reference)
        self.assertIn("uiux://skill-quick-reference", quick_reference)
        self.assertIn("UI UX Pro Max Diagnostics", diagnostics_markdown)


if __name__ == "__main__":
    unittest.main()
