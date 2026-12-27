from run1377 import run
import itertools
for pkg in ['UNIQUAC','NRTL']:
 for i,(ns,rs,ds) in enumerate([([91,98],[2.25,1.67],[33.503,32.99]),([93,88],[.90,1.87],[66.497,33.503])]):
  for e,x,y in itertools.product([.45,.55],[.4,.5,.6],[.4,.5,.6]):
   print('case',pkg,i,e,x,y,flush=True)
   try:run(['64-17-5','71-23-8','71-36-3'],[1/3]*3,101330,pkg,[(round(n*e)+2,1+round(round(n*e)*t),r,d) for n,t,r,d in zip(ns,[x,y],rs,ds)],i)
   except Exception as ex:print('error',str(ex)[:200])
