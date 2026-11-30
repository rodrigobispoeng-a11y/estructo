"""W.6 (23/11/2026): tabela de protensão e resumo de protensão da prancha (`estructo/protensao/tabela.py`).

Oráculos à mão:
- alongamento de uma cordoalha com força constante: Δ = P·L / (Ep·Ap) (Hooke); P = 150 kN, L = 10 m, Ep = 200 000 MPa,
  Ap = 0,987 cm² → Ep·Ap = 19 740 kN → Δ = 1 500 / 19 740 m = 75,99 mm;
- protensão nas duas pontas com força em V simétrica: cada ponta alonga a metade;
- resumo: 102 m de monocordoalha × 0,890 kgf/m = 90,8 kgf (91) e + 4 % = 94,4 kgf (94), as contas do resumo de
  protensão do TQS (D-533).
"""
from __future__ import annotations

from types import SimpleNamespace

import numpy as np
import pytest

from estructo.protensao import tabela as tb


def _dim(p, ativa="ini", L=10.0):
    x = np.linspace(0.0, L, len(p))
    par = SimpleNamespace(ep=200_000.0, ap=0.987, ativa=ativa)
    return SimpleNamespace(par=par, x=x, perdas=SimpleNamespace(x=x, p_atrito=np.asarray(p, float)))


def test_alongamento_com_forca_constante():
    ini, fim = tb.alongamentos(_dim([150.0] * 11))
    assert ini == pytest.approx(150.0 * 10.0 / 19_740.0 * 1000.0) == pytest.approx(75.99, abs=0.01)
    assert fim == 0.0
    ini, fim = tb.alongamentos(_dim([150.0] * 11, "fim"))
    assert (ini, fim) == (0.0, pytest.approx(75.99, abs=0.01))


def test_alongamento_nas_duas_pontas_divide_no_encontro():
    p = [150.0 - 2.0 * min(i, 10 - i) for i in range(11)]     # V simétrico, mínimo no meio
    ini, fim = tb.alongamentos(_dim(p, "ambas"))
    total = np.trapezoid(p, np.linspace(0, 10, 11)) / 19_740.0 * 1000.0
    assert ini == pytest.approx(fim) == pytest.approx(total / 2)


def test_resumo_peso_e_acrescimo():
    linhas = [tb.LinhaCabo("C1", 2, 12.7, 2, 6.9, 27.8, 4, 4, 0, 0, 41),
              tb.LinhaCabo("C2", 2, 12.7, 2, 6.5, 26.0, 4, 4, 0, 0, 37),
              tb.LinhaCabo("C3", 2, 12.7, 2, 12.0, 48.2, 4, 4, 0, 0, 77)]
    (r,) = tb.resumo(linhas)
    assert r.comprimento == pytest.approx(102.0)
    assert round(r.peso) == 91 and round(r.peso_acrescido) == 94
    assert (r.ativas, r.passivas, r.intermediarias) == (12, 12, 0)


@pytest.fixture(scope="module")
def protendida():
    from estructo.protensao import desenho as pdes
    from estructo.protensao import processamento as pp
    from estructo.vigas import processamento as pr
    from test_protensao_w1_processamento import _caso
    proj, ed, ter, v = _caso()
    v.b = 0.35
    proc = pr.resolver_grelha(proj, ed, ter.id)
    pp.processar_protendidas(proj, ed, proc)
    vp = proc.vigas[v.id]
    return proj, ed, v, vp, pdes.documento(vp, v)


def test_linha_do_cabo_da_viga_detalhada(protendida):
    """Uma ancoragem por cordoalha em cada ponta (ativa no início, passiva no fim, o padrão do VigaCalc); comprimento
    médio = comprimento desenvolvido entre as faces + 0,90 m da ponta ativa (decisão de 23/11/2026); alongamento só na ponta ativa, entre o
    do cabo reto (Hooke com Pi) e o da força mínima."""
    *_, vp, doc = protendida
    (d,) = doc.aplicacao["protensao"]["tabela"]
    l = tb.LinhaCabo(**d)
    r = vp.protensao.dimensionamento
    n = int(r.n)
    assert (l.cabo, l.cordoalhas, l.quantidade, l.massa_linear) == ("C1", n, 1, 0.890)
    assert (l.ativas, l.passivas, l.intermediarias) == (n, n, 0)
    assert 10.0 + tb.PONTA_PROTENSAO <= l.unitario <= 10.6 + tb.PONTA_PROTENSAO
    assert l.total == pytest.approx(l.unitario * n, abs=0.1 * n)
    rig = r.par.ep * r.par.ap / 10.0
    comp = float(r.x[-1] - r.x[0])
    assert l.along_fim == 0
    assert min(r.perdas.p_atrito) * comp / rig * 1000 - 1 <= l.along_ini <= r.par.pi * (comp + 0.5) / rig * 1000 + 1


def test_tabela_de_protensao_na_prancha(protendida):
    """A prancha com a viga protendida leva a tabela e o resumo de protensão abaixo do resumo de aço (só na prancha)."""
    from estructo.desenho import folha as fl
    from estructo.desenho import relacao_prancha as rp
    from estructo.modelo import Folha
    from estructo.modelo import comandos as cm
    proj, ed, v, vp, doc = protendida
    ed.folhas.append(Folha("Vigas", "Armação de vigas protendidas", "A1"))
    h = cm.Historico(proj)
    h.executar(fl.documento_no_projeto(ed, doc))
    h.executar(fl.inserir_vista(ed, ed.folhas[-1].id, doc.id))
    d = rp.desenho(ed, ed.folhas[-1])
    textos = [t.texto for t in d.textos]
    for t in ("RESUMO DE AÇO", "PROTENSÃO: AÇO CP190 RB 12.7", "RESUMO DE PROTENSÃO", "ALONG (mm)", "C1"):
        assert t in textos
    y_aco = min(t.pontos[0][1] for t in d.textos if t.texto == "RESUMO DE AÇO")
    y_prot = max(t.pontos[0][1] for t in d.textos if t.texto.startswith("PROTENSÃO: AÇO"))
    assert y_prot < y_aco
    assert "RESUMO DE PROTENSÃO" not in repr(doc.objetos)          # na tela (documento) não há tabela


def test_criterios_da_ponta_e_da_massa():
    """Critérios de 23/11/2026 (D-533): ponta para protensão de 0,90 m e massa de 0,890 kgf/m por padrão, valendo na
    linha da tabela; com a ponta de 1,50 m, cada ponta ativa leva 0,60 m a mais por cordoalha."""
    from estructo import criterios as cr
    assert cr.POR_CHAVE["protensao_ponta_protensao"].padrao == 0.90
    assert cr.POR_CHAVE["protensao_massa_cordoalha"].padrao == 0.890
    assert {"protensao_ponta_protensao", "protensao_massa_cordoalha"} <= set(cr.da_categoria("Vigas"))
    (r,) = tb.resumo([tb.LinhaCabo("C1", 2, 12.7, 1, 10.0, 20.0, 2, 2, 0, 70, 0, 1.0)])
    assert r.peso == pytest.approx(20.0) and r.massa_linear == 1.0


def test_ponta_do_criterio_no_comprimento(protendida):
    from estructo.protensao import desenho as pdes
    *_, v, vp, doc = protendida
    (base,) = doc.aplicacao["protensao"]["tabela"]
    (maior,) = pdes.documento(vp, v, ponta_protensao=1.50, massa_cordoalha=0.95).aplicacao["protensao"]["tabela"]
    assert maior["total"] - base["total"] == pytest.approx(0.60 * base["ativas"], abs=0.1)
    assert maior["massa_linear"] == 0.95
