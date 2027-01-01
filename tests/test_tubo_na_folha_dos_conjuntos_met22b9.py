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
    """A chapa tem 9,5 mm e o rasgo 3 mm a mais; o cobre-solda do tubo de 88,9 é 88,9 → 90 mm. No cruzamento a chapa acaba ali.
    No pé, os cantos redondos dela, em (85; 253,8) e (185; 188,8) mm, ficam a até 85·sen + 253,8·cos = 261,2 mm do ponto de trabalho (sen 0,5161 e cos 0,8565), e o tubo começa
    a 165: ela entra 96,2, e o rasgo é de 100."""
    _e, o = obra
    m = _marca(o, "CV.1")
    rs = mc.rasgos_da_peca(m.peca)
    assert [(r.largura, r.s1 - r.s0, r.passante) for r in rs] == [(12.5, pytest.approx(x, abs=0.1), False) for x in (100, 90)]
    assert rs[0].s0 == pytest.approx(0, abs=0.1) and rs[1].s1 == pytest.approx(m.peca.comprimento, abs=0.1)
    assert mj._rasgos(rs, 1000.0) == ["RASGO NA PONTA ESQUERDA, DE LADO A LADO DO TUBO, NO PLANO DA CHAPA DE NÓ: 12,5 × 100 mm",
                                      "RASGO NA PONTA DIREITA, DE LADO A LADO DO TUBO, NO PLANO DA CHAPA DE NÓ: 12,5 × 90 mm"]
    assert mj._rasgos(rs[1:], 1000.0) == ["RASGO NA PONTA DIREITA, DE LADO A LADO DO TUBO, NO PLANO DA CHAPA DE NÓ: 12,5 × 90 mm"]


def test_rasgo_passante(obra):
    """CV.4 vai de (0; 0,075) a (6; 3,69) m, sobe 3,615 e cruza a outra: sen θ = 2·6·3,615/(6² + 3,615²). A chapa de 120 mm pede 120/sen θ = 135,7 mm na
    face; para ela entrar, mais o que anda na parede de 3 mm, 3·cot θ = 1,6 mm, e a folga de 3 mm (D-3750). O meio fica no cruzamento, a metade do comprimento entre os nós."""
    _e, o = obra
    m = _marca(o, "CV.4")
    r, = (r for r in mc.rasgos_da_peca(m.peca) if r.passante)
    cot = (36 - 3.615 ** 2) / (2 * 6 * 3.615)
    assert r.s1 - r.s0 == pytest.approx(120 * (36 + 3.615 ** 2) / (2 * 6 * 3.615) + 3 * cot + 3, abs=0.2)
    q = m.pecas[0]
    # a chapa entra inclinada: em cada parede, com o meio a 42,95 mm do eixo, o rasgo anda 42,95·cot θ para um lado, 22,70 mm
    assert r.outro - r.s0 == pytest.approx(2 * 42.95 * cot, abs=0.3) and cot * 42.95 == pytest.approx(22.70, abs=0.05)
    assert math.dist(q.ponto((r.outro + r.s1) / 2, 0, 0), (3000, q.ponto(0, 0, 0)[1], 75 + 3615 / 2)) < 0.2


def test_so_os_contraventamentos_em_tubo_tem_rasgo(obra):
    """As chapas de nó encostam nos pilares e nas vigas, sem rasgo neles."""
    _e, o = obra
    assert {m.marca for m in o.f.marcas if hasattr(m.peca, "elemento_id") and mc.rasgos_da_peca(m.peca)} == {f"CV.{k}" for k in range(1, 6)}


def test_a_folha_traz_as_notas(obra):
    """No conjunto e na peça simples, que é a que vai para o corte do tubo. CV.4: 7004,9 mm entre os pontos de trabalho, com a ponta de cima, a da esquerda na folha, a 95; o meio
    fica a 7004,9/2 − 95 = 3407,4 mm dela, e cada rasgo de 140,3 mm a 22,7 mm dele, um para cada lado: de 3315 a 3455 e de 3360 a 3500."""
    p, e = galpao()
    docs = {d.nome: d for d in md.documentos(e, p.criterios)[0]}
    for d in (next(d for n, d in docs.items() if "CV.4" in n), md.peca_simples(e, p.criterios, "CV.4")):
        textos = " ".join(x.anotacao.texto for x in d.objetos if x.anotacao is not None and x.anotacao.texto)
        textos = " ".join(textos.split())
        assert "RASGO PASSANTE PARA A CHAPA DO CRUZAMENTO: 12,5 × 140 mm" in textos
        assert "POSIÇÃO DELE: DE 3315 A 3455 mm NUM LADO DO TUBO E DE 3360 A 3500 mm NO OUTRO" in textos
        assert "RASGO NA PONTA ESQUERDA" in textos and "RASGO NA PONTA DIREITA" in textos
