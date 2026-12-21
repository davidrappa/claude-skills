#!/usr/bin/env python3
"""Auditor de scripts por lista de permissões: o que não está liberado aqui, reprova.

  script_gate.py audit [PASTA...]          analisa a AST; não executa nada do alvo
  script_gate.py lock                      grava o SHA-256 de todos os arquivos dos plugins
  script_gate.py verify PLUGIN PASTA       compara uma cópia instalada com o lock
  script_gate.py run [opções] SCRIPT ...   executa no sandbox do macOS, sem rede
  script_gate.py hook                      hook PreToolUse: barra os scripts fora do "run"

Saída: 0 aprovado, 1 reprovado, 2 erro de uso. Não há supressão por comentário.
"""
import argparse
import ast
import hashlib
import importlib
import importlib.util
import inspect
import json
import os
import re
import shlex
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LOCK = Path(__file__).resolve().parent / "script_gate.lock.json"
PLUGINS = ("engineering", "engineering-team", "product-team")

# None = qualquer atributo público que não seja outro módulo. Conjunto = só estes.
MODULES = {
    "__future__": None, "collections": None, "csv": None, "datetime": None,
    "enum": None, "fnmatch": None, "hashlib": None, "json": None, "math": None,
    "plistlib": None, "re": None, "shlex": None, "stat": None, "struct": None,
    "textwrap": None, "xml.etree.ElementTree": None,
    "argparse": {"ArgumentParser", "Namespace", "ArgumentTypeError", "ArgumentError",
                 "RawDescriptionHelpFormatter", "RawTextHelpFormatter",
                 "ArgumentDefaultsHelpFormatter", "SUPPRESS", "REMAINDER"},
    "dataclasses": {"dataclass", "field", "fields", "asdict", "astuple", "replace", "is_dataclass"},
    "typing": {"Any", "Callable", "Dict", "FrozenSet", "Iterable", "Iterator", "List",
               "NamedTuple", "Optional", "Pattern", "Sequence", "Set", "Tuple", "Union", "Literal"},
    "io": {"StringIO", "BytesIO"},
    "pathlib": {"Path", "PurePath", "PurePosixPath"},
    "urllib.parse": {"urlparse", "urlsplit", "parse_qs", "quote", "unquote"},
    "sys": {"argv", "exit", "stdin", "stdout", "stderr", "version_info", "platform", "path"},
    "os": {"path", "walk", "sep", "linesep", "getcwd", "listdir", "scandir", "environ",
           "makedirs", "mkdir", "access", "R_OK", "X_OK", "fspath", "stat", "lstat"},
    "subprocess": {"run", "SubprocessError", "CalledProcessError", "TimeoutExpired"},
    "tempfile": {"TemporaryDirectory", "mkdtemp", "gettempdir"},
    "shutil": {"rmtree"},
}
SUBMODULES = {"os.path", "urllib.parse", "xml.etree", "xml.etree.ElementTree"}
CAPABILITY = {"os.environ": "env", "os.makedirs": "write", "os.mkdir": "write",
              "subprocess.run": "subprocess", "tempfile.TemporaryDirectory": "temp",
              "tempfile.mkdtemp": "temp", "shutil.rmtree": "delete", "sys.path": "sys.path",
              "os.path.expanduser": "home"}
MODULE_NAMES = set(sys.builtin_module_names) | {m.split(".")[0] for m in MODULES} | {
    "socket", "ssl", "http", "urllib", "ctypes", "importlib", "builtins", "pickle", "codecs", "runpy"}
BANNED_NAMES = {"eval", "exec", "compile", "__import__", "globals", "locals",
                "setattr", "delattr", "breakpoint", "__builtins__", "__loader__", "__spec__"}
