"""Dry-run compatibility check + explicit backed-up file patch, never database migrations."""
import argparse,hashlib,json,shutil,sys,datetime
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
SOURCE=ROOT/'reference_store'/'ecommerce-web'/'backend'
def digest(p):return hashlib.sha256(p.read_bytes().replace(b'\r\n',b'\n')).hexdigest() if p.is_file() else None

def main():
    p=argparse.ArgumentParser();p.add_argument('backend',help='Existing Django backend path');p.add_argument('--apply',action='store_true');a=p.parse_args()
    target=Path(a.backend).resolve()
    if target==SOURCE.resolve() or not (target/'manage.py').is_file():raise SystemExit('Choose the actual existing NexaMart backend, not the reference.')
    manifest=json.loads((ROOT/'backend_patch_manifest.json').read_text());changes=[];conflicts=[]
    for item in manifest:
        name=item['path'];dest=target/name;current=digest(dest)
        if digest(SOURCE/name)!=item['after']:raise SystemExit('Patch source integrity failed: '+name)
        if current==item['after']:print('Already current:',name)
        elif current==item['before']:changes.append(name);print('Compatible:',name)
        else:conflicts.append(name);print('CONFLICT:',name)
    if conflicts:print('No files changed. Manually merge conflicts; do not overwrite source or reset DB.');return 1
    if not a.apply:print('Dry run complete. No files changed. Back up your database, review, then rerun with --apply.');return 0
    if not changes:print('No patch needed.');return 0
    backup=ROOT/'backups'/datetime.datetime.now().strftime('%Y%m%d-%H%M%S-%f');backup.mkdir(parents=True)
    for name in changes:
        dest=target/name
        if dest.exists():copy=backup/name;copy.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(dest,copy)
    (backup/'changed_files.json').write_text(json.dumps(changes,indent=2))
    for name in changes:
        dest=target/name;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(SOURCE/name,dest)
    print('Patched source files. Backups:',backup,'\nNo database changes. Review migrations and run isolated integration tests first.')
    return 0
if __name__=='__main__':sys.exit(main())
