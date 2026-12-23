import sqlite3
from datetime import date,datetime,timedelta
from .planner import monday,make_plan,PRIMOS_PER_PULL
class Store:
 def __init__(self,path):
  self.path=str(path)
  with self.db() as c:
   c.execute("CREATE TABLE IF NOT EXISTS state(k TEXT PRIMARY KEY,v TEXT NOT NULL)")
   c.execute("CREATE TABLE IF NOT EXISTS events(id INTEGER PRIMARY KEY,time TEXT,delta INTEGER,balance INTEGER,note TEXT)")
   c.execute("CREATE TABLE IF NOT EXISTS goals(week TEXT PRIMARY KEY,pulls INTEGER,spread INTEGER,mode TEXT,carry INTEGER)")
   c.execute("CREATE TABLE IF NOT EXISTS targets(week TEXT,day TEXT,target INTEGER,PRIMARY KEY(week,day))")
   with self.db() as c:
    columns={row[1] for row in c.execute("PRAGMA table_info(goals)").fetchall()}
    if "days" not in columns:c.execute("ALTER TABLE goals ADD COLUMN days INTEGER NOT NULL DEFAULT 7")
 def db(self):
  c=sqlite3.connect(self.path); c.execute("PRAGMA journal_mode=WAL"); return c
 def get(self,k,default=None):
  with self.db() as c:r=c.execute("SELECT v FROM state WHERE k=?",(k,)).fetchone()
  return r[0] if r else default
 def put(self,k,v):
  with self.db() as c:c.execute("INSERT INTO state VALUES(?,?) ON CONFLICT(k) DO UPDATE SET v=excluded.v",(k,str(v)))
 def balance(self): return int(self.get("balance","0"))
 def change(self,delta,note=""):
  old=self.balance(); new=max(0,old+int(delta)); d=new-old
  with self.db() as c:
   c.execute("INSERT INTO events(time,delta,balance,note) VALUES(?,?,?,?)",(datetime.now().isoformat(timespec="seconds"),d,new,note))
  self.put("balance",new); return new,d
 def set_balance(self,n): return self.change(int(n)-self.balance(),"Установка точного баланса")
 def goal(self,day=None):
  target=day or date.today()
  with self.db() as c:rows=c.execute("SELECT week,pulls,spread,mode,carry,days FROM goals ORDER BY week DESC").fetchall()
  for key,pulls,spread,mode,carry,days in rows:
   start=date.fromisoformat(key); period=days or 7
   if start<=target<start+timedelta(days=period):
    return dict(week=key,pulls=pulls,spread=spread,mode=mode,carry=bool(carry),days=period)
  return None
 def create_goal(self,pulls,spread,mode,carry,day=None,days=7):
  start=day or date.today(); key=start.isoformat()
  days=max(1,int(days))
  plan=make_plan(pulls*PRIMOS_PER_PULL,days,mode,spread)
  with self.db() as c:
   c.execute("INSERT OR REPLACE INTO goals VALUES(?,?,?,?,?,?)",(key,pulls,spread,mode,int(carry),days))
   c.execute("DELETE FROM targets WHERE week=?",(key,))
   for i,v in enumerate(plan):c.execute("INSERT INTO targets VALUES(?,?,?)",(key,(start+timedelta(days=i)).isoformat(),v))
  return self.goal(day)
 def daily(self,week):
  g=self.goal(date.fromisoformat(week))
  days=g["days"] if g else 7
  end=(date.fromisoformat(week)+timedelta(days=days)).isoformat()
  with self.db() as c: rows=c.execute("SELECT time,delta FROM events WHERE substr(time,1,10)>=? AND substr(time,1,10)<?",(week,end)).fetchall()
  out={}
  for t,d in rows:out[t[:10]]=out.get(t[:10],0)+d
  return out
 def targets_for(self,week):
  with self.db() as c:r=c.execute("SELECT day,target FROM targets WHERE week=? ORDER BY day",(week,)).fetchall()
  return dict(r)
 def rebalance(self,g,today):
  offset=(today-date.fromisoformat(g["week"])).days
  if not g["carry"] or offset<=0 or offset>=g["days"]:return
  marker=f"rebalance:{g['week']}:{today.isoformat()}"
  if self.get(marker)=="1":return
  actual=self.daily(g["week"]); start=date.fromisoformat(g["week"])
  earned=sum(actual.get((start+timedelta(days=i)).isoformat(),0) for i in range(offset))
  remaining=max(0,g["pulls"]*PRIMOS_PER_PULL-earned); count=g["days"]-offset
  plan=make_plan(remaining,count,g["mode"],g["spread"])
  with self.db() as c:
   for i,v in enumerate(plan):c.execute("UPDATE targets SET target=? WHERE week=? AND day=?",(v,g["week"],(today+timedelta(days=i)).isoformat()))
  self.put(marker,1)
 def summary(self):
  today=date.today(); g=self.goal(today)
  if not g:return None
  self.rebalance(g,today)
  actual=self.daily(g["week"]); target=self.targets_for(g["week"]); total=g["pulls"]*160; net=sum(actual.values())
  return g,actual,target,total,net
 def history(self):
  with self.db() as c:return c.execute("SELECT time,delta,balance,note FROM events ORDER BY id DESC").fetchall()
