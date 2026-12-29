from process import *
from equilibrium import defaults

demo=[[r[0],50,m,*map(float,r[1:]),1,1] for r,m in zip(map(str.split,defaults.splitlines()),[78.11,92.14])]
cases={
 'Benzene / toluene':demo,
 'Wankat 2-2':[[n,f,m,*(['']*8),k,1] for n,f,m,k in zip(['Propane','Butane','Pentane','Hexane'],[300,100,150,450],[44.1,58.12,72.15,86.18],[7,2.4,.8,.3])],
 'Smith–Van Ness 13.8':[[n,f,m,*(['']*8),p/110,1] for n,f,m,p in zip(['Acetone','Acetonitrile','Nitromethane'],[45,35,20],[58.08,41.05,61.04],[195.75,97.84,50.32])],
 'Three-phase illustration':[[n,f,m,*(['']*8),k,d] for n,f,m,k,d in zip(['A','B','C'],[40,30,30],[40,60,80],[.125,8,1],[.125,1,8])]
}
def benchmark(name):
    if name=='Wankat 2-1':
        y=lambda x:.5089+(x-.1661)*(.5445-.5089)/(.2337-.1661)
        x=brentq(lambda x:x+2*y(x)-1.2,.1661,.2337)
        return [('Ethanol liquid x',x,.17),('Ethanol vapor y',y(x),.52)]
    if name=='Wankat 2-4':
        i=FlashDrumInputs(74503*.45359237/3600,80034*.45359237/3600,3.14,696,DrumOrientation.VERTICAL,k_factor=.4433*.3048,margin=1)
        d=size_flash_drum(i).diameter_from_vapor_m/.3048
        return [('Vapor area ft²',math.pi*d*d/4,16.047),('Diameter ft (printed diameter conflicts with area)',d,4.01)]
    if name=='Wankat 2-3':
        # Check the published outlet material balance independently of energy data.
        v=1500*(.2-.0108)/(.7531-.0108)
        return [('Methane balance V kmol/h (rounded x,y only, no energy test)',v,382.3)]
    rows=cases[name]
    z=norm(np.array([r[1] for r in rows]))
    return [('V/F',split(z,[r[11] for r in rows])[0],.51 if name=='Wankat 2-2' else .7364)]
