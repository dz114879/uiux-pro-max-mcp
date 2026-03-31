import importlib.util
import json
import os
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

MCP_AVAILABLE = importlib.util.find_spec("mcp") is not None


@unittest.skipUnless(MCP_AVAILABLE, "The optional 'mcp' dependency is required for stdio smoke tests.")
class ServerSmokeTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        self.temp_dir = TemporaryDirectory()
        self.addAsyncCleanup(self._cleanup_temp_dir)
        self.workspace_root = Path(self.temp_dir.name)

    async def _cleanup_temp_dir(self) -> None:
        self.temp_dir.cleanup()

    async def test_stdio_server_registers_expected_tools_resources_and_runtime_flow(self) -> None:
        from uiux_pro_max_mcp.catalog import AVAILABLE_STACKS, DOMAIN_CONFIG, iter_template_specs

        from mcp import ClientSession, StdioServerParameters
        from mcp.client.stdio import stdio_client

        env = os.environ.copy()
        env["UIUX_PRO_MAX_MCP_WORKSPACE_ROOT"] = str(self.workspace_root)

        params = StdioServerParameters(
            command=sys.executable,
            args=["-m", "uiux_pro_max_mcp.server"],
            env=env,
        )

        async with stdio_client(params) as (read_stream, write_stream):
            async with ClientSession(read_stream, write_stream) as session:
                await session.initialize()

                tools = await session.list_tools()
                tool_names = {tool.name for tool in tools.tools}
                self.assertSetEqual(
                    tool_names,
                    {
                        "generate_design_system",
                        "get_uiux_diagnostics",
                        "get_uiux_metadata",
                        "refresh_uiux_cache",
                        "search_stack_guidelines",
                        "search_uiux_knowledge",
                        "write_design_system_files",
                    },
                )

                tool_schemas = {tool.name: self._extract_output_schema(tool) for tool in tools.tools}
                expected_output_fields = {
                    "search_uiux_knowledge": {
                        "kind",
                        "query",
                        "requested_domain",
                        "domain",
                        "max_results",
                        "count",
                        "results",
                        "source",
                        "diagnostics",
                    },
                    "search_stack_guidelines": {"kind", "domain", "stack", "query", "max_results", "count", "results", "source", "diagnostics"},
                    "generate_design_system": {
                        "project_name",
                        "category",
                        "pattern",
                        "style",
                        "colors",
                        "typography",
                        "key_effects",
                        "anti_patterns",
                        "decision_rules",
                        "severity",
                        "query",
                        "output_format",
                        "rendered",
                        "diagnostics",
                    },
                    "write_design_system_files": {"status", "design_system_dir", "created_files", "overwritten_files", "created_directories", "page", "overwrite", "output_dir", "workspace_root", "design_system"},
                    "get_uiux_metadata": {"package_version", "server_name", "package_root", "data_dir", "workspace_root", "domains", "stacks", "output_formats", "tools", "resources", "domain_files", "stack_files", "template_files", "reasoning_file", "catalog"},
                    "get_uiux_diagnostics": {"package_version", "server_name", "workspace_root", "python_version", "platform", "startup", "last_refresh", "search_cache", "design_system_runtime", "resources", "tools", "environment"},
                    "refresh_uiux_cache": {"status", "force_reload", "include_stacks", "refreshed_at", "search", "design_system"},
                }
                for tool_name, expected_fields in expected_output_fields.items():
                    self._assert_output_schema(tool_schemas[tool_name], expected_fields, tool_name=tool_name)

                resources = await session.list_resources()
                resource_uris = {str(resource.uri) for resource in resources.resources}
                expected_resource_uris = {"uiux://quick-reference", "uiux://diagnostics"}
                expected_resource_uris.update(spec["resource_uri"] for spec in iter_template_specs() if spec.get("resource_uri"))
                self.assertSetEqual(
                    resource_uris,
                    expected_resource_uris,
                )

                quick_reference = await session.read_resource("uiux://quick-reference")
                quick_reference_text = self._extract_resource_text(quick_reference)
                self.assertIn("search_uiux_knowledge", quick_reference_text)
                self.assertIn("refresh_uiux_cache", quick_reference_text)
                self.assertIn("html-tailwind", quick_reference_text)
                self.assertIn("threejs", quick_reference_text)

                metadata_result = await session.call_tool("get_uiux_metadata")
                metadata_payload = self._extract_payload(metadata_result)
                self.assertEqual(len(AVAILABLE_STACKS), len(metadata_payload["stacks"]))
                self.assertIn("html-tailwind", metadata_payload["stacks"])
                self.assertIn("threejs", metadata_payload["stacks"])
                self.assertIn("react-native", metadata_payload["stacks"])
                self.assertTrue(metadata_payload["stack_files"]["html-tailwind"]["exists"])
                self.assertTrue(metadata_payload["template_files"]["base/quick-reference.md"]["exists"])
                self.assertIn("SKILL/cli/assets", metadata_payload["catalog"]["source_of_truth"])

                search_result = await session.call_tool(
                    "search_uiux_knowledge",
                    arguments={"query": "fintech dark dashboard"},
                )
                search_payload = self._extract_payload(search_result)
                self.assertIn("domain", search_payload)
                self.assertGreaterEqual(search_payload["count"], 1)
                self.assertIn("diagnostics", search_payload)

                stack_result = await session.call_tool(
                    "search_stack_guidelines",
                    arguments={"query": "animate pulse transition", "stack": "html-tailwind", "max_results": 2},
                )
                stack_payload = self._extract_payload(stack_result)
                self.assertEqual("html-tailwind", stack_payload["stack"])
                self.assertGreaterEqual(stack_payload["count"], 1)
                self.assertTrue(stack_payload["source"]["file"].endswith("html-tailwind.csv"))

                diagnostics_result = await session.call_tool("get_uiux_diagnostics")
                diagnostics_payload = self._extract_payload(diagnostics_result)
                self.assertIn("search_cache", diagnostics_payload)
                self.assertIn("design_system_runtime", diagnostics_payload)

                refresh_result = await session.call_tool(
                    "refresh_uiux_cache",
                    arguments={"force_reload": True, "include_stacks": True},
                )
                refresh_payload = self._extract_payload(refresh_result)
                self.assertEqual("success", refresh_payload["status"])
                self.assertEqual("success", refresh_payload["search"]["status"])
                self.assertGreaterEqual(
                    refresh_payload["search"]["preloaded_count"],
                    len(DOMAIN_CONFIG) + len(AVAILABLE_STACKS),
                )

                write_result = await session.call_tool(
                    "write_design_system_files",
                    arguments={
                        "query": "fintech dark dashboard",
                        "project_name": "Smoke App",
                        "page": "Home",
                        "overwrite": False,
                    },
                )
                write_payload = self._extract_payload(write_result)
                self.assertEqual("success", write_payload["status"])
                self.assertEqual(
                    "design-system/smoke-app/MASTER.md",
                    write_payload["created_files"][0],
                )
                self.assertTrue(
                    (self.workspace_root / "design-system" / "smoke-app" / "MASTER.md").exists()
                )

                diagnostics_resource = await session.read_resource("uiux://diagnostics")
                diagnostics_text = self._extract_resource_text(diagnostics_resource)
                self.assertIn("UI UX Pro Max Diagnostics", diagnostics_text)
                self.assertIn("Search Cache", diagnostics_text)

                skill_quick_reference_resource = await session.read_resource("uiux://skill-quick-reference")
                skill_quick_reference_text = self._extract_resource_text(skill_quick_reference_resource)
                self.assertIn("## When to Apply", skill_quick_reference_text)
                self.assertIn("Must Use", skill_quick_reference_text)

    def _extract_payload(self, tool_result):
        structured = getattr(tool_result, "structuredContent", None)
        if structured is None:
            structured = getattr(tool_result, "structured_content", None)
        if structured is not None:
            return structured

        content = getattr(tool_result, "content", None)
        if isinstance(content, list) and content:
            first_item = content[0]
            text = getattr(first_item, "text", None)
            if text:
                return json.loads(text)

        self.fail(f"Unexpected tool result shape: {tool_result!r}")

    def _extract_output_schema(self, tool) -> dict:
        schema = getattr(tool, "outputSchema", None)
        if schema is None:
            schema = getattr(tool, "output_schema", None)
        self.assertIsInstance(schema, dict, f"Tool {getattr(tool, 'name', '<unknown>')} did not expose an output schema.")
        return schema

    def _assert_output_schema(self, schema: dict, expected_fields: set[str], *, tool_name: str) -> None:
        self.assertEqual("object", schema.get("type"), f"Tool {tool_name} should expose an object output schema.")
        properties = schema.get("properties")
        self.assertIsInstance(properties, dict, f"Tool {tool_name} output schema should define named properties.")
        self.assertTrue(
            expected_fields.issubset(properties.keys()),
            f"Tool {tool_name} output schema is missing expected fields: {sorted(expected_fields - set(properties.keys()))}",
        )
        self.assertNotEqual(True, schema.get("additionalProperties"), f"Tool {tool_name} output schema is still a generic object.")

    def _extract_resource_text(self, resource_result) -> str:
        contents = getattr(resource_result, "contents", None)
        if isinstance(contents, list) and contents:
            first_item = contents[0]
            text = getattr(first_item, "text", None)
            if text is not None:
                return text
        self.fail(f"Unexpected resource result shape: {resource_result!r}")


if __name__ == "__main__":
    unittest.main()
