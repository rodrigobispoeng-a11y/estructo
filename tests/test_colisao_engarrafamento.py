"""P.4f: engarrafamento proposto nas emendas por traspasse de pilares (`propostas._engarrafar`, D-389).

Oráculo à mão com o P39 de `test_pilar_desenho` (30 × 14, 4 φ10 CA-50, estribo φ5 CA-60, lances TER 0–3,35,
COB1 3,35–6,50, COB2 6,50–8,40; colocação 3D do P.4e3d, D-388):
- emenda N1 × N3 no pé do COB1: N3 começa em 3,35 no mesmo eixo da N1 (canto (±0,114268; ±0,034268)), C1;
- afastamento e = (10 + 10)/2 = 10 mm (barras encostadas: emenda por contato);
- desvio 1:6 (D-389): 6 · 10 = 60 mm de comprimento, θ = atan(1/6) = 9,4623°;
- raio de dobra no eixo da φ10 CA-50: pino 5φ = 50 mm (9.4.2.3) → r = 25 + 5 = 30 mm; r · tg(θ/2) = 30 · 0,082763 =
  2,483 mm; o desvio termina m = ⌈10 + 2,483⌉ = 13 mm antes do início da N3: em 3,35 − 0,013 = 3,337, e começa em
  3,337 − 0,060 = 3,277;
- para dentro: o canto (0,114268; 0,034268) fica a 0,035732 das duas faces (x = 0,15 e y = 0,07), então anda na
  bissetriz (−1; −1)/√2, 10 mm: (0,107197; 0,027197) até o topo da N1 (3,75). Nenhum estribo do TER (0,0275 + 0,12k:
  3,2675) a menos de r·tg(θ/2) + 2 mm + ø5/2 = 6,98 mm de 3,277 (9,5 mm): o desvio fica onde está;
- depois de aceitar as 8 propostas (N1 × N3 e N3 × N4), nenhuma interpenetração; as emendas ficam como contato
  declarado; desfazer volta as barras e tira só os contatos que o aceite pôs.
"""
import math

import pytest

from estructo.colisao import colocacao as co
from estructo.colisao import ocorrencias as oc
from estructo.colisao import propostas as pr
from test_pilar_desenho import _doc

D = 0.0075 - 0.0025 / math.sqrt(2.0) - 0.005
XC, YC = 0.115 - D, 0.035 - D


@pytest.fixture(autouse=True)
def _emendas_no_mesmo_eixo(monkeypatch):
    # oráculos do 3D com as emendas no mesmo eixo, como o desenho (P.4e3d, D-388); desde 05/12/2026 o 3D as entrega
    # engarrafadas (`colocacao.EMENDA_ENGARRAFADA`, test_colisao_pilar_emenda_engarrafada)
    monkeypatch.setattr(co, "EMENDA_ENGARRAFADA", False)


def _sessao():
    col = co.do_documento(_doc()[2])
    return pr.SessaoColisao(list(col.barras), list(col.hospedeiros), tuple(col.contatos)), col


def test_proposta_de_engarrafamento_a_mao():
    s, _col = _sessao()
    props = {item.ids: p for item, p in s.pendentes() if item.classe == "C1"}
    assert len(props) == 8 and all(p.codigo == "engarrafar" for p in props.values())
    n1 = next(i for i in props if i[0].startswith("N1#") and
              next(b for b in s.barras if b.id == i[0]).pontos[1][:2] == pytest.approx((XC, YC)))
    p = props[n1]
    antes, depois = p.mudancas[0]
    assert antes.id == n1[0] and p.contatos == (frozenset(n1),)
    w = (-1.0 / math.sqrt(2.0), -1.0 / math.sqrt(2.0))
    g = 0.20 / math.sqrt(2.0)
    esperado = [(XC + g, YC + g, -0.35), (XC, YC, -0.35), (XC, YC, 3.277),
                (XC + 0.010 * w[0], YC + 0.010 * w[1], 3.337), (XC + 0.010 * w[0], YC + 0.010 * w[1], 3.75)]
    assert [c for q in depois.pontos for c in q] == pytest.approx([c for q in esperado for c in q], abs=1e-9)
    assert (XC + 0.010 * w[0], YC + 0.010 * w[1]) == pytest.approx((0.107197, 0.027197), abs=1e-6)
    assert "10 mm" in p.descricao and "13 mm" in p.descricao and p.comando == "colisao.engarrafar_emenda"


def test_aceitar_resolve_as_emendas_e_desfazer_volta():
    s, col = _sessao()
    originais = list(s.barras)
    pend = s.pendentes()
    s.aceitar([k for k, (item, p) in enumerate(pend) if p.codigo == "engarrafar"])
    graves = [o for o in oc.verificar(s.barras, s.hospedeiros, s.contatos) if o.severidade != "leve"]
    assert graves == []
    assert len(s.contatos) == len(col.contatos) + 8
    assert s.desfazer()
    assert s.barras == originais and set(s.contatos) == set(col.contatos)


