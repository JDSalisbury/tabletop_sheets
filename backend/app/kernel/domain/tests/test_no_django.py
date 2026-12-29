import ast
import unittest
from pathlib import Path

APP = Path(__file__).resolve().parents[3]  # backend/app
BANNED = {"django", "rest_framework"}


def banned_imports(path):
    for node in ast.walk(ast.parse(path.read_text(), str(path))):
        if isinstance(node, ast.Import):
            names = [a.name for a in node.names]
        elif isinstance(node, ast.ImportFrom) and node.level == 0:
            names = [node.module or ""]
        else:
            continue
        yield from (n for n in names if n.split(".")[0] in BANNED)


class NoDjangoInDomainTest(unittest.TestCase):
    def test_domain_is_pure_python(self):
        files = [*APP.glob("kernel/domain/**/*.py"), *APP.glob("games/*/domain/**/*.py")]
        self.assertTrue(files)
        bad = {str(f.relative_to(APP)): list(banned_imports(f)) for f in files}
        self.assertEqual({k: v for k, v in bad.items() if v}, {})