CALL_ONLY = {"open", "getattr", "vars"}
SYS_PATH_OK = "sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))"
OK_DUNDER = {"__name__", "__file__", "__doc__", "__init__"}
BANNED_ATTRS = {"gi_frame", "cr_frame", "ag_frame", "tb_frame", "f_globals", "f_builtins",
                "f_locals", "f_back", "gi_code", "cr_code",
                "unlink", "rmdir", "chmod", "lchmod", "symlink_to", "hardlink_to", "link_to",
                "rename", "touch"}
WRITE_ATTRS = {"write_text", "write_bytes", "mkdir"}
HOME_ATTRS = {"expanduser", "home"}
INVISIBLE = re.compile("[\u00ad\u200b-\u200f\u202a-\u202e\u2060-\u2069\ufeff\U000e0000-\U000e007f]")
BLOB = re.compile(r"[A-Za-z0-9+/=]{200,}|(?:[0-9a-fA-F]{2}){100,}")
CODE_EXT = {".py"}
DATA_EXT = {".md", ".json", ".txt", ".csv", ".sql", ".example"}
IGNORED_DIRS = {".in_use", ".git"}


def is_external(name, folder):
    if name in sys.builtin_module_names:
        return True
    try:
        spec = importlib.util.find_spec(name)
    except (ImportError, ValueError):
        return True
    return bool(spec and spec.origin and Path(spec.origin).resolve().parent != Path(folder).resolve())


