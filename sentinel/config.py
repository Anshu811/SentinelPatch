"""Explicit configuration; no automatic loading or transmission of secrets."""
import os, math, re, ssl
from pathlib import Path

_SSL_CONTEXT_CACHE = None


def verified_ssl_context():
    """Return a strict TLS context (CERT_REQUIRED) augmented with OS root certs on Windows."""
    global _SSL_CONTEXT_CACHE
    if _SSL_CONTEXT_CACHE is not None:
        return _SSL_CONTEXT_CACHE
    ctx = ssl.create_default_context()
    # On Windows, Python's bundled OpenSSL store can miss proxy/OS root CAs that Windows trusts.
    if hasattr(ssl, 'enum_certificates'):
        pem_chunks = []
        for store in ('ROOT', 'CA'):
            try:
                for cert_bytes, encoding, _trust in ssl.enum_certificates(store):
                    if encoding == 'x509_asn':
                        try:
                            pem_chunks.append(ssl.DER_cert_to_PEM_cert(cert_bytes))
                        except ssl.SSLError:
                            pass
            except OSError:
                pass
        if pem_chunks:
            try:
                ctx.load_verify_locations(cadata='\n'.join(pem_chunks))
            except ssl.SSLError:
                for pem in pem_chunks:
                    try:
                        ctx.load_verify_locations(cadata=pem)
                    except ssl.SSLError:
                        pass
    _SSL_CONTEXT_CACHE = ctx
    return ctx

ROOT = Path(__file__).resolve().parent.parent
RUNS = ROOT / 'runs'

SECRET_PATTERNS = {
    'private_key_block': r'(?is)-----BEGIN [A-Z ]*PRIVATE KEY-----.*?-----END [A-Z ]*PRIVATE KEY-----',
    'bearer_token': r'(?i)\bBearer[ \t]+[A-Za-z0-9._~+/-]{6,}=*',
    'aws_access_key': r'\b(?:AKIA|ASIA)[0-9A-Z]{16}\b',
    'slack_token': r'\bxox[baprs]-[A-Za-z0-9-]{10,}\b',
    'jwt_token': r'\beyJ[A-Za-z0-9_-]{8,}\.eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\b',
    'provider_token': r'\b(?:sk-[A-Za-z0-9_-]{12,}|gh[pousr]_[A-Za-z0-9_]{12,}|github_pat_[A-Za-z0-9_]{12,}|AIza[A-Za-z0-9_-]{20,}|ya29\.[A-Za-z0-9._-]{16,}|AQ\.[A-Za-z0-9_-]{20,})\b',
    'url_credentials': r'([a-zA-Z][a-zA-Z0-9+.-]*://)([^/\s:@]{1,64}):([^/\s:@]{3,128})@',
}


def number(name, default, *, integer=False, low=0, high=100000):
    value = (int if integer else float)(os.environ.get(name, str(default)))
    if not math.isfinite(value) or not low <= value <= high:
        raise ValueError(f'Invalid configuration: {name}')
    return value


def redact(text):
    text = str(text)
    values = {
        v for k, v in os.environ.items()
        if any(x in k.upper() for x in ('TOKEN', 'SECRET', 'PASSWORD', 'API_KEY', 'PRIVATE_KEY')) and len(v) >= 6
    }
    for value in sorted(values, key=len, reverse=True):
        text = text.replace(value, '[REDACTED]')
    text = re.sub(SECRET_PATTERNS['private_key_block'], '[REDACTED PRIVATE KEY]', text)
    text = re.sub(SECRET_PATTERNS['bearer_token'], 'Bearer [REDACTED]', text)
    text = re.sub(
        r'(?i)(["\']?(?:api[_ -]?key|authorization|password|secret|token|private[_ -]?key)["\']?[ \t]*[:=][ \t]*)(?:"[^"\n]*"|\'[^\'\n]*\'|[^\s,;]+)',
        r'\1[REDACTED]',
        text,
    )
    text = re.sub(SECRET_PATTERNS['url_credentials'], r'\1[REDACTED]:[REDACTED]@', text)
    for key in ('aws_access_key', 'slack_token', 'jwt_token', 'provider_token'):
        text = re.sub(SECRET_PATTERNS[key], '[REDACTED]', text)
    return text


def contains_secret(text):
    """Return matching secret categories found in raw text or candidate code."""
    text = str(text)
    findings = []
    for name, pattern in SECRET_PATTERNS.items():
        if re.search(pattern, text):
            findings.append(name)
    kv = re.search(
        r'(?i)\b(?:api[_ -]?key|password|secret|token|private[_ -]?key)\b[ \t]*[:=][ \t]*["\']([^"\'\n]{8,})["\']',
        text,
    )
    if kv and kv.group(1) not in ('[REDACTED]', 'placeholder', 'changeme', 'your_key_here'):
        findings.append('hardcoded_credential_assignment')
    return sorted(set(findings))


def load_env_file(path=None, *, override=False):
    """Explicit opt-in .env loader for local operator CLI tools; never called on import."""
    target = Path(path) if path else ROOT / '.env'
    if not target.is_file() or target.is_symlink():
        return 0
    loaded = 0
    for line in target.read_text(encoding='utf-8').splitlines():
        raw = line.strip()
        if not raw or raw.startswith('#') or '=' not in raw:
            continue
        k, v = raw.split('=', 1)
        k = k.strip()
        val = v.strip()
        if (val.startswith('"') and val.endswith('"')) or (val.startswith("'") and val.endswith("'")):
            val = val[1:-1]
        else:
            val = re.sub(r'\s+#.*$', '', val).strip()
        if not re.fullmatch(r'[A-Z][A-Z0-9_]{1,64}', k):
            continue
        if override or not os.environ.get(k):
            os.environ[k] = val
            loaded += 1
    return loaded
