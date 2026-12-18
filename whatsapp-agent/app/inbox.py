import sqlite3, json, time
from contextlib import contextmanager
from pathlib import Path

class Inbox:
    def __init__(self,path):
        self.path=path;Path(path).parent.mkdir(parents=True,exist_ok=True)
        with self.db() as c:
            c.executescript('''PRAGMA journal_mode=WAL;
            CREATE TABLE IF NOT EXISTS inbox(id TEXT PRIMARY KEY,sender TEXT NOT NULL,body TEXT NOT NULL,status TEXT NOT NULL DEFAULT 'pending',reply TEXT,received REAL NOT NULL);
            CREATE TABLE IF NOT EXISTS sessions(sender TEXT PRIMARY KEY,state TEXT NOT NULL);
            CREATE INDEX IF NOT EXISTS inbox_pending ON inbox(status,received);
            CREATE TABLE IF NOT EXISTS notices(id TEXT PRIMARY KEY, status TEXT NOT NULL DEFAULT 'ready', attempts INTEGER NOT NULL DEFAULT 0, due REAL NOT NULL, provider_id TEXT);
            CREATE TABLE IF NOT EXISTS runtime(key TEXT PRIMARY KEY,value REAL NOT NULL);
            CREATE TABLE IF NOT EXISTS delivery(provider_id TEXT PRIMARY KEY,status TEXT NOT NULL,updated REAL NOT NULL);''')
            columns={x['name'] for x in c.execute('PRAGMA table_info(inbox)')}
            for name,typ in [('attempts','INTEGER NOT NULL DEFAULT 0'),('due','REAL NOT NULL DEFAULT 0'),('provider_id','TEXT'),('reply_customer','TEXT'),('image_path','TEXT')]:
                if name not in columns:c.execute(f'ALTER TABLE inbox ADD COLUMN {name} {typ}')
    @contextmanager
    def db(self):
        c=sqlite3.connect(self.path,timeout=10);c.row_factory=sqlite3.Row
        try:
            yield c;c.commit()
        except BaseException:c.rollback();raise
        finally:c.close()
    def put(self,events):
        with self.db() as c:
            c.executemany('INSERT OR IGNORE INTO inbox(id,sender,body,received) VALUES(?,?,?,?)',[(i,s,t,time.time()) for i,s,t in events])
    def claim(self):
        with self.db() as c:
            c.execute('BEGIN IMMEDIATE')
            row=c.execute("SELECT * FROM inbox WHERE status='pending' AND NOT EXISTS (SELECT 1 FROM inbox p WHERE p.sender=inbox.sender AND p.status='processing') ORDER BY received,rowid LIMIT 1").fetchone()
            if row:c.execute("UPDATE inbox SET status='processing' WHERE id=?",(row['id'],))
            return dict(row) if row else None
    def state(self,sender):
        with self.db() as c:r=c.execute('SELECT state FROM sessions WHERE sender=?',(sender,)).fetchone()
        return json.loads(r['state']) if r else {}
    def finish(self,event,state,reply):
        # WA_IMAGE_FINISH: move image from temporary state into outbox.
        image_path=state.pop('_wa_image_path',None)
        with self.db() as c:
            c.execute('INSERT INTO sessions(sender,state) VALUES(?,?) ON CONFLICT(sender) DO UPDATE SET state=excluded.state',(event['sender'],json.dumps(state,ensure_ascii=False)))
            c.execute("UPDATE inbox SET status='ready',reply=?,body='',reply_customer=?,image_path=? WHERE id=? AND status='processing'",(reply,state.get('cid'),image_path,event['id']))
    def outgoing(self):
        with self.db() as c:
            c.execute('BEGIN IMMEDIATE');r=c.execute("SELECT * FROM inbox WHERE status='ready' AND due<=? AND NOT EXISTS (SELECT 1 FROM inbox p WHERE p.sender=inbox.sender AND p.status IN ('ready','sending') AND p.rowid<inbox.rowid) ORDER BY received,rowid LIMIT 1",(time.time(),)).fetchone()
            if r:c.execute("UPDATE inbox SET status='sending',attempts=attempts+1 WHERE id=?",(r['id'],))
            return dict(r) if r else None
    def send_result(self,i,success,provider_id=None,retry=False,suppressed=False):
        with self.db() as c:
            r=c.execute('SELECT attempts FROM inbox WHERE id=?',(i,)).fetchone()
            again=retry and r['attempts']<6
            c.execute("UPDATE inbox SET status=?,reply=CASE WHEN ? THEN NULL ELSE reply END,provider_id=?,due=? WHERE id=?",('suppressed' if suppressed else 'sent' if success else 'ready' if again else 'delivery_uncertain',success or suppressed,provider_id,time.time()+min(300,2**r['attempts']*5) if again else 0,i))
    def recover(self):
        # Only call under exclusive worker lock. A confirmed checkout has a persisted, backend-enforced idempotency key.
        with self.db() as c:
            c.execute('BEGIN IMMEDIATE')
            for r in c.execute("SELECT id,sender,body FROM inbox WHERE status='processing'").fetchall():
                row=c.execute('SELECT state FROM sessions WHERE sender=?',(r['sender'],)).fetchone()
                f=(json.loads(row['state']).get('flow') or {}) if row else {}
                safe=f.get('kind')=='confirm_order' and f.get('args',{}).get('idempotency_key') and r['body'].strip().casefold()==('confirm order '+f.get('token','')).casefold()
                if safe:c.execute("UPDATE inbox SET status='pending' WHERE id=?",(r['id'],))
                else:c.execute("UPDATE inbox SET status='ready',body='',reply=? WHERE id=?",('A previous request was interrupted. Check your cart or orders before repeating a change.',r['id']))
            c.execute("UPDATE inbox SET status='delivery_uncertain' WHERE status='sending'")
            c.execute("UPDATE notices SET status='delivery_uncertain' WHERE status='sending'")
    def heartbeat(self):
        with self.db() as c:c.execute("INSERT INTO runtime VALUES('worker',?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",(time.time(),))
    def put_notices(self,ids):
        with self.db() as c:c.executemany('INSERT OR IGNORE INTO notices(id,due) VALUES(?,?)',[(i,time.time()) for i in ids])
    def claim_notice(self, kind="order"):
        # NEXAMART_NOTICE_QUEUE_ISOLATION
        # Keep order and ticket notices in separate logical queues.
        if kind not in ("order", "ticket"):
            raise ValueError("Unsupported notice kind")

        condition = (
            "id LIKE 'ticket:%'"
            if kind == "ticket"
            else "id NOT LIKE 'ticket:%'"
        )

        with self.db() as c:
            c.execute("BEGIN IMMEDIATE")

            row = c.execute(
                "SELECT * FROM notices "
                "WHERE status='ready' AND due<=? "
                "AND " + condition + " "
                "ORDER BY due LIMIT 1",
                (time.time(),),
            ).fetchone()

            if row:
                c.execute(
                    "UPDATE notices SET status='sending', "
                    "attempts=attempts+1 WHERE id=?",
                    (row["id"],),
                )

            return dict(row) if row else None
    def notice_result(self,i,status,provider_id=None):
        with self.db() as c:
            r=c.execute('SELECT attempts FROM notices WHERE id=?',(i,)).fetchone();n=r['attempts']
            if status=='retry':status='ready' if n<6 else 'failed'
            c.execute('UPDATE notices SET status=?,provider_id=?,due=? WHERE id=?',(status,provider_id,time.time()+min(300,5*2**n),i))
    def delivery(self,rows):
        # Out-of-order webhooks cannot downgrade a read or delivered message.
        ranks={'sent':1,'failed':2,'delivered':3,'read':4}
        with self.db() as c:
            for i,status in rows:
                # Accept receipts even if provider response has not been committed yet.
                r=c.execute('SELECT status FROM delivery WHERE provider_id=?',(i,)).fetchone()
                if not r or ranks[status]>ranks.get(r['status'],0):
                    c.execute('INSERT INTO delivery VALUES(?,?,?) ON CONFLICT(provider_id) DO UPDATE SET status=excluded.status,updated=excluded.updated',(i,status,time.time()))
    def counts(self):
        with self.db() as c:return {r['status']:r['n'] for r in c.execute('SELECT status,count(*) n FROM inbox GROUP BY status')}
    def metrics(self):
        with self.db() as c:
            row=c.execute("SELECT value FROM runtime WHERE key='worker'").fetchone()
            def counts(table):return {r['status']:r['n'] for r in c.execute(f'SELECT status,count(*) n FROM {table} GROUP BY status')}
            return {'messages':counts('inbox'),'notifications':counts('notices'),'delivery_receipts':counts('delivery'),'worker_age_seconds':round(time.time()-row['value'],1) if row else None}
    def purge(self,days=30):
        # Keep message IDs for deduplication; erase old retained payloads and abandoned session data.
        cutoff=time.time()-days*86400
        with self.db() as c:
            c.execute("UPDATE inbox SET body='',reply=NULL WHERE received<? AND status IN ('sent','delivery_uncertain')",(cutoff,))
            c.execute("DELETE FROM sessions WHERE sender NOT IN (SELECT sender FROM inbox WHERE received>=? OR status IN ('pending','processing','ready','sending'))",(cutoff,))
            c.execute('DELETE FROM delivery WHERE updated<?',(cutoff,))
