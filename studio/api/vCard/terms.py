"""Visitor terms. One anonymous acceptance per browser and public card.
All samples share the same notice. The device stores an opaque receipt only.
"""
import hashlib
import json
import re
import secrets
from pathlib import Path

from .model import check, code_of

WEB = Path(__file__).resolve().parent / 'web'
WORDS = json.loads((WEB / 'terms.json').read_text(encoding='utf8'))
VERSION = hashlib.sha256(json.dumps(WORDS, sort_keys=True).encode()).hexdigest()[:16]
LIFETIME = 365 * 86400


def accepted(db, q, sid, scope):
    return q.one('SELECT accepted_at FROM vc_terms_acceptance WHERE session_ref=? '
                 'AND scope=? AND revision=? AND accepted_at>? LIMIT 1',
                 db.mac('visit', sid), scope, VERSION, db.now()-LIFETIME)


def notice(scope, base):
    data = json.dumps(dict(words=WORDS, version=VERSION, scope=scope),
                      ensure_ascii=False).replace('<', r'\u003c')
    return (WEB / 'terms.html').read_text(encoding='utf8').replace(
        '@@BASE@@', base).replace('@@NOTICE@@', data).encode()


def consent(db, q, sid, body):
    scope, lang = body.get('scope'), body.get('lang')
    check(body.get('version') == VERSION, 'REFRESH', 409)
    if scope != 'samples':
        check(scope and code_of(scope) == scope)
        row = db.read(q, scope)
        check(row and db.live(row), 'NOT_FOUND', 404)
    now, ref = db.now(), db.mac('visit', sid)
    if 'receipt' in body:
        proof = body['receipt']
        check(isinstance(proof, str) and re.fullmatch(r'[A-Za-z0-9_-]{43}', proof))
        key = db.mac('acceptance', proof)
        current = q.one('SELECT accepted_at FROM vc_terms_acceptance WHERE receipt=? '
                        'AND scope=? AND revision=? AND accepted_at>?', key, scope,
                        VERSION, now-LIFETIME, lock=True)
        if not current:
            return dict(confirmed=False)
        q.execute('UPDATE vc_terms_acceptance SET session_ref=? WHERE receipt=?', ref, key)
        return dict(confirmed=True)
    check(body.get('accept') is True and isinstance(lang,str) and lang in WORDS)
    proof = secrets.token_urlsafe(32)
    q.execute('INSERT INTO vc_terms_acceptance(receipt,scope,revision,lang,accepted_at,session_ref) '
              'VALUES(?,?,?,?,?,?)', db.mac('acceptance', proof), scope, VERSION, lang, now, ref)
    return dict(confirmed=True, receipt=proof)
