"""Read JSON-with-comments for diagnostics only. Never rewrite user files."""
import json,re

_TOKEN=re.compile(r'"(?:\\.|[^"\\])*"|//[^\r\n]*|/\*[\s\S]*?\*/')
_TRAILING=re.compile(r'"(?:\\.|[^"\\])*"|,(?=\s*[}\]])')

def loads(text):
    def comments(m):
        token=m.group()
        if token.startswith('"'):return token
        return ''.join('\n' if c=='\n' else '\r' if c=='\r' else ' ' for c in token)
    def trailing(m):
        return m.group() if m.group().startswith('"') else ' '
    def strict(pairs):
        out={}
        for k,v in pairs:
            if k in out:raise ValueError("duplicate JSON key "+k)
            out[k]=v
        return out
    return json.loads(_TRAILING.sub(trailing,_TOKEN.sub(comments,text)),object_pairs_hook=strict)
