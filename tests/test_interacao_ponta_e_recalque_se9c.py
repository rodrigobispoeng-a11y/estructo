"""SE.9c: a ponta da estaca em carga e o CRV da base pelo recalque estimado, contra os números medidos no SISEs (24/12/2026)."""
import numpy as np
import pytest

from estructo.fundacoes.estacas.calculadora import CamadaSolo
from estructo.fundacoes.estacas.fundacalc import parametros as pm
from estructo.fundacoes.interacao import padrao, profundas, rasas
from estructo.fundacoes.interacao.fonte import Fonte
from estructo.fundacoes.interacao.perfis import Perfil
from estructo.fundacoes.sapatas.sapatacalc import settlement as st

TF, KGF2, KGF3 = 9.80665, 98.0665, 9806.65
# strauss ø56: (solo, K em tf/m², α em %) de cada camada e o NSPT de cada metro; o indeslocável fica a 100 m
SOLOS = (("Areia 1", "Areia", 100.0, 1.4), ("Argila 2", "Argila", 23.0, 90.0), ("Areia 3", "Areia", 50.0, 60.0))
NSPT = (4, 6, 6, 8, 8, 7, 4)
# comprimento (m), carga (tf), recalque da ponta só pela ponta (cm), recalque da cabeça (cm) e CRV de cada metro (tf/m)
MEDIDAS = ((6, 350.0, 1.734, 15.599, (16.2, 24.4, 361.5, 483.3, 702.1, 679.1)),
           (2, 30.0, 4.205, 4.628, (54.6, 593.8)),
           (4, 145.0, 0.516, 4.818, (52.4, 79.0, 1172.6, 1733.8)),
           (2, 41.0, 6.158, 6.584, (38.4, 584.4)),
           (4, 100.0, 0.0, 3.136, (58.8, 88.6, 1315.4, 1759.8)))


def criterios(comprimento):
    par = padrao.parametros(0.56)
    par.solos.update({nome: {**par.solos[base], "K": k * TF / 1000.0, "alfa": alfa} for nome, base, k, alfa in SOLOS})
    par.tipos[pm.STRAUSS]["comp_min_m"] = 1.0
    par.indeslocavel_m = 100.0 - comprimento
    return par


def perfil():
    camadas = tuple(CamadaSolo(a, b, s[0]) for (a, b), s in zip(((0.0, 2.0), (2.0, 4.0), (4.0, 7.0)), SOLOS))
    return Perfil("SM", camadas, tuple((k + 1.0, float(n)) for k, n in enumerate(NSPT)))


@pytest.mark.parametrize("comprimento, carga, ponta, cabeca, crv", MEDIDAS)
def test_ponta_em_carga_como_no_sises(comprimento, carga, ponta, cabeca, crv):
    """O recalque que a ponta causa nela sai a 0,2 %; o da cabeça e as molas, a 1,5 %, a diferença do atrito em 30 fatias (D-2796)."""
    par = criterios(comprimento)
    f = Fonte(perfil(), pm.STRAUSS, 0.56, 0.0, comprimento, par=par)
    excesso = max(carga * TF - f.lateral, 0.0)
    assert 100.0 * f.recalques([0.0])[1][0] * excesso == pytest.approx(ponta, rel=2e-3)
    [e] = profundas.estacas_do_grupo(perfil(), pm.STRAUSS, 0.56, 0.0, comprimento, [(0.0, 0.0)], carga * TF, par=par)
    assert 100.0 * e.recalque == pytest.approx(cabeca, rel=0.015)
    assert [no.kz / TF for no in e.fuste.nos[1:]] == pytest.approx(crv, rel=0.015)


# E (tf/m²) de cada metro abaixo da base a 0,60 m, ν = 0,20, e o CRV (tf/m³) impresso ao fim de cada metro
E_232 = (490, 980, 980, 2450, 2450, 3430, 4900, 4900, 3920, 3920, 4410, 4900, 7350, 7350, 8330, 9800, 9800, 10780, 10780, 10290, 10780, 11270,
         11760, 11760, 12250, 12740)


@pytest.mark.parametrize("b, l, crv", [(3.3, 1.7, {1: 625, 2: 465, 3: 406, 4: 394, 10: 377, 26: 374}),
                                       (3.3, 1.2, {1: 660, 2: 514, 3: 459, 4: 448, 10: 432, 26: 429})])
def test_recalque_da_sapata_no_centro(b, l, crv, monkeypatch):
    """O recalque é o do centro da área flexível, somado camada a camada até o fim da sondagem: igual à listagem, no arredondamento dela."""
    for metros, esperado in crv.items():
        camadas = [st.CamadaSolo(0.6 + k, 1.6 + k, e * TF / 1000.0, 0.2, "") for k, e in enumerate(E_232[:metros])]
        monkeypatch.setattr(rasas, "camadas_elasticas", lambda *_a, c=camadas: (c, True))
        assert rasas.calcular(perfil(), b, l, 0.6, rasas.RECALQUE).kv / TF == pytest.approx(esperado, abs=0.6)


def test_nspt_do_fim_de_cada_metro_contado_da_base():
    """Base a 0,60 m: 1,60 m lê o NSPT dos 2 m, 2,60 o dos 3 m, e a camada muda aos 3 m, como na listagem (4, 4, 5, 5, 6). E = α·K·N."""
    n = (7, 4, 4, 5, 5, 6)
    p = Perfil("SP", (CamadaSolo(0.0, 3.0, "Argila siltosa"), CamadaSolo(3.0, 6.0, "Areia")), tuple((k + 1.0, float(v)) for k, v in enumerate(n)))
    camadas, rocha = rasas.camadas_elasticas(p, prof=0.6)
    assert not rocha and [round(c.base, 2) for c in camadas] == [1.6, 2.6, 3.6, 4.6, 5.6, 6.0]
    assert [c.es for c in camadas] == pytest.approx([7 * 0.2 * 4, 7 * 0.2 * 4, *(3 * 0.9 * v for v in (5, 5, 6, 6))])


def test_rocha_no_meio_do_metro_limita_o_solo():
    p = Perfil("SP", (CamadaSolo(0.0, 3.3, "Areia"), CamadaSolo(3.3, 9.0, pm.ROCHA_SA)), tuple((float(k), 10.0) for k in range(1, 10)))
    camadas, rocha = rasas.camadas_elasticas(p, prof=1.0)
    assert rocha and camadas[-1].base == pytest.approx(3.3) and np.all([c.descricao == "Areia" for c in camadas])
    with pytest.raises(ValueError, match="rocha"):
        rasas.calcular(p, 2.0, 2.0, 3.3, rasas.RECALQUE)
