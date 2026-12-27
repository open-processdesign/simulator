from test_unit_models import stage_column,solved
from test_units_t09 import q,st
def run(cas,z,P,package,settings,indirect):
    comps=[dict(id=k,name=k,cas=c) for k,c in zip('abc',cas)]
    f=100
    out=[]
    for j,(n,t,r,d) in enumerate(settings):
        feed=st(None,P,f/3.6,dict(zip('abc',z)),0)
        doc=stage_column(None,comps,{'in':feed},package,number_of_stages=q(n,'1'),feed_stage=q(t,'1'),reflux_ratio=q(r,'1'),top_rate=q(d/3.6,'mol/s'))
        v,s,_=solved(doc)
        out.append((v['reboiler_duty']/1000,v['condenser_duty']/1000))
        print(j,out[-1],[(p,x['molar_flow']['value']*3.6,x['mole_fractions']) for p,x in s.items()],flush=True)
        assert abs(sum(x['molar_flow']['value']*3.6 for x in s.values())-f)<1e-5
        x=s['top' if indirect else 'bottom']
        f=x['molar_flow']['value']*3.6
        z=[x['mole_fractions'][k] for k in 'abc']
    print('total',sum(a for a,b in out))
if __name__=='__main__':
    for i,settings in enumerate([[(31,15,5.1,32.38),(40,20,3.929,32.99)],[(31,11,2.194,65.99),(40,22,3.99,32.99)]]):
        run(['71-43-2','108-88-3','106-42-3'],[.33,.33,.34],1013250,'PR',settings,i)
