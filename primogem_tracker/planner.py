from datetime import date,timedelta
import random
PRIMOS_PER_PULL=160
def monday(day): return day-timedelta(days=day.weekday())
def make_plan(total,days,mode="random",spread=10):
    if days<1 or total<0: raise ValueError("Некорректные параметры")
    if mode=="equal":
        q,r=divmod(total,days); a=[q]*days
        for i in random.sample(range(days),r): a[i]+=1
        return a
    if days==1:return [total]
    mean=total/days
    lo=max(0,int(mean*(1-spread/100))); hi=max(lo,int(mean*(1+spread/100)))
    lo=min(lo,total//days); hi=max(hi,(total+days-1)//days)
    out=[]; left=total
    for i in range(days):
        slots=days-i-1
        mn=max(lo,left-slots*hi); mx=min(hi,left-slots*lo)
        v=left if not slots else random.randint(mn,mx)
        out.append(v); left-=v
    random.shuffle(out)
    return out
