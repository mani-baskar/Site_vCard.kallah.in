"""Aggregate counters and optional owner-only callback requests."""
import base64
import json
import re
from cryptography.fernet import Fernet
from .model import check, text, token, dump, display

EVENTS = ('opens','calls','saves','composers')
RETENTION = 30 * 86400


def vault(db):
    return Fernet(base64.urlsafe_b64encode(bytes.fromhex(db.mac('callback','v1'))))


def act(db, q, s, action, b):
    now = db.now()
    if action == 'activity':
        check(s['owner_id'], 'NOT_FOUND', 404)
        rows = q.all('SELECT c.code,c.plan,a.opens,a.calls,a.saves,a.composers FROM vc_cards c '
                     'LEFT JOIN vc_activity a ON c.code=a.code WHERE c.owner_id=?',s['owner_id'])
        counts = {display(r['code']):{k:r[k] or 0 for k in EVENTS} for r in rows if r['plan'] != 'connect'}
        for r in q.all('SELECT l.code,COUNT(*) AS total FROM vc_callbacks l '
                       'JOIN vc_cards c ON c.code=l.code WHERE c.owner_id=? AND l.created>? '
                       'GROUP BY l.code',s['owner_id'],now-RETENTION):
            if display(r['code']) in counts:
                counts[display(r['code'])]['callbacks'] = r['total']
        return dict(cards=counts)
    if action in ('inbox','dismiss'):
        code = db.owned(q, s, b.get('code'))['code']
        if action == 'dismiss':
            q.execute('DELETE FROM vc_callbacks WHERE code=? AND ref=?',code,text(b,'ref',16))
        rows = q.all('SELECT ref,details,created FROM vc_callbacks WHERE code=? AND created>? '
                     'ORDER BY created DESC LIMIT 100',code,now-RETENTION)
        box = vault(db)
        return dict(requests=[dict(json.loads(box.decrypt(r['details'].encode())),ref=r['ref'],
                                   created=r['created']) for r in rows])
    row = db.read(q, text(b,'code',40))
    check(row and row['snapshot'] and row['expires']>now,'NOT_FOUND',404)
    check(row['plan'] != 'connect', 'NOT_FOUND', 404)
    code = row['code']
    if action == 'count':
        event = b.get('event')
        check(event in EVENTS)
        if row['owner_id']!=s['owner_id']:
            insert = 'INSERT IGNORE' if db.mysql else 'INSERT OR IGNORE'
            q.execute(insert+' INTO vc_activity(code) VALUES(?)',code)
            q.execute('UPDATE vc_activity SET '+event+'='+event+'+1 WHERE code=?',code)
        return {}
    doc = json.loads(row['snapshot'])
    check(doc.get('callback') and 'callback' not in doc.get('hidden',[]) and b.get('consent') is True,
          'NOT_FOUND',404)
    phone = text(b,'phone',10)
    check(re.fullmatch(r'[6-9][0-9]{9}',phone),'PHONE')
    data = dump(dict(name=text(b,'name',70),phone=phone,note=text(b,'note',300)))
    q.execute('INSERT INTO vc_callbacks(ref,code,created,details) VALUES(?,?,?,?)',
              token(16),code,now,vault(db).encrypt(data.encode()).decode())
    return dict(received=True)
