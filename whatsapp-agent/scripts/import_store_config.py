"""Copy values locally from existing backend .env, without printing tokens."""
import argparse
from pathlib import Path
from dotenv import dotenv_values,set_key
from uuid import UUID

def main():
    p=argparse.ArgumentParser();p.add_argument('backend',help='Path to existing Django backend folder');p.add_argument('--url',default='http://127.0.0.1:8001');p.add_argument('--account-url',default='http://127.0.0.1:5173/account');args=p.parse_args()
    env=Path(args.backend)/'.env'
    if not env.is_file():raise SystemExit('Existing Django backend .env not found.')
    source=dotenv_values(env);token=source.get('ENGAGEPILOT_API_TOKEN');cid=source.get('ENGAGEPILOT_CONNECTION_ID')
    if not token or not cid:raise SystemExit('Backend ENGAGEPILOT_API_TOKEN / ENGAGEPILOT_CONNECTION_ID missing. Configure privately first.')
    UUID(cid)
    target=Path('.env')
    if not target.exists():target.write_text(Path('.env.example').read_text(encoding='utf-8'),encoding='utf-8')
    for k,v in {'NEXAMART_URL':args.url,'NEXAMART_ACCOUNT_URL':args.account_url,'NEXAMART_TOKEN':token,'NEXAMART_CONNECTION_ID':cid}.items():set_key(str(target),k,v)
    print('NexaMart connection values copied privately. Existing backend was not modified.')
if __name__=='__main__':main()
