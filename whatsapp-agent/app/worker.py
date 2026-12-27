import time,logging,os
from urllib.parse import urlsplit,quote

# WA_IMAGE_DISPATCH: product photos use the existing outgoing queue.
def send_outgoing(wa,engine,out):
    path=out.get('image_path') or ''
    origin=os.environ.get('NEXAMART_PUBLIC_MEDIA_ORIGIN','').strip().rstrip('/')
    parsed=urlsplit(origin)

    valid_origin=(
        parsed.scheme=='https'
        and bool(parsed.hostname)
        and not parsed.username
        and not parsed.password
        and parsed.path in ('','/')
        and not parsed.query
        and not parsed.fragment
    )

    valid_path=(
        path.startswith('/media/products/')
        and '..' not in path.split('/')
        and not urlsplit(path).query
        and not urlsplit(path).fragment
        and not path.startswith('//')
    )

    if valid_origin and valid_path:
        image_url=origin+quote(path,safe='/%')
        caption=out['reply'] or ''
        local_url=engine.config.store_url.rstrip('/')+path

        if caption.endswith(local_url):
            caption=caption[:-len(local_url)].rstrip()

        if len(caption)>1024:
            caption=caption[:1000].rstrip()+'...'

        return wa.send_image(
            out['sender'],
            image_url,
            caption=caption,
        )

    return wa.send(out['sender'],out['reply'])

from .config import Config
from .inbox import Inbox
from .store import Store,StoreError
from .engine import Engine
from .whatsapp import WhatsApp
from .lifecycle import poll,deliver,retryable,poll_ticket_notices,deliver_ticket_notice
from .ticket_sync import sync_ticket_results

def tick(inbox,engine,wa):
    out=inbox.outgoing()
    if out:
        try:
            if out.get('reply_customer'):
                try:current=engine.store.identity(out['sender'])
                except StoreError:
                    inbox.send_result(out['id'],False,retry=True);return True
                if current!=out['reply_customer']:
                    # Never leak a previous linked account's private reply after unlink/relink.
                    inbox.send_result(out['id'],False,suppressed=True);return True
            provider=send_outgoing(wa,engine,out);inbox.send_result(out['id'],True,provider)
        except Exception as e:inbox.send_result(out['id'],False,retry=retryable(e));logging.warning('Message submission failed; see local metrics.')
        return True
    event=inbox.claim()
    if not event:return False
    state=inbox.state(event['sender'])
    try:
        if event['body'].startswith('[ZP_AUDIO:'):
            from .voice_notes import voice_reply
            reply=voice_reply(wa,engine,event,state)
        elif event['body']=='[UNSUPPORTED_MESSAGE]':
            reply='Please send a text message or short voice note.'
        else:reply=engine.reply(event['sender'],event['body'],state)
    except StoreError as e:
        # Retain pre-existing persisted confirmation and reset other incomplete flows; never replay a write automatically.
        state=inbox.state(event['sender'])
        if (state.get('flow') or {}).get('kind')!='confirm_order':state.pop('flow',None)
        reply='NexaMart could not complete or verify that request. Check your cart/orders/tickets before repeating a change. Try again later or contact support.'
        logging.warning('Store request failed (%s)',e.status)
    except Exception:
        state=inbox.state(event['sender'])
        if (state.get('flow') or {}).get('kind')!='confirm_order':state.pop('flow',None)
        reply='Could not verify this request. Check NexaMart before repeating any change.'
        logging.warning('Unexpected processing error (details suppressed to protect customer data).')
    inbox.finish(event,state,reply);return True

def main():
    logging.basicConfig(level=logging.INFO,format='%(levelname)s %(message)s')
    c=Config.load();c.validate();i=Inbox(c.db);s=Store(c);w=WhatsApp(c);e=Engine(s,c)
    # Lock one worker per database with exclusive OS file lock; works on Windows/Linux.
    lock=open(c.db+'.worker.lock','a+b');lock.seek(0);lock.write(b'0');lock.flush();lock.seek(0)
    try:
        import msvcrt
        msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
    except ImportError:
        import fcntl
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    try:
        logging.info('Worker running. Only one worker is supported.')
        i.recover();last_poll=0;last_purge=0;last_ticket_poll=0;last_ticket_sync=0
        while True:
            now=time.monotonic();i.heartbeat()
            if now-last_purge>3600 or not last_purge:i.purge();last_purge=now
            if c.lifecycle_template and (now-last_poll>15 or not last_poll):
                last_poll=now
                try:poll(i,s)
                except StoreError:logging.warning('Lifecycle poll failed; will retry.')
            # NEXAMART_COMPLAINT_WORKER_INTEGRATION
            # Default OFF until Meta approves the utility template.
            complaint_enabled = os.getenv(
                "WHATSAPP_COMPLAINT_NOTIFICATIONS_ENABLED",
                "false"
            ).strip().lower() == "true"

            complaint_template = os.getenv(
                "WHATSAPP_COMPLAINT_TEMPLATE", ""
            ).strip()

            complaint_ready = (
                complaint_enabled
                and complaint_template == "nexamart_complaint_status"
            )

            if complaint_ready and (
                now - last_ticket_poll > 15 or not last_ticket_poll
            ):
                last_ticket_poll = now
                try:
                    poll_ticket_notices(i, s)
                except StoreError:
                    logging.warning(
                        "Complaint notification poll failed; will retry."
                    )

            # NEXAMART_TICKET_SYNC_WORKER_V1
            # Reconcile saved outcomes only. Never resend WhatsApp.
            if now - last_ticket_sync >= 15 or not last_ticket_sync:
                last_ticket_sync = now
                try:
                    sync_ticket_results(i, s)
                except Exception:
                    logging.exception(
                        "Ticket result synchronization failed"
                    )

            worked=tick(i,e,w)

            if complaint_ready:
                worked = deliver_ticket_notice(
                    i, s, w, complaint_template
                ) or worked
            if c.lifecycle_template:worked=deliver(i,s,w,c) or worked
            if not worked:time.sleep(.4)
    except KeyboardInterrupt:pass
    finally:s.close();w.close();lock.close()
if __name__=='__main__':main()
