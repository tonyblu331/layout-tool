import importlib.util
import unittest

READY = all(
    importlib.util.find_spec(p) for p in ("pydantic_monty", "mcp", "jsonschema")
)


@unittest.skipUnless(READY, "Install code extra")
class CodeTests(unittest.TestCase):
    def setUp(self):
        from layout_tool.code_mode import CodeMode

        self.server = CodeMode()

    def run_code(self, code):
        return self.server.dispatch("layout_execute", dict(code=code))

    def test_visible_review(self):
        r = self.run_code("call('skin',{'joints':['j'], 'weights':[{}]})\n42")
        self.assertEqual(r, {"calls": 1, "issues": ["skin.review"], "result": 42})

    def test_limits(self):
        from pydantic_monty import MontyError

        for expr in [
            "call('invalid',{})",
            "call('clip',{})",
            "open('README.md').read()",
            "'a'*17000",
            "[call('skin',{'joints':['j'],'weights':[{}]}) for i in range(13)]",
        ]:
            with self.subTest(expr=expr), self.assertRaises((ValueError, MontyError)):
                self.run_code(expr)

    def test_discovery(self):
        def query(name):
            return self.server.dispatch("layout_search", {"query": name})

        self.assertEqual(len(query("")["operations"]), 7)
        self.assertIn("rig_id", query("clip")["input"]["properties"])