class Gate(ast.NodeVisitor):
    def __init__(self, path, tree):
        self.siblings = {p.stem for p in path.parent.glob("*.py")}
        self.bad, self.caps = [], []
        # Um json.py ao lado do script seria importado no lugar do json da stdlib.
        for p in path.parent.iterdir():
            stem = p.name.split(".")[0]
            if (p.is_dir() or p.suffix in {".py", ".pyc", ".so"}) and stem.isidentifier() and is_external(stem, path.parent):
                self.bad.append((0, f"{p.name} encobre um módulo instalado"))
        self.mods, self.names = {}, {}      # alias -> módulo; nome importado -> "mod.nome"
        self.parent = {c: p for p in ast.walk(tree) for c in ast.iter_child_nodes(p)}
        # Imports primeiro: um uso pode vir antes do import no texto do arquivo.
        for n in ast.walk(tree):
            if isinstance(n, ast.Import):
                self.do_import(n)
            elif isinstance(n, ast.ImportFrom):
                self.do_from(n)
        self.visit(tree)

    def fail(self, n, msg):
        self.bad.append((getattr(n, "lineno", 0), msg))

    def cap(self, n, kind, node=None):
        self.caps.append((n.lineno, kind, ast.unparse(node or n)[:160]))

    def do_import(self, n):
        for a in n.names:
            if a.name in MODULES and a.name not in self.siblings:
                if "." in a.name and not a.asname:
                    self.mods[a.name.split(".")[0]] = a.name.split(".")[0]
                else:
                    self.mods[a.asname or a.name] = a.name
            elif a.name in self.siblings and a.name not in MODULES and a.name not in sys.builtin_module_names:
                self.mods[a.asname or a.name] = "sibling:" + a.name
            else:
                self.fail(n, f"import não permitido: {a.name}")

    def do_from(self, n):
        mod = n.module or ""
        for a in n.names:
            full = f"{mod}.{a.name}"
            if n.level or a.name == "*":
                self.fail(n, "import relativo ou com *")
            elif full in MODULES and full in SUBMODULES:
                self.mods[a.asname or a.name] = full
            elif mod in self.siblings and mod not in MODULES:
                if a.name in MODULE_NAMES or a.name.startswith("__"):
                    self.fail(n, f"módulo reexportado: {full}")
            elif mod in MODULES and mod not in self.siblings:
                if self.check_attr(n, mod, a.name):
                    self.names[a.asname or a.name] = full
            else:
                self.fail(n, f"import não permitido: {full}")

    def check_attr(self, n, mod, attr):
        """True se mod.attr é permitido."""
        full = f"{mod}.{attr}"
        if mod.startswith("sibling:"):
            # core.re é o próprio re: vale a regra do módulo, desde que ele seja inofensivo.
            ok = attr in MODULES and MODULES[attr] is None or attr not in MODULE_NAMES and not attr.startswith("__")
        elif full in SUBMODULES:
            ok = True
        elif attr.startswith("_"):
            ok = False
        elif mod == "os.path":
            ok = attr in {"join", "exists", "isfile", "isdir", "islink", "basename", "dirname", "abspath",
                          "realpath", "relpath", "splitext", "split", "getsize", "normpath", "expanduser",
                          "sep", "isabs", "commonpath", "getmtime"}
        elif mod not in MODULES:
            ok = False
        elif MODULES[mod] is not None:
            ok = attr in MODULES[mod]
        else:
            real = getattr(importlib.import_module(mod), attr, None)
            ok = real is not None and not inspect.ismodule(real)
        if not ok:
            self.fail(n, f"não permitido: {full}")
        return ok

    def dotted(self, n):
        """Módulo que a expressão representa, ou None."""
        if isinstance(n, ast.Name):
            return self.mods.get(n.id)
        if isinstance(n, ast.Attribute):
            base = self.dotted(n.value)
            if base and base.startswith("sibling:") and MODULES.get(n.attr, 0) is None:
                return n.attr
            if base and f"{base}.{n.attr}" in SUBMODULES:
                return f"{base}.{n.attr}"
        return None

    def capability(self, n, full):
        kind = CAPABILITY.get(full)
        if not kind:
            return
        p = self.parent.get(n)
        called = isinstance(p, ast.Call) and p.func is n
        if kind in ("env", "sys.path"):
            use = self.parent.get(p, p) if isinstance(p, ast.Attribute) else p
            self.cap(n, kind, use)
            if kind == "sys.path" and ast.unparse(use) != SYS_PATH_OK:
                self.fail(n, "sys.path só pode receber a pasta do próprio script")
            if kind == "env" and not re.match(r"os\.environ(\.get\('\w+'|\['\w+'\])", ast.unparse(use)):
                self.fail(n, "os.environ só com nome de variável literal")
        elif not called:
            self.fail(n, f"{full} usado sem chamada direta")
        else:
            self.cap(n, kind, p)
            if kind == "subprocess":
                self.check_run(p)

    def check_run(self, c):
        ok = len(c.args) == 1 and isinstance(c.args[0], ast.List) and c.args[0].elts
        first = c.args[0].elts[0] if ok else None
        if not (isinstance(first, ast.Constant) and first.value == "git"):
            self.fail(c, "subprocess só pode chamar 'git' com lista literal")
        for k in c.keywords:
            if k.arg not in {"capture_output", "text", "errors", "encoding", "cwd", "timeout", "check"}:
                self.fail(c, f"subprocess.run com argumento não permitido: {k.arg}")

    def visit_Name(self, n):
        p = self.parent.get(n)
        if n.id in BANNED_NAMES or (n.id.startswith("__") and n.id not in OK_DUNDER):
            self.fail(n, f"nome proibido: {n.id}")
        if n.id in self.mods and not (isinstance(p, ast.Attribute) and p.value is n):
            self.fail(n, f"módulo {n.id} usado como valor")
        if n.id in CALL_ONLY and not (isinstance(p, ast.Call) and p.func is n):
            self.fail(n, f"{n.id} usado sem chamada direta")
        if n.id in self.names:
            self.capability(n, self.names[n.id])

    def visit_Attribute(self, n):
        base = self.dotted(n.value)
        if base:
            if self.check_attr(n, base, n.attr):
                self.capability(n, f"{base}.{n.attr}")
            if self.dotted(n):
                p = self.parent.get(n)
                if not (isinstance(p, ast.Attribute) and p.value is n):
                    self.fail(n, "submódulo usado como valor")
        else:
            if n.attr.startswith("__") and n.attr not in OK_DUNDER:
                self.fail(n, f"atributo especial: {n.attr}")
            if n.attr in BANNED_ATTRS:
                self.fail(n, f"atributo proibido: .{n.attr}")
            if n.attr in WRITE_ATTRS:
                self.cap(n, "write", self.parent.get(n))
            if n.attr in HOME_ATTRS:
                self.cap(n, "home", self.parent.get(n))
        self.generic_visit(n)

    def visit_Call(self, n):
        f = n.func
        if isinstance(f, ast.Name) and f.id == "getattr":
            a = n.args[1] if len(n.args) > 1 else None
            if not (isinstance(a, ast.Constant) and isinstance(a.value, str)) or a.value.startswith("_") \
                    or a.value in BANNED_ATTRS | WRITE_ATTRS | {"open"}:
                self.fail(n, "getattr com nome dinâmico ou sensível")
        if isinstance(f, ast.Name) and f.id == "vars" and not (
                len(n.args) == 1 and isinstance(n.args[0], ast.Name) and not n.keywords):
            self.fail(n, "vars só com uma variável simples")
        is_open = isinstance(f, ast.Name) and f.id == "open"
        if is_open or (isinstance(f, ast.Attribute) and f.attr == "open" and not self.dotted(f.value)):
            self.check_open(n, 1 if is_open else 0)
        if isinstance(f, ast.Attribute) and f.attr == "replace" \
                and (len(n.args) == 1 or any(isinstance(x, ast.Starred) for x in n.args)
                     or any(k.arg in (None, "target") for k in n.keywords)) \
                and not self.dotted(f.value):
            self.fail(n, "replace com 1 argumento (Path.replace move arquivos)")
        self.generic_visit(n)

    def check_open(self, n, pos):
        mode = n.args[pos] if len(n.args) > pos else None
        for k in n.keywords:
            if k.arg == "mode":
                mode = k.value
            elif k.arg not in {"encoding", "errors", "newline"}:
                self.fail(n, f"open com argumento não permitido: {k.arg}")
        if any(isinstance(a, ast.Starred) for a in n.args):
            self.fail(n, "open com *args")
        if mode is None:
            self.cap(n, "read")
        elif not (isinstance(mode, ast.Constant) and isinstance(mode.value, str)):
            self.fail(n, "open com modo dinâmico")
        else:
            self.cap(n, "write" if set(mode.value) & set("wax+") else "read")


