import re,sys
class P:
    def __init__(s,t): s.t=t; s.i=0; s.n=len(t)
    def ws(s):
        t=s.t
        while s.i<s.n:
            c=t[s.i]
            if c in ' \t\r\n': s.i+=1
            elif t.startswith('--',s.i):
                if t.startswith('--[[',s.i): s.i=t.index(']]',s.i)+2
                else:
                    j=t.find('\n',s.i); s.i=s.n if j<0 else j+1
            else: break
    def val(s):
        s.ws(); t=s.t; c=t[s.i]
        if c=='{': return s.table()
        if c in '"\'':
            q=c; j=s.i+1; out=[]
            while t[j]!=q:
                if t[j]==chr(92): out.append(t[j+1]); j+=2
                else: out.append(t[j]); j+=1
            s.i=j+1; return ''.join(out)
        if t.startswith('[[',s.i):
            j=t.index(']]',s.i); v=t[s.i+2:j]; s.i=j+2; return v
        m=re.compile(r'-?0x[0-9a-fA-F]+|-?\d+\.?\d*(e-?\d+)?|nil|true|false').match(t,s.i)
        if not m: raise ValueError(t[s.i:s.i+40])
        s.i=m.end(); w=m.group(0)
        if w=='nil': return None
        if w=='true': return True
        if w=='false': return False
        return int(w,16) if 'x' in w else (float(w) if '.' in w or 'e' in w else int(w))
    def table(s):
        s.i+=1; arr={}; k=1
        while True:
            s.ws()
            if s.t[s.i]=='}': s.i+=1; return arr
            if s.t[s.i]=='[' and not s.t.startswith('[[',s.i):
                s.i+=1; key=s.val(); s.ws(); s.i+=1; s.ws(); s.i+=1; v=s.val(); arr[key]=v
            else:
                m=re.compile(r'([A-Za-z_]\w*)\s*=(?!=)').match(s.t,s.i)
                if m: s.i=m.end(); arr[m.group(1)]=s.val()
                else: arr[k]=s.val(); k+=1
            s.ws()
            if s.t[s.i] in ',;': s.i+=1
def load(path, marker):
    t=open(path,encoding='utf-8').read()
    j=t.index(marker); j=t.index('{',j)
    # find '[[' raw-string style? QuestieDB stores data as [[ return {...} ]]
    p=P(t); p.i=j; return p.table()
