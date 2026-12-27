"""Auditoria de 26/12: o corte do parafuso sem protensão cai com a pega acima de 5·db (NBR 8800:2024, 6.3.7). Contas à mão."""
import math

import pytest

from estructo.aco import ligacao_mef as lm
from estructo.aco import ligacao_tipos as lt
from estructo.aco import ligacoes as lg
from estructo.aco import secoes as se
from estructo.aco.materiais import aco

A325 = lg.classe("ASTM A325")


def test_um_por_cento_a_cada_milimetro_e_meio():
    """db = 12,7: até 63,5 mm nada muda; com 75 mm sobram 11,5 mm, 11,5/1,5 = 7,667 %."""
    ab = math.pi * 12.7 ** 2 / 4
    inteiro = 0.4 * ab * 825 / 1.35 / 1000
    assert lg.corte(1, 12.7, A325, pega=63.5).rd == pytest.approx(inteiro)
    assert lg.corte(1, 12.7, A325, pega=75.0).rd == pytest.approx(inteiro * (1 - 0.11500 / 1.5), rel=1e-6)
    assert lg.fator_da_pega(1000, 12.7) == 0.0
    # na interação, só a parcela do corte muda
    antes, depois = (lg.combinados(20, 20, 12.7, A325, pega=p).sd for p in (0, 75))
    t = (20 / lg.tracao(0, 12.7, A325).rd) ** 2
    assert depois - t == pytest.approx((antes - t) / (1 - 0.115 / 1.5) ** 2)


def _emenda(atrito: float) -> lm.Ligacao:
    v = lt.Barra("V1", se.secao_i(0.310, 0.165, 0.0058, 0.0097, 0.010), aco("ASTM A572 Gr. 50"))
    return lt.montar(lt.Parametros(tipo=lt.EMENDA_TOPO, viga=v, t_chapa=50, casos={"A": (0, 0, -30, 0, 10, 0)}, elemento=60,
                                   furos=lt.Furacao(16, "ASTM A325", posicoes=[(y, z) for z in (-90, 90) for y in (-50, 50)], atrito=atrito)))


def test_a_ligacao_le_a_pega_das_chapas():
    """Duas chapas de 50 mm e db = 16: pega 100, sobram 20 mm, 13,33 % a menos. Protendido, inteiro."""
    g = _emenda(0.0)
    assert lm.pega_livre(g, g.parafusos[0]) == pytest.approx(100.0, abs=1e-6)
    r = lm.calcular(g)
    rd = [x.conferencia.rd for x in r.verificacoes if x.conferencia.titulo == "Cisalhamento no parafuso"]
    assert rd == pytest.approx([0.4 * math.pi * 64 * 825 / 1.35 / 1000 * (1 - 0.2 / 1.5)] * len(rd)) and len(rd) == 4
    p = _emenda(0.30)
    assert lm.pega_livre(p, p.parafusos[0]) == 0.0


def test_parafuso_comum_nao_ganha_com_a_rosca_fora_do_plano():
    """6.3.3.2-a: vale em qualquer situação o coeficiente da rosca no plano."""
    comum = lg.classe("ASTM A307")
    assert lg.corte(1, 16, comum, rosca_no_plano=False).rd == lg.corte(1, 16, comum).rd
    assert lg.corte(1, 16, A325, rosca_no_plano=False).rd > lg.corte(1, 16, A325).rd