def audit_source(path):
    raw = path.read_bytes()
    try:
        text = raw.decode("utf-8")
        head = b"\n".join(raw.split(b"\n")[:2])
        m = re.search(rb"coding[:=]\s*([-\w.]+)", head)
        if m and m.group(1).lower() not in (b"utf-8", b"utf8"):
            return [(1, "codificação declarada diferente de UTF-8")], []
        tree = ast.parse(text)
    except (UnicodeDecodeError, SyntaxError, ValueError) as e:
        return [(0, f"não foi possível analisar: {e}")], []
    g = Gate(path, tree)
    for i, line in enumerate(text.split("\n"), 1):
        if INVISIBLE.search(line):
            g.bad.append((i, "caractere invisível ou bidirecional"))
        if BLOB.search(line):
            g.bad.append((i, "bloco longo codificado"))
    return sorted(set(g.bad)), sorted(set(g.caps))


def files_in(base):
    for d, dirs, names in os.walk(base):
        dirs[:] = sorted(x for x in dirs if x not in IGNORED_DIRS)
        for x in dirs + sorted(names):
            p = Path(d) / x
            if p.is_symlink() or not p.is_dir():
                yield p


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def load_lock():
    return json.loads(LOCK.read_text(encoding="utf-8")) if LOCK.exists() else {"plugins": {}, "manual": {}}


