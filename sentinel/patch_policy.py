"""Allow only existing, explicitly selected Python source files."""
import ast, difflib, hashlib, json, shutil
from pathlib import Path, PurePosixPath
from sentinel.config import contains_secret

MAX_FILE = 16000
MAX_FILES = 4

BANNED_CALLS = {'eval', 'exec', 'compile', '__import__', 'globals', 'locals', 'breakpoint', 'open'}
BANNED_MODULES = {
    'subprocess', 'socket', 'ctypes', 'pty', 'shutil', 'urllib', 'http',
    'ftplib', 'smtplib', 'telnetlib', 'pickle', 'marshal', 'webbrowser',
    'builtins', 'importlib', 'sys',
}
BANNED_OS_ATTRS = {'system', 'popen', 'spawnl', 'spawnlp', 'spawnv', 'spawnvp', 'execl', 'execv', 'execve', 'fork', 'remove', 'unlink', 'rmdir', 'chmod', 'chown', 'environ'}
BANNED_REFLECTIVE_ATTRS = {'__subclasses__', '__globals__', '__builtins__', '__code__', '__import__'}


class PolicyError(ValueError):
    pass


class NoRepairProposed(PolicyError):
    """Raised when a model validly returns an empty changes list."""
    pass


def sha_bytes(b):
    return hashlib.sha256(b).hexdigest()


def safe_path(root, rel):
    if not isinstance(rel, str) or '\\' in rel:
        raise PolicyError('Invalid path')
    p = PurePosixPath(rel)
    if p.is_absolute() or p.as_posix() != rel or any(x in ('..', '.') or x.startswith('.') for x in p.parts):
        raise PolicyError('Invalid relative path')
    if len(p.parts) < 2 or p.parts[0] not in ('src', 'tests') or p.suffix != '.py':
        raise PolicyError('Unsupported path')
    result = Path(root)
    for part in p.parts:
        result = result / part
        if result.is_symlink():
            raise PolicyError('Symlinks are not allowed')
    if not result.is_file():
        raise PolicyError('Expected existing file')
    return result


def snapshot(root):
    root = Path(root)
    files = {}
    for folder in ('src', 'tests'):
        base = root / folder
        if not base.is_dir() or base.is_symlink():
            raise PolicyError('Expected src/ and tests/ directories')
        for p in sorted(base.rglob('*.py')):
            rel = p.relative_to(root).as_posix()
            p = safe_path(root, rel)
            if p.stat().st_size > MAX_FILE or len(files) >= 40:
                raise PolicyError('Workspace limit exceeded')
            files[rel] = p.read_bytes()
    if not any(k.startswith('tests/') for k in files) or not any(k.startswith('src/') for k in files):
        raise PolicyError('Source and tests required')
    if sum(map(len, files.values())) > 48000:
        raise PolicyError('Workspace byte limit exceeded')
    return files


def copy_snapshot(files, dest):
    dest = Path(dest)
    for rel, data in files.items():
        path = dest / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)


