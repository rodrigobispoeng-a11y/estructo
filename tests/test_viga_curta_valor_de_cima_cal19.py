"""CAL.19 (24/12/2026): viga muito curta com duas filas de barras de cima com gancho (V125 e V134 da OBRA-2). O «C=…» da
chamada em duas linhas da fila de fora caía sobre o valor do trecho reto da fila de dentro, que não tinha para onde andar.
Agora as filas de fora sobem até o texto ficar livre; com lugar ao longo da barra, o espaço entre as filas não muda.

Oráculo à mão (cm de papel, texto de 0,2): da barra de dentro ao topo do valor, 0,1 + 0,2 = 0,3; da barra de fora à base do
«C=…», 0,65; com 0,1 (1 mm) entre os textos, 0,65 + 0,1 + 0,3 = 1,05 entre as filas, no lugar de 0,90."""
from dataclasses import replace

import pytest

from estructo.aplicacoes import viga_desenho as vd
from estructo.desenho import colisao_textos as ct
from estructo.desenho import fonte_romans as fr
from estructo.vigas import armacao as am
from estructo.vigas import dimensionamento as dm
from estructo.vigas.esforcos import DIGITADO, EsforcoViga
from tests.test_barra_de_baixo_no_degrau_d2705 import _barra, _biapoiada, _par, _viga


def _filas(vao, dentro=None):
    """Duas barras de cima com ganchos nas duas pontas: a de fora em toda a viga e a de dentro no trecho `dentro`."""
    res = dm.dimensionar_viga(_viga([0.0, vao]), EsforcoViga("V1", DIGITADO, (_biapoiada(24.0, vao),)), _par())
    a, b = dentro or (0.0, vao)
    fora = replace(_barra(2, -0.075, vao + 0.075, phi=8.0), face=am.SUPERIOR, gancho_e=20.0, gancho_d=20.0)
    curta = replace(_barra(3, a, b, phi=10.0), face=am.SUPERIOR, gancho_e=25.0, gancho_d=25.0)
    baixo = _barra(2, -0.075, vao + 0.075, phi=8.0)
    arm = am.ArmacaoViga("V1", [fora, curta, baixo], [], [], [], [], "50A", "60A")
    arm.numerar()
    doc = vd.documento(res, arm, "V1")
    v = vd._Viga(res, arm)
    v.rebatidas()
    ys = {id(b): y for b, y, _cima in v._pontas}
    return doc, ys[id(fora)] - ys[id(curta)], curta


def _batidas(doc, curta):
    valor = f"«{round(curta.reto)}»"
    return [c for c in ct.colisoes(doc, largura=fr.largura_do_texto) if valor in c and "C=" in c]


def test_viga_curta_o_valor_fica_livre_da_chamada():
    """Vão de 1,0 m. Abaixo disso a chamada vai para cima da barra (CAL.21, `test_viga_curta_chamada_acima_cal21.py`)."""
    doc, passo, curta = _filas(1.0)
    assert passo == pytest.approx(1.05, abs=1e-9)
    assert _batidas(doc, curta) == []


def test_com_lugar_na_barra_as_filas_nao_se_afastam():
    doc, passo, curta = _filas(5.0)
    assert passo == pytest.approx(0.90, abs=1e-9)
    assert _batidas(doc, curta) == []
