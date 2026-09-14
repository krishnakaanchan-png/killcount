import asyncio
import json
import sys
import tempfile
import unittest

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from testguard.mcp_server import create_server
from testguard.store import Store


class MCPTests(unittest.TestCase):
    def test_stdio_protocol_initializes_and_freezes_a_case(self):
        async def exchange(directory):
            parameters = StdioServerParameters(command=sys.executable, args=["-m", "testguard.mcp_server", "--store", directory])
            async with stdio_client(parameters) as (reader, writer):
                async with ClientSession(reader, writer) as session:
                    await session.initialize()
                    tools = await session.list_tools()
                    self.assertEqual(len(tools.tools), 5)
                    result = await session.call_tool("begin_evaluation", {"module": "example", "source": "def add(left, right):\n    return left + right\n", "budget": 2})
                    self.assertFalse(result.isError)
                    payload = result.structuredContent or json.loads(result.content[0].text)
                    self.assertIn("run_id", payload)
                    self.assertEqual(payload["budget"], 2)

        with tempfile.TemporaryDirectory() as directory:
            asyncio.run(exchange(directory))

    def test_only_feedback_tools_are_exposed(self):
        with tempfile.TemporaryDirectory() as directory:
            server = create_server(Store(directory))
            tools = asyncio.run(server.list_tools())
        names = {tool.name for tool in tools}
        self.assertEqual(names, {"begin_evaluation", "begin_project", "evaluate_tests", "investigate_survivor", "get_feedback"})
        self.assertFalse(any("final" in name or "approve" in name or "review" in name for name in names))
        self.assertTrue(all(tool.inputSchema["type"] == "object" for tool in tools))

    def test_path_escape_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            server = create_server(Store(directory))
            with self.assertRaisesRegex(Exception, "inside the workspace"):
                asyncio.run(server.call_tool("begin_project", {"project_path": "../outside.json"}))