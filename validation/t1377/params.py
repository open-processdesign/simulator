from run1377 import *
from opd_engine.adapters.reference import binary_parameter_table,Flowsheet
for p in ['PR','UNIQUAC','NRTL']:
 cas=['71-43-2','108-88-3','106-42-3'] if p=='PR' else ['64-17-5','71-23-8','71-36-3']
 doc=stage_column(None,[dict(id=k,name=k,cas=c) for k,c in zip('abc',cas)],{'in':st(None,101330,100/3.6,dict(zip('abc',[1/3]*3)),0)},p)
 print(p,[(a['i'],a['j'],a['value'],a['source']) for a in binary_parameter_table(Flowsheet.model_validate(doc))])