def validate_ast_safety(tree):
    """Static AST security check blocking dynamic code exec, alias evasion, shell, network, and OS tampering."""
    module_aliases = {}
    banned_imported_names = set()
    nodes = list(ast.walk(tree))
    for node in nodes:
        if isinstance(node, ast.Import):
            for alias in node.names:
                top = alias.name.split('.', 1)[0]
                if top in BANNED_MODULES:
                    raise PolicyError(f'Disallowed module import in candidate patch: {alias.name}')
                module_aliases[alias.asname or top] = top
        elif isinstance(node, ast.ImportFrom):
            mod = (node.module or '').split('.', 1)[0]
            if mod in BANNED_MODULES:
                raise PolicyError(f'Disallowed module import in candidate patch: {node.module}')
            if mod == 'os':
                for alias in node.names:
                    if alias.name in BANNED_OS_ATTRS or alias.name == '*':
                        raise PolicyError(f'Disallowed os import in candidate patch: {alias.name}')
                    if alias.asname:
                        banned_imported_names.add(alias.asname)
    for node in nodes:
        if isinstance(node, ast.Call):
            if isinstance(node.func, ast.Name):
                if node.func.id in BANNED_CALLS or node.func.id in banned_imported_names:
                    raise PolicyError(f'Disallowed built-in call in candidate patch: {node.func.id}')
                if node.func.id == 'getattr' and len(node.args) >= 2 and isinstance(node.args[1], ast.Constant):
                    target_attr = str(node.args[1].value)
                    if target_attr in BANNED_CALLS | BANNED_OS_ATTRS | BANNED_REFLECTIVE_ATTRS:
                        raise PolicyError(f'Disallowed reflective getattr access in candidate patch: {target_attr}')
            if isinstance(node.func, ast.Attribute) and isinstance(node.func.value, ast.Name):
                real_mod = module_aliases.get(node.func.value.id, node.func.value.id)
                if real_mod == 'os' and node.func.attr in BANNED_OS_ATTRS:
                    raise PolicyError(f'Disallowed os call in candidate patch: os.{node.func.attr}')
                if real_mod == 'importlib' and node.func.attr == 'import_module':
                    raise PolicyError('Disallowed dynamic import in candidate patch')
                if real_mod == 'builtins' and node.func.attr in BANNED_CALLS:
                    raise PolicyError(f'Disallowed built-in call in candidate patch: builtins.{node.func.attr}')
        elif isinstance(node, ast.Attribute):
            if node.attr in BANNED_REFLECTIVE_ATTRS:
                raise PolicyError(f'Disallowed reflective attribute in candidate patch: {node.attr}')
            if isinstance(node.value, ast.Name):
                real_mod = module_aliases.get(node.value.id, node.value.id)
                if real_mod == 'os' and node.attr == 'environ':
                    raise PolicyError('Disallowed environment access in candidate patch: os.environ')


def validate(raw, original, approved):
    try:
        obj = json.loads(raw) if isinstance(raw, str) else raw
    except ValueError as e:
        raise PolicyError('Invalid JSON') from e
    if not isinstance(obj, dict) or set(obj) != {'diagnosis', 'changes'} or not isinstance(obj['diagnosis'], str) or not 1 <= len(obj['diagnosis']) <= 1000:
        raise PolicyError('Invalid response schema')
    changes = obj['changes']
    if isinstance(changes, list) and len(changes) == 0:
        raise NoRepairProposed(obj['diagnosis'])
    if not isinstance(changes, list) or not 1 <= len(changes) <= MAX_FILES:
        raise PolicyError('Invalid change count')
    result = dict(original)
    diffs = []
    seen = set()
    for item in changes:
        if not isinstance(item, dict) or set(item) != {'path', 'content'}:
            raise PolicyError('Invalid change schema')
        rel = item['path']
        content = item['content']
        if not isinstance(rel, str) or rel not in approved or rel not in original or not rel.startswith('src/') or rel in seen:
            raise PolicyError('File outside approved source scope')
        if not isinstance(content, str) or not content.strip() or len(content.encode()) > MAX_FILE:
            raise PolicyError('Invalid content')
        secret_hits = contains_secret(content)
        if secret_hits:
            raise PolicyError('Potential credential in patch: ' + ', '.join(secret_hits))
        try:
            tree = ast.parse(content)
        except (SyntaxError, ValueError) as e:
            raise PolicyError('Invalid Python') from e
        validate_ast_safety(tree)
        before = original[rel].decode('utf-8')
        after = content.rstrip() + '\n'
        if before == after:
            raise PolicyError('Empty change')
        diff = ''.join(difflib.unified_diff(before.splitlines(True), after.splitlines(True), fromfile='a/' + rel, tofile='b/' + rel))
        if len(diff) > 12000:
            raise PolicyError('Diff too large')
        result[rel] = after.encode()
        diffs.append(diff)
        seen.add(rel)
    return result, ''.join(diffs), sorted(seen), obj['diagnosis']