def test_barras_cruzadas_nao_sao_emenda():
    """Duas barras que se cruzam (não paralelas) ou paralelas lado a lado sem uma começar dentro da outra: a proposta
    continua a de deslocar (o engarrafamento é só para o traspasse no mesmo eixo)."""
    from estructo.colisao import barra3d as b3
    a = b3.Barra3D("A#1", ((0.0, 0.0, 0.0), (0.0, 0.0, 2.0)), bitola=10.0)
    b = b3.Barra3D("B#1", ((-0.5, 0.0, 1.0), (0.5, 0.0, 1.0)), bitola=10.0)
    assert pr._engarrafar(a, b, []) is None
    c = b3.Barra3D("C#1", ((0.005, 0.0, -1.0), (0.005, 0.0, 3.0)), bitola=10.0)      # mais longa: nenhuma ponta dentro
    assert pr._engarrafar(a, c, []) is None
    # emenda de verdade, mas sem concreto em volta: sem lado para engarrafar, fica a proposta comum (deslocar)
    d = b3.Barra3D("D#1", ((0.0, 0.0, 1.5), (0.0, 0.0, 4.0)), bitola=10.0)
    assert pr._engarrafar(a, d, []) is None
    item = next(o for o in oc.verificar([a, d], [], ()) if o.classe == "C1")
    assert pr.propor(item, [a, d], []).codigo == "deslocar"


def _aceitar_engarrafar(col):
    s = pr.SessaoColisao(list(col.barras), list(col.hospedeiros), tuple(col.contatos))
    pend = s.pendentes()
    s.aceitar([k for k, (_i, p) in enumerate(pend) if p.codigo == "engarrafar"])
    return s


def test_intermediarias_com_grampo_saem_na_normal_da_face():
    """Dois lances 30 × 60 com 2 × 4 φ12,5 e grampos deitados (y = ±0,079167, ao lado das intermediárias em
    y = ±0,087917, x = ±0,11375). A intermediária de baixo sai na normal da face x = ±0,15 (não para o centro, que a
    levaria em y contra o grampo): x = ±(0,11375 − 0,013), y igual. Depois de aceitar as 8 propostas, nada grave."""
    from test_colisao_pilar import _armar
    from estructo.pilares import armacao as ar
    col = co.do_documento(_armar([ar.LanceArmacao("A", 0.0, 3.00, 0.30, 0.60, 8, 12.5, 5.0, 0.15, arranjo=(2, 4)),
                                  ar.LanceArmacao("B", 3.00, 6.00, 0.30, 0.60, 8, 12.5, 5.0, 0.15, arranjo=(2, 4))]))
    s = _aceitar_engarrafar(col)
    inter = [b for b in s.barras if b.papel == "longitudinal" and b.pontos[0][2] < 1.0
             and abs(abs(b.pontos[0][0]) - 0.11375) < 1e-9]
    assert len(inter) == 4
    for b in inter:
        x0, y0, _z = b.pontos[0]
        assert b.pontos[-1][:2] == pytest.approx((x0 - math.copysign(0.013, x0), y0), abs=1e-9)
    assert [o for o in oc.verificar(s.barras, s.hospedeiros, s.contatos) if o.severidade != "leve"] == []


def test_bitolas_diferentes_encostam_no_eixo_real_da_de_cima():
    """A 30 × 60 com 4 φ10 e B 30 × 60 com 4 φ16, estribo φ5: o canto de B (φ16, pino do estribo 15 mm < 16: sem
    assentamento) fica em (0,112; 0,262), 2,268 mm para dentro do de A (0,114268; 0,264268) nas duas direções. O alvo
    da barra de baixo é o eixo de cima + 13 mm na bissetriz: os eixos ficam a s = ⌈(10 + 16)/2⌉ = 13 mm (encostadas).
    Depois de aceitar, nada grave."""
    from test_colisao_pilar import _armar
    from estructo.pilares import armacao as ar
    col = co.do_documento(_armar([ar.LanceArmacao("A", 0.0, 3.00, 0.30, 0.60, 4, 10.0, 5.0, 0.12),
                                  ar.LanceArmacao("B", 3.00, 6.00, 0.30, 0.60, 4, 16.0, 5.0, 0.15)]))
    s = _aceitar_engarrafar(col)
    baixo = [b for b in s.barras if b.papel == "longitudinal" and b.bitola == 10.0]
    cima = [b for b in s.barras if b.papel == "longitudinal" and b.bitola == 16.0]
    assert len(baixo) == len(cima) == 4
    for b in baixo:
        c = min(cima, key=lambda c: math.dist(b.pontos[-1][:2], c.pontos[0][:2]))
        assert math.dist(b.pontos[-1][:2], c.pontos[0][:2]) == pytest.approx(0.013, abs=1e-9)
    assert [o for o in oc.verificar(s.barras, s.hospedeiros, s.contatos) if o.severidade != "leve"] == []
