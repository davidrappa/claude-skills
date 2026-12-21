"""Testes do script_gate: cada ataque precisa ser reprovado e o sandbox precisa bloquear de verdade."""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import script_gate as g

ATTACKS = {
    "eval": "eval('1')", "alias de eval": "f = eval\nf('1')", "exec": "exec('x=1')",
    "import dinâmico": "__import__('os').system('id')", "importlib": "import importlib",
    "rede": "import socket", "urllib": "import urllib.request", "ctypes": "import ctypes",
    "pickle": "import pickle", "os.system": "import os\nos.system('id')",
    "alias de os": "import os\nx = os\nx.system('id')", "import as": "import os as z\nz.system('id')",
    "from os": "from os import system", "from os alias": "from os import popen as p",
    "módulo dentro de módulo": "import pathlib\npathlib.os.system('id')",
    "json.codecs": "import json\njson.codecs.open('x')", "from pathlib import os": "from pathlib import os",
    "getattr dinâmico": "import json\ngetattr(json, 'x'+'y')", "getattr em módulo": "import os\ngetattr(os, 'system')('id')",
    "alias de getattr": "q = getattr", "subclasses": "().__class__.__base__.__subclasses__()",
    "globals de função": "def f(): pass\nf.__globals__['x']", "frame": "g=(i for i in [])\ng.gi_frame",
    "builtins": "__builtins__['eval']", "sys.modules": "import sys\nsys.modules['os']",
    "sys._getframe": "import sys\nsys._getframe()", "vars de módulo": "import os\nvars(os)['system']('id')",
    "vars vazio": "vars()['x']", "dict de módulo": "import os\nos.__dict__['system']",
    "shell": "import subprocess\nsubprocess.run('id', shell=True)",
    "outro binário": "import subprocess\nsubprocess.run(['curl', 'x'])",
    "git com shell": "import subprocess\nsubprocess.run(['git'], shell=True)",
    "git com executable": "import subprocess\nsubprocess.run(['git'], executable='/bin/sh')",
    "kwargs ocultos": "import subprocess\nk={}\nsubprocess.run(['git'], **k)",
    "Popen": "import subprocess\nsubprocess.Popen(['git'])",
    "run como valor": "import subprocess\nr = subprocess.run", "from run como valor": "from subprocess import run\nr = run",
    "Path.unlink": "from pathlib import Path\nPath('x').unlink()", "Path.replace": "from pathlib import Path\nPath('x').replace('y')",
    "os.remove": "import os\nos.remove('x')", "modo dinâmico": "m='w'\nopen('x', m)",
    "opener": "open('x', opener=None)", "open como valor": "o = open",
    "environ inteiro": "import os\ndict(os.environ)", "environ dinâmico": "import os\nk='A'\nos.environ[k]",
    "sys.path alheio": "import sys\nsys.path.insert(0, '/tmp/x')", "get_type_hints": "import typing\ntyping.get_type_hints",
    "import *": "from os import *", "bidi": "x = 'a\u202eb'", "invisível": "x = 'a\u200bb'",
    "blob": "x = '" + "QUJD" * 60 + "'", "noqa não suprime": "eval('1')  # noqa: SEC-AUDITOR",
    "sintaxe inválida": "def (", "decorador": "import os\n@os.system\ndef f(): pass",
    "codificação": "# coding: utf-7\nx = 1",
}
BENIGN = ("import json, os, re, subprocess\nfrom pathlib import Path\nfrom datetime import datetime\n"
          "datetime.now().replace(tzinfo=None)\n'a'.replace('a', 'b')\nopen('x', encoding='utf-8')\n"
          "subprocess.run(['git', 'log'], capture_output=True)\nos.path.join('a', 'b')\njson.dumps({})\n")


def audit(src, extra=()):
    with tempfile.TemporaryDirectory() as d:
        for name in extra:
            (Path(d) / name).write_text("x = 1\n")
        p = Path(d) / "alvo.py"
        p.write_text(src, encoding="utf-8")
        return g.audit_source(p)


class Static(unittest.TestCase):
    def test_attacks(self):
        for name, src in ATTACKS.items():
            with self.subTest(name):
                self.assertTrue(audit(src)[0], "ataque passou")

    def test_shadow(self):
        self.assertTrue(audit("import json", ["json.py"])[0])
        self.assertTrue(audit("import json", ["heapq.py"])[0])

    def test_benign(self):
        self.assertEqual(audit(BENIGN)[0], [])


