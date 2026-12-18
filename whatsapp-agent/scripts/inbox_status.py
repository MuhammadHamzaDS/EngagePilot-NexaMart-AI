from app.config import Config
from app.inbox import Inbox
if __name__=='__main__':print(Inbox(Config.load().db).counts())