def cmd_audit(a):
    manual = load_lock().get("manual", {})
    failed = count = 0
    for base in [Path(x) for x in a.paths] or [ROOT / p for p in PLUGINS]:
        if not base.exists():
            print(f"não existe: {base}")
            return 2
        for p in ([base] if base.is_file() else files_in(base)):
            bad, caps = [], []
            if p.is_symlink():
                bad = [(0, "link simbólico")]
            elif p.suffix in CODE_EXT:
                count += 1
                bad, caps = audit_source(p)
            elif p.suffix not in DATA_EXT:
                if sha(p) in manual:
                    caps = [(0, "manual", manual[sha(p)])]
                else:
                    bad = [(0, "tipo não analisável; exige revisão manual registrada no lock")]
            else:
                try:
                    if INVISIBLE.search(p.read_bytes().decode("utf-8")):
                        bad = [(0, "caractere invisível ou bidirecional")]
                except UnicodeDecodeError:
                    bad = [(0, "arquivo de dados não é texto UTF-8")]
            failed += bool(bad)
            if bad or (caps and not a.quiet):
                print(f"{'REPROVADO' if bad else 'ok       '} {p}")
                for line, msg in bad:
                    print(f"    X linha {line}: {msg}")
                if not a.quiet:
                    for line, kind, src in caps:
                        print(f"    - {kind:10} linha {line}: {' '.join(src.split())}")
    print(f"\n{count} scripts Python analisados, {failed} arquivo(s) reprovado(s)")
    return int(failed > 0)


