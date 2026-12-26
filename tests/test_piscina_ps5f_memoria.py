"""PS.5f: a memória da piscina no memorial. Oráculo: os números da memória são os do cálculo (σ no solo, flutuação,
armaduras, wk e cortante da piscina de teste) e a massa da armadura adotada é a da NBR 7480 à mão
(ø16: 1,578 kg/m; ø10: 0,617 kg/m, ρ·π·ø²/4 com ρ = 7850 kg/m³)."""
import math
import sys

import pytest

sys.path.insert(0, "tests")
from test_piscina_ps3_modelo import _edificio

from estructo import memoria as me
from estructo.aplicacoes import memorias as mm
from estructo.aplicacoes import piscina_desenho as pd
from estructo.aplicacoes import piscina_fundo_desenho as pf
from estructo.piscinas import armacao as ar
from estructo.piscinas import memoria_piscina as mpi
from estructo.piscinas import processamento as pp


@pytest.fixture(scope="module")
def calc():
    e, pav, pis = _edificio()
    return pp.calcular(None, e, pav, pis)


def test_verificacoes_com_os_numeros_do_calculo(calc):
    m = mpi.memoria(calc)
    vs = {v.nome: v for v in m.verificacoes()}
    smax, _c, _smin, _c2 = calc.pico_solo()
    v = vs["Tensão máxima no solo"]
    assert (v.solicitante, v.resistente) == (smax, calc.tensao_admissivel)
    d = calc.dimensionamento
    assert sum(1 for n in vs if n.startswith("Flexão ")) == len(d.armaduras)
    assert sum(1 for n in vs if n.startswith("Abertura de fissuras ")) == len(d.armaduras)
    assert sum(1 for n in vs if n.startswith("Cortante ")) == len(d.cortantes)
    a = d.armaduras[0]
    vf = next(x for n, x in vs.items() if n.startswith(f"Flexão {a.superficie} {a.direcao} {a.rotulo}"))
    assert vf.solicitante == max(a.as_elu, a.as_min, a.as_retracao) and vf.resistente == a.barra.area
    assert m.situacao == (me.ATENDE if calc.atende else me.NAO_ATENDE)


def test_massa_da_armadura_a_mao(calc):
    arm = ar.armar(calc)
    tab = next(b for s in mpi.memoria(calc, arm).secoes if s.titulo == "Armadura adotada" for b in s.blocos)
    linear = {16.0: 7850 * math.pi * 0.016 ** 2 / 4, 10.0: 7850 * math.pi * 0.010 ** 2 / 4}
    assert linear[16.0] == pytest.approx(1.578, abs=1e-3) and linear[10.0] == pytest.approx(0.617, abs=1e-3)
    esperado = sum(p.quantidade * p.comprimento / 100 * linear[p.diametro] for p in arm.posicoes)
    assert float(tab.total[-1].replace(",", ".")) == pytest.approx(esperado, abs=0.01 * len(arm.posicoes))


def test_memorial_le_a_memoria_do_detalhe_uma_vez(calc):
    """O memorial pega a memória do detalhe das paredes; as plantas do fundo não repetem a piscina."""
    doc = pd.documento(calc)
    m = mm.memoria_do_documento(doc)
    assert m is not None and m.elemento == "Piscina PIS1" and m.categoria == "Piscinas" and m.elemento_id == doc.id
    assert all(mm.memoria_do_documento(d) is None for d in pf.documentos(calc))
    assert me.Memoria.de_dict(m.para_dict()).verificacoes()
