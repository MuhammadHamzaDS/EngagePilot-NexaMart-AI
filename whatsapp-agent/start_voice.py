from pathlib import Path
import os,sys,logging
from dotenv import load_dotenv
base=Path(__file__).resolve().parent
old=Path(r'D:\whatsupp_agent\NexaMart-WhatsApp-Agent-Pro-V3')
if not (old/'.env').is_file(): sys.exit('D drive V3 .env not found')
os.chdir(old)
sys.path.insert(0,str(base))
load_dotenv(old/'.env',override=True)
os.environ['PYTHON_DOTENV_DISABLED']='1'
from app.config import Config
c=Config.load()
c.validate()
logging.getLogger('httpx').setLevel(logging.WARNING)
logging.getLogger('httpcore').setLevel(logging.WARNING)
if sys.argv[1]=='check':
    import httpx
    import app.worker, app.main
    from app.voice_notes import model
    model()
    print('LOCAL MODEL OK')
    try:
        r=httpx.get('https://graph.facebook.com/'+c.graph_version+'/'+c.phone_id,params={'fields':'id'},headers={'Authorization':'Bearer '+c.wa_token},timeout=15)
        print('META PHONE CHECK HTTP',r.status_code)
        if not r.is_success:sys.exit('Check D drive V3 access token, phone ID and permissions.')
    except httpx.HTTPError as e: sys.exit('Meta connection error: '+type(e).__name__)
elif sys.argv[1]=='web':
    import uvicorn
    from app.main import app
    uvicorn.run(app,host='127.0.0.1',port=8002,access_log=False)
elif sys.argv[1]=='worker':
    from app.voice_notes import model
    from app.worker import main
    model()
    main()
