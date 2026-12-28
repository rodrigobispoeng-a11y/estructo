"""MET.28r3 (D-4379): na ponta recortada com chapa de topo, a viga só continua além do corte quando há chapas na alma.

Oráculo: a mesma ligação com mais 3 m de viga na malha e sem a continuação, só com torção, para o cortante não fletir o trecho comprido."""
import math
from dataclasses import replace

import pytest
from test_ponta_recortada_reforcada_met28k import W31, W41, A, _sugerida
from test_torcao_da_viga_i_met28r import _alongar

from estructo.aco import ligacao_guardada as lgu
from estructo.aco import ligacao_mef as lm
from estructo.aco import ligacao_tipos as lt
from estructo.aco import secoes as se

W200 = "W 200 × 26,6"


def _analise(p: lt.Parametros, mais: float = 0.0, segue: bool | None = None) -> lm.Resultado:
    g = lt.montar(p)
    if mais:
        _alongar(g, mais)
    if segue is not None:
        g.extremos = [replace(x, segue=segue and not x.preso) for x in g.extremos]
    return lm.calcular(g, rigidez=False)


def _solda(r: lm.Resultado) -> float:
    return max(float(v.conferencia.aproveitamento) for v in r.verificacoes if v.conferencia.titulo.startswith("Solda de filete"))


@pytest.mark.parametrize("perfil, sobe", [(W41, 0.0), (W31, 0.0), (W41, 0.1), ("U", 0.0)])
def test_a_viga_so_segue_com_as_chapas_na_alma(perfil, sobe):
    p = _sugerida(W41 if perfil == "U" else perfil)
    viga = replace(p.viga, secao=se.secao_u(0.2, 0.075, 0.0085, 0.0115)) if perfil == "U" else p.viga
    p = lt.sugerir(lt.TOPO, replace(viga, sobe=sobe), lgu.barra("Viga de apoio", W41, A), apoio=lt.VIGA)
    p.casos = {"A": (0.0, 0.0, 0.0, 0.1, 0.0, 0.0)}
    assert any(lt._recortada(p))
    assert not any(x.segue for x in lt.montar(p).extremos)
    if perfil != "U":
        assert [x.segue for x in lt.montar(lt.com_reforco(p)).extremos if not x.preso] == [True]
    inteira = lt.sugerir(lt.TOPO, viga, lgu.barra("Pilar", W41, A)) if perfil == W41 else lt.sugerir(lt.TOPO, viga, p.pilar, apoio=lt.VIGA, desnivel=45.0 if perfil == W31 else 60.0)
    assert not any(lt._recortada(inteira))
    inteira.casos = p.casos
    assert [x.segue for x in lt.montar(inteira).extremos if not x.preso] == [True]


def test_com_as_chapas_a_solda_leva_o_mesmo_que_com_a_viga_comprida():
    """W 410 sem as duas mesas, T = 0,6 kN·m, elástico: 34 % com 3 m de viga; o trecho solto daria 15 %."""
    p = lt.com_reforco(_sugerida(t=0.6, vz=0.0))
    aqui, comprida, solto = _solda(_analise(p)), _solda(_analise(p, 3.0, False)), _solda(_analise(p, 0.0, False))
    assert aqui == pytest.approx(comprida, rel=0.08) and solto < 0.5 * comprida


@pytest.mark.lento
@pytest.mark.parametrize("perfil, t", [(W41, 2.76), (W200, 2.0), (W31, 3.2)])
def test_sem_as_chapas_o_trecho_solto_e_o_mais_severo(perfil, t):
    """A alma cede com menos torção do que com 3 m de viga: a favor da segurança. Com a continuação, a W 410 ficaria com 13 % a mais do que com a viga comprida."""
    p = _sugerida(perfil, t=t, vz=0.0)
    aqui, comprida = _analise(p).casos[0], _analise(p, 3.0, False).casos[0]
    assert "plástica" in aqui.parada and aqui.fator < comprida.fator < 1.0


@pytest.mark.lento
def test_as_chapas_de_200_nao_bastam_com_a_viga_comprida():
    """O caso do ajuste da MET.28k (W 200 × 26,6, T = 1,5 kN·m), só com a torção e 3 m de viga: a alma cede com as chapas de 200 mm e passa com as de 300."""
    p = replace(lt.com_reforco(_sugerida(W200, t=1.5, vz=0.0)), solda_alma=6 / math.sqrt(2))
    curtas, longas = (_analise(replace(p, reforco_comprimento=c), 3.0, False) for c in (200.0, 300.0))
    assert not curtas.ok and curtas.casos[0].fator < 0.97 and longas.ok


@pytest.mark.lento
def test_a_w410_com_chapas_leva_o_mesmo_que_com_a_viga_comprida():
    """Chapas de 6,3 mm, 200 mm além do recorte, T = 2,76 kN·m: 62 % da carga nos dois casos. O trecho solto dizia que passava, contra a segurança."""
    p = lt.com_reforco(_sugerida(vz=0.0))
    aqui, comprida, solto = (_analise(p, *q).casos[0].fator for q in ((), (3.0, False), (0.0, False)))
    assert aqui == pytest.approx(comprida, rel=0.05) and comprida < 0.7 and solto == 1.0
