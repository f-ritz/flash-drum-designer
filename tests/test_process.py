from equilibrium import models
from cases import *
from dataclasses import replace
import pytest

def test_geometry():
    a=FlashDrumInputs(3.267,3.267,79.42,843.58)
    for level in [.2,.5,.8]:
        r=size_flash_drum(replace(a,level=level))
        assert r.liquid_height_m==pytest.approx(level*r.diameter_m)
        assert area_fraction(level)*math.pi*r.diameter_m**2/4*r.axial_length_m>=r.liquid_volumetric_flow_m3_s*300-1e-10
    with pytest.raises(ValueError):replace(a,margin=float('nan'))
    with pytest.raises(ValueError):size_flash_drum(replace(a,pressure_bar_gauge=150,use_gpsa_k_factor=True))

def test_references():
    for n in ['Wankat 2-1','Wankat 2-2','Wankat 2-3','Wankat 2-4','Smith–Van Ness 13.8']:
        _,a,b=benchmark(n)[0]
        assert a==pytest.approx(b,rel=.025 if n.endswith('2-1') else .004)

def test_energy():
    t,b,x,y,q=solve(demo,'Raoult','',368,1,'TP',0,330,0)
    assert solve(demo,'Raoult','',365,1,'Duty',q,330,0)[0]==pytest.approx(t)
    assert 'Iterations' in train(demo,'Raoult','',330,0,[('Flash',368,1)],.2)

@pytest.mark.parametrize('m',models)
def test_models(m):
    params={'NRTL':'0 0 .3','Wilson':'1 1','UNIQUAC':'1 1 1 1 1 1'}.get(m,'')
    t,b,x,y,q=solve(demo,m,params,368,1,'TP',0,330,0)
    assert 0<b<1 and np.allclose(b*y+(1-b)*x,.5)

def test_three_phase_balance():
    z=np.array([.4,.3,.3])
    k=np.array([.125,8.,1.])
    d=np.array([.125,1.,8.])
    b,x,y,h,u=three(z,k,d)
    assert np.allclose((1-b-h)*x+b*y+h*u,z)
    assert np.allclose([sum(phase) for phase in (x,y,u)],1)
    with pytest.raises(ValueError):three(z,k,k)

def test_switch_and_invalidation():
    from app import QApplication,FlashDrumWindow
    app=QApplication.instance() or QApplication([])
    window=FlashDrumWindow()
    window._on_calculate()
    original=window._last_inputs
    window.unit_system.setCurrentIndex(1)
    assert window._last_result is None and not window.export_button.isEnabled()
    for index in (1,0):
        window.unit_system.setCurrentIndex(index)
        new=window._build_inputs()
        for name in ('vapor_mass_flow_kg_s','liquid_mass_flow_kg_s','vapor_density_kg_m3','liquid_density_kg_m3','pressure_bar_gauge'):
            assert getattr(new,name)==pytest.approx(getattr(original,name),rel=1e-7)
    window.close()
