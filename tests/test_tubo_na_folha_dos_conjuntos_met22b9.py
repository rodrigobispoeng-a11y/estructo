"""MET.22b9: o tubo na folha dos conjuntos: o corte com a parede e as medidas dos rasgos."""
import math

import pytest
from shapely.geometry import Polygon

from estructo.aplicacoes import metalica_cena as mc
from estructo.aplicacoes import metalica_conjuntos as mj
from estructo.aplicacoes import metalica_desenho as md
from tools.bench.capturar_met21b import galpao


@pytest.fixture(scope="module")
def obra():
    p, e = galpao()
    return e, md.montar(e, p.criterios).o


def _marca(o, nome):
    return next(m for m in o.f.barras if m.marca == nome)


def _area(secao) -> float:
    return sum(Polygon(c, v).area for c, v in secao)


def test_o_corte_do_tubo_tem_so_a_parede():
    """Quadrado de 100 com parede de 5: 100² − 90² = 1900 mm². Redondo de 88,9 × 3: π·85,9·3 = 809,6 mm²."""
    quadrado = [(0, 0), (100, 0), (100, 100), (0, 100)]
    assert _area(mj.secao_cortada([quadrado], 5.0)) == pytest.approx(1900)
    redondo = [(44.45 * math.cos(k * math.pi / 180), 44.45 * math.sin(k * math.pi / 180)) for k in range(360)]
    assert _area(mj.secao_cortada([redondo], 3.0)) == pytest.approx(809.6, rel=0.001)


def test_o_perfil_aberto_continua_cheio_e_o_oco_do_arquivo_tambem_fica_oco():
    quadrado, dentro = [(0, 0), (100, 0), (100, 100), (0, 100)], [(5, 5), (95, 5), (95, 95), (5, 95)]
    assert _area(mj.secao_cortada([quadrado], 0.0)) == pytest.approx(10000)
    assert _area(mj.secao_cortada([dentro, quadrado], 5.0)) == pytest.approx(1900)


def test_rasgos_das_pontas(obra):
    """A chapa tem 9,5 mm e o rasgo 3 mm a mais; o cobre-solda do tubo de 88,9 é 1,5·88,9 → 135 mm."""
    _e, o = obra
    m = _marca(o, "CV1")
    rs = mc.rasgos_da_peca(m.peca)
    assert [(r.largura, r.s1 - r.s0, r.passante) for r in rs] == [(12.5, pytest.approx(135, abs=0.1), False)] * 2
    assert rs[0].s0 == pytest.approx(0, abs=0.1) and rs[1].s1 == pytest.approx(m.peca.comprimento, abs=0.1)
    assert mj._rasgos(rs, 1000.0) == ["RASGO NAS DUAS PONTAS, DE LADO A LADO DO TUBO, NO PLANO DA CHAPA DE NÓ: 12,5 × 135 mm"]
    assert mj._rasgos(rs[1:], 1000.0) == ["RASGO NA PONTA DIREITA, DE LADO A LADO DO TUBO, NO PLANO DA CHAPA DE NÓ: 12,5 × 135 mm"]


def test_rasgo_passante(obra):
    """CV5 vai de (0; 0) a (6; 3,845) m e cruza a outra a 90° menos o dobro do ângulo: sen θ = 2·6·3,845/(6² + 3,845²). A chapa de 118,9 mm pede 118,9/sen θ = 130,9 mm na
    face; para ela entrar, mais o que anda na parede de 3 mm, 3·cot θ = 1,4 mm, e a folga de 3 mm (D-3750). O meio fica no cruzamento, a metade do comprimento entre os nós."""
    _e, o = obra
    m = _marca(o, "CV5")
    r, = (r for r in mc.rasgos_da_peca(m.peca) if r.passante)
    cot = (36 - 3.845 ** 2) / (2 * 6 * 3.845)
    assert r.s1 - r.s0 == pytest.approx(118.9 * (36 + 3.845 ** 2) / (2 * 6 * 3.845) + 3 * cot + 3, abs=0.2)
    q = m.pecas[0]
    # a chapa entra inclinada: em cada parede, com o meio a 42,95 mm do eixo, o rasgo anda 42,95·cot θ para um lado, 19,76 mm
    assert r.outro - r.s0 == pytest.approx(2 * 42.95 * cot, abs=0.3) and cot * 42.95 == pytest.approx(19.76, abs=0.05)
    assert math.dist(q.ponto((r.outro + r.s1) / 2, 0, 0), (3000, q.ponto(0, 0, 0)[1], 1922.5)) < 0.2


def test_so_os_contraventamentos_em_tubo_tem_rasgo(obra):
    """As chapas de nó encostam nos pilares e nas vigas, sem rasgo neles."""
    _e, o = obra
    assert {m.marca for m in o.f.marcas if hasattr(m.peca, "elemento_id") and mc.rasgos_da_peca(m.peca)} == {f"CV{k}" for k in range(1, 7)}


def test_a_folha_traz_as_notas(obra):
    """No conjunto e na peça simples, que é a que vai para o corte do tubo."""
    p, e = galpao()
    docs = {d.nome: d for d in md.documentos(e, p.criterios)[0]}
    for d in (next(d for n, d in docs.items() if "CV5" in n), md.peca_simples(e, p.criterios, "CV5")):
        textos = " ".join(x.anotacao.texto for x in d.objetos if x.anotacao is not None and x.anotacao.texto)
        textos = " ".join(textos.split())
        assert "RASGO PASSANTE PARA A CHAPA DO CRUZAMENTO: 12,5 × 135 mm" in textos
        assert "POSIÇÃO DELE: DE 3091 A 3226 mm NUM LADO DO TUBO E DE 3130 A 3266 mm NO OUTRO" in textos
        assert "RASGO NAS DUAS PONTAS" in textos