def cmd_lock(a):
    a.paths, a.quiet = [], True
    if cmd_audit(a):
        print("lock não gravado: corrija as reprovações antes")
        return 1
    lock = load_lock()
    lock["plugins"] = {pl: {str(p.relative_to(ROOT / pl)): sha(p) for p in files_in(ROOT / pl)
                            if "__pycache__" not in p.parts} for pl in PLUGINS}
    LOCK.write_text(json.dumps(lock, indent=1, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8")
    print(f"lock gravado: {sum(map(len, lock['plugins'].values()))} arquivos")
    return 0


def cmd_verify(a):
    want = load_lock()["plugins"].get(a.plugin)
    if want is None or not Path(a.path).is_dir():
        print("plugin fora do lock ou pasta inexistente")
        return 2
    got = {str(p.relative_to(a.path)): "symlink" if p.is_symlink() else sha(p) for p in files_in(a.path)}
    diff = [f"alterado: {k}" for k in want if k in got and got[k] != want[k]]
    diff += [f"faltando: {k}" for k in want if k not in got]
    diff += [f"a mais: {k}" for k in got if k not in want]
    print("\n".join(sorted(diff)) or f"idêntico ao lock: {len(want)} arquivos")
    return int(bool(diff))


SECRETS = (".ssh", ".aws", ".gnupg", ".kube", ".docker", ".netrc", ".npmrc", ".pypirc", ".git-credentials",
           ".config/gh", ".config/gcloud", "Library/Keychains", "Library/Cookies")


def profile(tmp, reads, writes):
    q = lambda p: json.dumps(os.path.realpath(p), ensure_ascii=False)
    home = os.path.expanduser("~")
    sub = lambda ps: " ".join(f"(subpath {q(p)})" for p in ps)
    return "\n".join([
        "(version 1)", "(allow default)", "(deny network*)", "(deny appleevent-send)",
        "(deny mach-lookup (global-name \"com.apple.SecurityServer\") (global-name \"com.apple.securityd.xpc\")"
        " (global-name \"com.apple.pasteboard.1\") (global-name \"com.apple.coreservices.launchservicesd\"))",
        "(deny process-exec*)",
        '(allow process-exec* (literal "/usr/bin/git") (literal "/usr/bin/python3") (literal "/usr/bin/xcrun")'
        ' (subpath "/Library/Developer/CommandLineTools") (subpath "/Applications/Xcode.app"))',
        "(deny file-write*)",
        f'(allow file-write* (literal "/dev/null") (literal "/dev/tty") {sub([tmp, *writes])})',
        f"(deny file-read-data (subpath {q(home)}))",
        f"(allow file-read-data {sub([tmp, *reads, *writes])})",
        # A última regra vence: os segredos ficam negados mesmo com --read ~
        f"(deny file-read* file-write* {sub(os.path.join(home, s) for s in SECRETS)})",
    ])


def cmd_run(a):
    script = Path(a.script).resolve()
    if a.script_args[:1] == ["--"]:
        a.script_args = a.script_args[1:]
    bad, _ = audit_source(script)
    siblings = [p for p in script.parent.glob("*.py") if p != script]
    bad += [(line, f"{p.name}: {m}") for p in siblings for line, m in audit_source(p)[0]]
    if bad:
        print("não executado, reprovado na auditoria:", *bad, sep="\n  ", file=sys.stderr)
        return 1
    with tempfile.TemporaryDirectory() as tmp:
        tmp = os.path.realpath(tmp)
        cwd = Path.cwd()
        repo = next((d for d in [cwd, *cwd.parents] if (d / ".git").exists()), cwd)
        prof = profile(tmp, [script.parent.parent, repo, *a.read], a.write)
        env = {"PATH": "/usr/bin:/bin", "HOME": os.path.expanduser("~"), "TMPDIR": tmp,
               "LANG": "en_US.UTF-8", "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": "/dev/null"}
        # pycache_prefix: ignora .pyc plantado ao lado do script
        return subprocess.run(["/usr/bin/sandbox-exec", "-p", prof, "/usr/bin/python3", "-E", "-s",
                               "-X", f"pycache_prefix={tmp}/pyc", str(script), *a.script_args], env=env).returncode


INTERPRETER = re.compile(r"^(python[\d.]*|pypy3?|bash|sh|zsh|dash|source|\.|exec|eval|uv|uvx|pipx|xargs|find|perl|ruby|node|open)$")
WRAPPERS = {"env", "command", "time", "nohup", "nice", "sudo", "timeout", "caffeinate", "builtin",
            "then", "do", "else", "if", "while", "until", "!", "{", "&"}
PLUGIN_DIR = "davidrappa-skills"


def script_names():
    """Nome -> hashes dos scripts registrados no lock."""
    names = {}
    for files in load_lock()["plugins"].values():
        for rel, digest in files.items():
            if rel.endswith(".py") or "/hooks/" in rel:
                names.setdefault(rel.rsplit("/", 1)[-1], set()).add(digest)
    return names


def split_commands(cmd):
    """Divide a linha em comandos simples; o corpo de heredoc só conta se for para um shell."""
    cmd = cmd.replace("\\\n", " ")
    cmd = re.sub(r"(?ms)^([^\n]*)<<-?\s*(['\"]?)(\w+)\2([^\n]*)\n(.*?)^\s*\3\s*$",
                 lambda m: m.group(0) if re.search(r"\b(ba|z|da)?sh\b", m.group(1)) else m.group(1) + m.group(4), cmd)
    lex = shlex.shlex(cmd.replace("\n", " ; "), posix=True, punctuation_chars=";|&()")
    lex.whitespace_split, lex.commenters = True, ""
    out = [[]]
    for t in lex:
        if set(t) <= set(";|&()"):
            out.append([])
        else:
            out[-1].append(t)
    return [c for c in out if c]


def blocked_script(cmd, cwd, names):
    """Nome do script de skill que o comando executaria fora do sandbox, ou None."""
    mention = re.compile(r"(?<![\w-])(" + "|".join(re.escape(n) for n in sorted(names)) + r")(?![\w-])")
    module = re.compile(r"^(" + "|".join(re.escape(n[:-3]) for n in sorted(names) if n.endswith(".py")) + r")$")
    dirs = [cwd]
    for inner in re.findall(r"`([^`]*)`", cmd):
        hit = blocked_script(inner, cwd, names)
        if hit:
            return hit
    for words in split_commands(cmd):
        for w in words:
            for inner in re.findall(r"\$\(([^()]*)\)", w):
                hit = blocked_script(inner, cwd, names)
                if hit:
                    return hit
        while words and (words[0] in WRAPPERS or re.match(r"^(\w+=|-|\d+[smh]?$)", words[0])):
            words = words[1:]
        if not words:
            continue
        head = words[0].rsplit("/", 1)[-1]
        if head == "cd" and len(words) > 1:
            dirs.append(os.path.join(dirs[-1], os.path.expanduser(words[1])))
            continue
        if re.match(r"^python[\d.]*$", head) and len(words) > 2 and words[2] in {"run", "audit", "verify", "lock"} \
                and os.path.realpath(os.path.expanduser(words[1])) == os.path.realpath(__file__):
            continue
        direct = mention.search(words[0])
        if not direct and not INTERPRETER.match(head):
            continue
        for w in words:
            m = mention.search(w)
            if m:
                # Homônimo de outro projeto: existe, está fora do plugin e tem outro conteúdo.
                found = [os.path.join(d, os.path.expanduser(w)) for d in dirs]
                found = [p for p in found if os.path.isfile(p)]
                if found and all(PLUGIN_DIR not in os.path.realpath(p) and "/skills/" not in os.path.realpath(p)
                                 and sha(Path(p)) not in names[m.group(1)] for p in found):
                    continue
                return m.group(1)
            if PLUGIN_DIR in w and not direct:
                return w
        if "-m" in words and any(module.match(w) for w in words):
            return "módulo de skill"
        if any("$" in w or "*" in w for w in words) and (PLUGIN_DIR in cmd or mention.search(cmd)):
            return "script de skill via variável ou curinga"
    return None


def cmd_hook(a):
    raw = sys.stdin.read()
    try:
        data = json.loads(raw)
        cmd = (data.get("tool_input") or {}).get("command") or ""
        names = script_names()
        try:
            hit = blocked_script(cmd, data.get("cwd") or os.getcwd(), names)
        except ValueError:  # aspas que o shlex não entende: na dúvida, basta citar o script
            hit = next((n for n in names if n in cmd), None) if re.search(r"python|\bsh\b|\./", cmd) else None
    except Exception as e:
        if PLUGIN_DIR in raw:
            print(f"script_gate: falha ao analisar o comando ({e}); bloqueado por segurança", file=sys.stderr)
            return 2
        return 0
    if hit:
        me = Path(__file__).resolve()
        print(json.dumps({"hookSpecificOutput": {
            "hookEventName": "PreToolUse", "permissionDecision": "deny",
            "permissionDecisionReason":
                f"Script de skill ({hit}) só pode rodar no sandbox. Use, com o caminho absoluto do script: "
                f"python3 {me} run [--read PASTA] [--write PASTA] SCRIPT -- ARGUMENTOS. "
                "Libere com --write só a pasta de saída (ela precisa existir) e com --read só o que o script precisa ler "
                "fora do repositório atual (o agent-run-forensics precisa de --read ~/.claude/projects). Não há rede: "
                "para auditar uma URL, clone antes com git e passe a pasta local."}}, ensure_ascii=False))
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    p = sp.add_parser("audit")
    p.add_argument("paths", nargs="*")
    p.add_argument("--quiet", action="store_true", help="mostra só as reprovações")
    p.set_defaults(fn=cmd_audit)
    sp.add_parser("lock").set_defaults(fn=cmd_lock)
    sp.add_parser("hook").set_defaults(fn=cmd_hook)
    p = sp.add_parser("verify")
    p.add_argument("plugin", choices=PLUGINS)
    p.add_argument("path")
    p.set_defaults(fn=cmd_verify)
    p = sp.add_parser("run")
    p.add_argument("--read", action="append", default=[], help="pasta extra liberada para leitura")
    p.add_argument("--write", action="append", default=[], help="pasta liberada para escrita")
    p.add_argument("script")
    p.add_argument("script_args", nargs=argparse.REMAINDER)
    p.set_defaults(fn=cmd_run)
    a = ap.parse_args()
    return a.fn(a)


if __name__ == "__main__":
    sys.exit(main())