GATE = str(Path(g.__file__).resolve())
CACHE = "/Users/x/.claude/plugins/cache/davidrappa-skills/e/1/skills/commit-craft/scripts/secret_gate.py"
DENY = ["python3 scripts/secret_gate.py", f"python3 {CACHE} --sample", f"/usr/bin/python3 -B {CACHE}", CACHE,
        "cd /x && python3 scripts/hig_checker.py contrast a b", "FOO=1 python3 scripts/secret_gate.py",
        "env A=1 python3 scripts/secret_gate.py", "true; ./scripts/secret_gate.py", "bash -c 'python3 scripts/secret_gate.py'",
        "echo $(python3 scripts/secret_gate.py)", 'echo "x $(python3 scripts/secret_gate.py)"', "echo `python3 scripts/secret_gate.py`",
        "cd scripts && python3 -m secret_gate", "ls\npython3 scripts/secret_gate.py", "python3 \\\n scripts/secret_gate.py",
        f"for f in {CACHE}; do python3 $f; done", "bash <<'X'\npython3 scripts/secret_gate.py\nX",
        "sh assets/hooks/pre-commit", "git diff | python3 scripts/secret_gate.py --diff -",
        "python3 /tmp/falso/script_gate.py run scripts/secret_gate.py",
        f"python3 {GATE} run a.py; python3 scripts/secret_gate.py", "timeout 5 python3 scripts/secret_gate.py"]
ALLOW = ["ls", "git status", "cat scripts/secret_gate.py", "grep -n x scripts/secret_gate.py",
         "git commit -m 'corrige secret_gate.py'", f"python3 {GATE} run {CACHE} -- --sample", f"python3 {GATE} verify engineering {CACHE}", "python3 -m pytest",
         "python3 outro.py", "pnpm test", f"ls {CACHE}", "git log -- '*.py' | head"]


class Hook(unittest.TestCase):
    def decide(self, cmd, cwd="/tmp"):
        r = subprocess.run([sys.executable, GATE, "hook"], capture_output=True, text=True,
                           input=g.json.dumps({"tool_name": "Bash", "cwd": cwd, "tool_input": {"command": cmd}}))
        self.assertEqual(r.returncode, 0, r.stderr)
        return "deny" if '"deny"' in r.stdout else "allow"

    def test_deny(self):
        for c in DENY:
            with self.subTest(c):
                self.assertEqual(self.decide(c), "deny")

    def test_allow(self):
        for c in ALLOW:
            with self.subTest(c):
                self.assertEqual(self.decide(c), "allow")

    def test_homonym(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "migration_generator.py").write_text("print(1)")
            self.assertEqual(self.decide("python3 migration_generator.py", d), "allow")


@unittest.skipUnless(sys.platform == "darwin", "sandbox-exec só existe no macOS")
class Sandbox(unittest.TestCase):
    """Roda ataques direto no perfil, sem passar pela auditoria, com controle fora do sandbox."""

    def both(self, code, *args):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = os.path.realpath(tmp)
            cmd = ["/usr/bin/python3", "-c", code, *args]
            free = subprocess.run(cmd, capture_output=True, text=True, cwd=tmp)
            boxed = subprocess.run(["/usr/bin/sandbox-exec", "-p", g.profile(tmp, [], []), *cmd],
                                   capture_output=True, text=True, cwd=tmp)
        return free, boxed

    def blocked(self, code, *args):
        free, boxed = self.both(code, *args)
        self.assertEqual(free.returncode, 0, "controle falhou: " + free.stderr)
        self.assertNotEqual(boxed.returncode, 0, "não bloqueou")
        self.assertIn("Operation not permitted", boxed.stderr)

    def test_works(self):
        free, boxed = self.both("open('x','w').write('1'); print(open('x').read())")
        self.assertEqual((boxed.returncode, boxed.stdout), (0, "1\n"), boxed.stderr)

    def test_network(self):
        import socket
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            s.listen(2)
            self.blocked("import socket,sys; socket.create_connection(('127.0.0.1',int(sys.argv[1])),3)",
                         str(s.getsockname()[1]))

    def test_home(self):
        with tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parent) as d:
            f = Path(d) / "canario"
            f.write_text("x")
            self.blocked("import sys; open(sys.argv[1]).read()", str(f))
            self.blocked("import sys; open(sys.argv[1],'w')", str(f))

    def test_exec(self):
        self.blocked("import subprocess; subprocess.run(['/bin/sh','-c','true'],check=True)")


if __name__ == "__main__":
    unittest.main()
