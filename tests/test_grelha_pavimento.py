"""K.3: gerador da grelha do pavimento (Modelo IV), docs/analise/MODELO-ANALITICO.md, seção 7.

Oráculos escritos à mão em cada teste, antes do código. Sem solver: só malha, conectividade, larguras tributárias,
seções, apoios e determinismo. Caso base: laje maciça de 4,00 × 2,50 m (eixos das vigas em x = 0 e 4, y = 0 e 2,5),
vigas 20 × 50, pilares 20 × 20 nos cantos, espessura 12 cm, malha de 1,00 m (critério) com origem (0, 0) e ângulo 0
(G5). As faces das vigas ficam em x = 0,1 e 3,9, y = 0,1 e 2,4.
"""
import math

import pytest

from estructo.analitico import grelha
from estructo.modelo import Criterio, Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el
from estructo.modelo import pavimento_tipo as pt

pytestmark = pytest.mark.usefixtures("viga_apoiada_rotula_antes_d2302", "ponta_equivalente_antes_d2303", "plastifica_face_ao_eixo")      # D-377: oráculos da regra anterior

TOL = 1e-9
GL_GRELHA = (False, False, True, True, True, False)


def _pilar(ed, nome, x, y, nasce, morre, b=0.20, h=0.20, **kw):
    p = el.Pilar(nome, x=x, y=y, nasce_pavimento_id=nasce.id, morre_pavimento_id=morre.id, **kw)
    el.converter_pilar_antigo(ed, p)   # D-590: montado na convenção antiga
    el.sincronizar_lances(ed, p)
    for lc in p.lances:
        lc.b, lc.h = b, h
    ed.pilares.append(p)
    return p


def _caso(espacamento=1.0, vigas=("V1", "V2", "V3", "V4"), pilares=True, tipo_laje="Maciça", plastifica=True):
    """plastifica=False desliga o G12 (K.3b) nos testes cujo oráculo é a malha sem os trechos sobre as vigas."""
    ed = Edificio("Grelha", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                       Pavimento("Cobertura", 3.0, 3.0, "Cobertura")])
    proj = Projeto(edificios=[ed])
    fund, cob = ed.pavimentos
    if espacamento is not None:
        proj.criterios.append(Criterio("grelha_espacamento_macica", espacamento, "edifício", ed.id))
    if not plastifica:
        proj.criterios.append(Criterio("grelha_plastifica_lajes_vigas", 0.0, "edifício", ed.id))
    if pilares:
        for i, (x, y) in enumerate(((0.0, 0.0), (4.0, 0.0), (4.0, 2.5), (0.0, 2.5)), start=1):
            _pilar(ed, f"P{i}", x, y, fund, fund)
    eixos = {"V1": [(0.0, 0.0), (4.0, 0.0)], "V2": [(0.0, 2.5), (4.0, 2.5)],
             "V3": [(0.0, 0.0), (0.0, 2.5)], "V4": [(4.0, 0.0), (4.0, 2.5)]}
    for nome in vigas:
        cob.vigas.append(el.Viga(nome, b=0.20, h=0.50, pontos=eixos[nome]))
    laje = el.Laje("L1", tipo=tipo_laje, contorno=[(0.0, 0.0), (4.0, 0.0), (4.0, 2.5), (0.0, 2.5)], espessura=0.12)
    cob.lajes.append(laje)
    return proj, ed, cob, laje


def _gerar(proj, ed, pav, k=1):
    return grelha.gerar(proj, ed, pav.id, k)


def _de_tipo(s, tipo):
    return [b for b in s.barras if b.tipo == tipo]


def _pontos(s, b):
    ni, nj = s.no(b.no_i), s.no(b.no_j)
    return (round(ni.x, 6), round(ni.y, 6)), (round(nj.x, 6), round(nj.y, 6))


def _direcao(s, b):
    (xa, ya), (xb, yb) = _pontos(s, b)
    return "x" if abs(yb - ya) < 1e-9 else ("y" if abs(xb - xa) < 1e-9 else "?")


def _grau(s):
    g = {}
    for b in s.barras:
        for n in (b.no_i, b.no_j):
            g[n] = g.get(n, 0) + 1
    return g


def _no_em(s, x, y):
    return [n for n in s.nos if abs(n.x - x) < 1e-6 and abs(n.y - y) < 1e-6]


def test_laje_retangular_malha_nos_e_barras():
    """Linhas da malha: x = 1, 2, 3 (x = 0 e 4 caem dentro das vigas V3 e V4 e saem) e y = 1, 2 (y = 0 e 2,5 nas
    vigas V1 e V2). Cada linha vai da face da viga até o eixo dela (prolongada). Linha em x: nós em y = 0, 1, 2, 2,5,
    3 barras × 3 linhas = 9; linha em y: nós em x = 0, 1, 2, 3, 4, 4 barras × 2 = 8. Barras de laje: 17.
    Vigas: V1 e V2 com nós em x = 0 (apoio), 1, 2, 3, 4 (apoio) → 4 barras cada; V3 e V4 com y = 0, 1, 2, 2,5 → 3
    cada. Barras de viga: 14. Nós: 6 cruzamentos internos + 3 + 3 + 2 + 2 nós de viga + 8 apoios (G7, uma mola por
    viga em cada pilar: 4 pilares × 2 vigas) = 24."""
    proj, ed, cob, laje = _caso(plastifica=False)
    s = _gerar(proj, ed, cob)
    assert s.erros == []
    lajes, vigas = _de_tipo(s, "grelha_laje"), _de_tipo(s, "grelha_viga")
    assert len(lajes) == 17 and len(vigas) == 14
    assert len(s.nos) == 24
    assert all(n.z == pytest.approx(3.0, abs=TOL) and n.gl_ativos == GL_GRELHA for n in s.nos)
    assert sorted({p[0][0] for b in lajes if _direcao(s, b) == "y" for p in [_pontos(s, b)]}) == [1.0, 2.0, 3.0]
    assert sorted({p[0][1] for b in lajes if _direcao(s, b) == "x" for p in [_pontos(s, b)]}) == [1.0, 2.0]
    comprimento = sum(math.dist(*_pontos(s, b)) for b in lajes)
    assert comprimento == pytest.approx(3 * 2.5 + 2 * 4.0, abs=1e-6)      # as linhas vão até os eixos das vigas
    assert sum(math.dist(*_pontos(s, b)) for b in vigas) == pytest.approx(2 * 4.0 + 2 * 2.5, abs=1e-6)
    assert all(o.elemento_id == laje.id for b in lajes for o in b.origem)


def test_larguras_tributarias_ate_o_bordo():
    """Largura = meio espaçamento de cada lado, ou a distância até o bordo (face da viga) quando não há outra linha
    antes dele (distância < espaçamento). x = 1: 0,9 até a face x = 0,1 + 0,5 = 1,4; x = 2: 1,0; x = 3: 1,4
    (soma 3,8 = 3,9 − 0,1). y = 1: 0,9 + 0,5 = 1,4; y = 2: 0,5 + 0,4 (face y = 2,4) = 0,9 (soma 2,3)."""
    proj, ed, cob, _laje = _caso()
    s = _gerar(proj, ed, cob)
    por_linha = {}
    for b in _de_tipo(s, "grelha_laje"):
        (xa, ya), _ = _pontos(s, b)
        chave = ("x=", xa) if _direcao(s, b) == "y" else ("y=", ya)
        por_linha.setdefault(chave, set()).add(round(b.largura_tributaria, 9))
    assert por_linha == {("x=", 1.0): {1.4}, ("x=", 2.0): {1.0}, ("x=", 3.0): {1.4},
                         ("y=", 1.0): {1.4}, ("y=", 2.0): {0.9}}


def test_secoes_e_divisores_de_torcao():
    """Barra de laje x = 2 (largura 1,0, espessura 0,12): A = 0,12 m²; inércia à flexão b·h³/12 = 1,0 × 0,001728 / 12
    = 1,44e-4 m⁴ (em torno do y local, horizontal). Torção dividida por G1 = 6 (fJ = 1/6); vigas por G2 = 100. A barra
    é a do meio da linha (y de 1 a 2), longe das vigas: sem a plastificação do G12. Viga retangular com a seção T
    desligada (a T tem teste próprio, test_grelha_secao_t)."""
    proj, ed, cob, _laje = _caso()
    proj.criterios.append(Criterio("grelha_secao_t", 0.0, "edifício", ed.id))
    s = _gerar(proj, ed, cob)
    secoes = {x.id: x for x in s.secoes}
    b = next(b for b in _de_tipo(s, "grelha_laje") if _pontos(s, b)[0] == (2.0, 1.0) and _direcao(s, b) == "y")
    sec = secoes[b.secao_id]
    assert sec.area == pytest.approx(0.12, rel=1e-12)
    assert sec.iy == pytest.approx(1.44e-4, rel=1e-12)
    assert dict(b.modificadores) == {"grelha": pytest.approx((1.0, 1.0, 1.0, 1 / 6), rel=1e-12)}
    bv = _de_tipo(s, "grelha_viga")[0]
    assert dict(bv.modificadores)["grelha"][3] == pytest.approx(1 / 100, rel=1e-12)
    assert secoes[bv.secao_id].iy == pytest.approx(0.20 * 0.5 ** 3 / 12, rel=1e-12)
    assert b.v_ref == (0.0, 0.0, 1.0)
    proj.criterios += [Criterio("grelha_divisor_torcao_lajes", 4.0, "edifício", ed.id),
                       Criterio("grelha_divisor_torcao_vigas", 10.0, "edifício", ed.id)]
    s = _gerar(proj, ed, cob)
    assert all(dict(b.modificadores)["grelha"][3] == pytest.approx(0.25) for b in _de_tipo(s, "grelha_laje"))
    assert all(dict(b.modificadores)["grelha"][3] == pytest.approx(0.1) for b in _de_tipo(s, "grelha_viga"))


def _plastificadas(s):
    return {_pontos(s, b) for b in _de_tipo(s, "grelha_laje") if dict(b.modificadores)["grelha"][1] != 1.0}


def test_plastificacao_das_lajes_sobre_as_vigas_g12():
    """G12 (D-55): cada barra de laje que chega a uma viga ganha nó na face dela; o trecho da face ao eixo (0,10 m,
    meia largura da viga 20) tem fIy = fIz = 1/40 e torção 1/6 (G1), com a largura tributária da barra vizinha.
    Faces em x = 0,1 e 3,9, y = 0,1 e 2,4. Linhas x = 1, 2, 3: (x; 0)–(x; 0,1) e (x; 2,4)–(x; 2,5); linhas y = 1, 2:
    (0; y)–(0,1; y) e (3,9; y)–(4; y). São 10 trechos novos, independentes da malha; as 17 barras do caso sem
    plastificação continuam, encurtadas até a face."""
    proj, ed, cob, _laje = _caso()
    s = _gerar(proj, ed, cob)
    assert s.erros == []
    esperado = set()
    for x in (1.0, 2.0, 3.0):
        esperado |= {((x, 0.0), (x, 0.1)), ((x, 2.4), (x, 2.5))}
    for y in (1.0, 2.0):
        esperado |= {((0.0, y), (0.1, y)), ((3.9, y), (4.0, y))}
    assert {tuple(sorted(p)) for p in _plastificadas(s)} == {tuple(sorted(p)) for p in esperado}
    assert len(_de_tipo(s, "grelha_laje")) == 17 + 10
    larguras = {}
    for b in _de_tipo(s, "grelha_laje"):
        mods = dict(b.modificadores)["grelha"]
        if _pontos(s, b) in _plastificadas(s):
            assert mods == pytest.approx((1.0, 1 / 40, 1 / 40, 1 / 6), rel=1e-12)
            assert b.origem[0].motivo.endswith("_plastificada")
        else:
            assert mods == pytest.approx((1.0, 1.0, 1.0, 1 / 6), rel=1e-12)
        larguras.setdefault(_direcao(s, b), {}).setdefault(
            _pontos(s, b)[0][0] if _direcao(s, b) == "y" else _pontos(s, b)[0][1], set()).add(b.largura_tributaria)
    assert all(len(v) == 1 for d in larguras.values() for v in d.values())   # o trecho leva a largura da linha
    assert all(dict(b.modificadores)["grelha"][:3] == (1.0, 1.0, 1.0) for b in _de_tipo(s, "grelha_viga"))
    proj.criterios.append(Criterio("grelha_divisor_plastificacao", 20.0, "edifício", ed.id))
    s = _gerar(proj, ed, cob)
    assert sorted({dict(b.modificadores)["grelha"][1] for b in _de_tipo(s, "grelha_laje")}) == \
        pytest.approx([1 / 20, 1.0], rel=1e-12)
    proj.criterios.append(Criterio("grelha_plastifica_lajes_vigas", 0.0, "edifício", ed.id))
    s = _gerar(proj, ed, cob)
    assert _plastificadas(s) == set() and len(_de_tipo(s, "grelha_laje")) == 17


def test_plastificacao_nao_depende_da_malha():
    """Com a malha padrão de 35 cm (D-18), o trecho plastificado continua a meia largura da viga: todas as barras com
    1/40 medem 0,10 m e há duas por linha que vai de viga a viga."""
    proj, ed, cob, _laje = _caso(espacamento=None)
    s = _gerar(proj, ed, cob)
    plast = [b for b in _de_tipo(s, "grelha_laje") if dict(b.modificadores)["grelha"][1] != 1.0]
    assert plast and all(math.dist(*_pontos(s, b)) == pytest.approx(0.10, abs=1e-9) for b in plast)


@pytest.mark.usefixtures("bordo_livre_antes_d2739")    # no TQS a ponta da laje lisa no bordo plastifica (D-2739)
def test_laje_lisa_nao_plastifica_no_pilar():
    """G13 (pilar dentro da laje) fica para o K.3d: na laje lisa nenhuma barra sai com a inércia dividida."""
    proj, ed, cob, _laje = _caso(espacamento=0.5, vigas=())
    assert _plastificadas(_gerar(proj, ed, cob)) == set()


def test_apoio_elastico_independente_g7():
    """G7 (padrão): cada viga tem nó e mola próprios em cada pilar: 8 vínculos, 2 em cada canto; UZ e giros pela
    mola do pilar fictício (LEPMOL 1,0 e REDMOL 4,0; S.2b2b-4: a translação em Z também é mola, E·A/L, como no .GRE do
    TQS; valores conferidos em test_mola_g7_s2b2b4)."""
    proj, ed, cob, _laje = _caso()
    s = _gerar(proj, ed, cob)
    assert len(s.vinculos) == 8
    for v in s.vinculos:
        assert v.restricoes == (False,) * 6
        assert v.mola_regra is not None and (v.mola_regra.lepmol, v.mola_regra.redmol) == (1.0, 4.0)
        assert {(a, b) for a, b, _k in v.mola_regra.coeficientes} >= {("RX", "RX"), ("RY", "RY"), ("UZ", "UZ")}
    cantos = {}
    for v in s.vinculos:
        n = s.no(v.no)
        cantos.setdefault((round(n.x, 6), round(n.y, 6)), set()).add(v.no)
    assert {k: len(x) for k, x in cantos.items()} == {(0.0, 0.0): 2, (4.0, 0.0): 2, (4.0, 2.5): 2, (0.0, 2.5): 2}
    assert _grau(s)[next(iter(cantos[(0.0, 0.0)]))] == 1          # cada nó de apoio só tem a barra da sua viga


def test_viga_que_passa_pelo_pilar_apoia_nele():
    """P5 (20 × 20) em (1,5; 0), no meio da V1, onde não chega linha da malha: a V1 tem de apoiar nele mesmo assim.
    V1: nós em x = 0 (P1), 1, 1,5 (P5), 2, 3, 4 (P4) → 5 barras; vínculos 8 + 1 = 9."""
    proj, ed, cob, _laje = _caso()
    fund = ed.pavimentos[0]
    _pilar(ed, "P5", 1.5, 0.0, fund, fund)
    s = _gerar(proj, ed, cob)
    assert s.erros == []
    v1 = next(v for v in cob.vigas if v.nome == "V1")
    pontos = sorted(_pontos(s, b) for b in s.barras_de(v1.id))
    assert [p[0][0] for p in pontos] == [0.0, 1.0, 1.5, 2.0, 3.0]
    assert len(s.vinculos) == 9
    (no,) = _no_em(s, 1.5, 0.0)
    assert any(v.no == no.id for v in s.vinculos) and _grau(s)[no.id] == 2


def test_apoio_simples_comum():
    """Critério G7 = 0: um nó por pilar, comum às vigas que chegam, UZ preso e giros livres: 4 vínculos, 20 nós."""
    proj, ed, cob, _laje = _caso(plastifica=False)
    proj.criterios.append(Criterio("grelha_apoio_elastico_independente", 0.0, "edifício", ed.id))
    s = _gerar(proj, ed, cob)
    assert s.erros == []
    assert len(s.vinculos) == 4 and len(s.nos) == 20
    assert all(v.mola_regra is None and v.restricoes == (False, False, True, False, False, False) for v in s.vinculos)
    assert all(_grau(s)[v.no] == 2 for v in s.vinculos)


def test_bordo_livre_sem_viga():
    """Sem a V2 (y = 2,5): as linhas em x terminam no contorno da laje, sem prolongar e sem apoio (nó com uma barra
    só). y = 2: 0,5 + 0,5 (até o contorno em 2,5, sem face) = 1,0."""
    proj, ed, cob, _laje = _caso(vigas=("V1", "V3", "V4"))
    s = _gerar(proj, ed, cob)
    assert s.erros == []
    for x in (1.0, 2.0, 3.0):
        (no,) = _no_em(s, x, 2.5)
        assert _grau(s)[no.id] == 1 and not any(v.no == no.id for v in s.vinculos)
    larg = {round(b.largura_tributaria, 9) for b in _de_tipo(s, "grelha_laje")
            if _direcao(s, b) == "x" and _pontos(s, b)[0][1] == 2.0}
    assert larg == {1.0}


def test_abertura_corta_a_malha():
    """Abertura x ∈ [1,5; 2,5], y ∈ [0,5; 1,5]: a linha x = 2 para em y = 0,5 e volta em 1,5; a y = 1 para em x = 1,5
    e volta em 2,5. Não há nó em (2, 1); as pontas na abertura são livres (uma barra). A linha x = 2 fica com
    [0; 0,5], [1,5; 2] e [2; 2,5] (3 barras, como antes) e a y = 1 com [0; 1], [1; 1,5], [2,5; 3] e [3; 4] (4, como
    antes): o total continua 9 + 8 = 17."""
    proj, ed, cob, laje = _caso(plastifica=False)
    cob.aberturas.append(el.Abertura("A1", laje_id=laje.id, contorno=[(1.5, 0.5), (2.5, 0.5), (2.5, 1.5), (1.5, 1.5)]))
    s = _gerar(proj, ed, cob)
    assert s.erros == []
    assert _no_em(s, 2.0, 1.0) == []
    g = _grau(s)
    for x, y in ((2.0, 0.5), (2.0, 1.5), (1.5, 1.0), (2.5, 1.0)):
        (no,) = _no_em(s, x, y)
        assert g[no.id] == 1
    linha_x2 = sorted(_pontos(s, b) for b in _de_tipo(s, "grelha_laje") if _direcao(s, b) == "y"
                      and _pontos(s, b)[0][0] == 2.0)
    assert linha_x2 == [((2.0, 0.0), (2.0, 0.5)), ((2.0, 1.5), (2.0, 2.0)), ((2.0, 2.0), (2.0, 2.5))]
    assert len(_de_tipo(s, "grelha_laje")) == 17


def test_espacamento_padrao_de_35_cm():
    """Sem critério: 35 cm (D-18). Linhas em x = k·0,35 entre as faces 0,1 e 3,9: k = 1 a 11 (3,85). Em y: 0,35 a
    2,10 (k = 1 a 6); 2,45 cai dentro da V2 (2,4 a 2,6). A última em y vai até a face 2,4: 0,175 + 0,30 = 0,475."""
    proj, ed, cob, _laje = _caso(espacamento=None)
    s = _gerar(proj, ed, cob)
    lajes = _de_tipo(s, "grelha_laje")
    xs = sorted({_pontos(s, b)[0][0] for b in lajes if _direcao(s, b) == "y"})
    ys = sorted({_pontos(s, b)[0][1] for b in lajes if _direcao(s, b) == "x"})
    assert xs == pytest.approx([0.35 * k for k in range(1, 12)], abs=1e-9)
    assert ys == pytest.approx([0.35 * k for k in range(1, 7)], abs=1e-9)
    ultima = {round(b.largura_tributaria, 9) for b in lajes if _direcao(s, b) == "x" and abs(_pontos(s, b)[0][1] - 2.1) < 1e-9}
    assert ultima == {0.475}
    assert next(p for p in s.parametros if p.chave == "grelha_espacamento_macica").valor == pytest.approx(0.35)


def test_viga_apoiada_em_viga_rotula_e_continuidade():
    """V5 em x = 2 entre V1 e V2, sem pilar: a linha x = 2 da laje sai (cai dentro da V5). V5 tem nós em y = 0
    (comum com a V1), 1, 2 e 2,5 (comum com a V2); pontas apoiadas sem engaste: rótula do giro em y local (D-51)."""
    proj, ed, cob, _laje = _caso()
    v5 = el.Viga("V5", b=0.20, h=0.50, pontos=[(2.0, 0.0), (2.0, 2.5)])
    cob.vigas.append(v5)
    s = _gerar(proj, ed, cob)
    assert s.erros == []
    barras = sorted(s.barras_de(v5.id), key=lambda b: s.no(b.no_i).y)
    assert [(_pontos(s, b)) for b in barras] == [((2.0, 0.0), (2.0, 1.0)), ((2.0, 1.0), (2.0, 2.0)),
                                                  ((2.0, 2.0), (2.0, 2.5))]
    assert barras[0].liberacoes_i[4] and barras[-1].liberacoes_j[4]
    assert not any(_direcao(s, b) == "y" and _pontos(s, b)[0][0] == 2.0 for b in _de_tipo(s, "grelha_laje"))
    (no,) = _no_em(s, 2.0, 0.0)
    assert _grau(s)[no.id] == 3                                     # V1 dos dois lados e a V5


def test_pilar_nascendo_em_viga_ganha_no_na_viga():
    """P5 nasce na V1 da cobertura em x = 1,5: a V1 ganha nó em (1,5; 0) para a carga do K.4 (Q5/D-20)."""
    proj, ed, cob, _laje = _caso()
    cob2 = Pavimento("Ático", 6.0, 3.0, "Cobertura")
    ed.pavimentos.append(cob2)
    _pilar(ed, "P5", 1.5, 0.0, cob, cob, nasce_em="Viga")
    s = _gerar(proj, ed, cob)
    assert s.erros == []
    assert len(_no_em(s, 1.5, 0.0)) == 1
    assert "K3-CARGA-PILAR" in {d.codigo for d in s.diagnosticos}


def _cobertura(s, direcao, c):
    """União dos trechos cobertos pelas barras de laje da linha (direcao, c), em coordenada crescente."""
    k = 0 if direcao == "y" else 1          # coordenada fixa da linha
    trechos = sorted(tuple(sorted((p[1 - k] for p in _pontos(s, b)))) for b in _de_tipo(s, "grelha_laje")
                     if _direcao(s, b) == direcao and abs(_pontos(s, b)[0][k] - c) < 1e-9)
    saida = []
    for a, b in trechos:
        if saida and abs(saida[-1][1] - a) < 1e-9:
            saida[-1][1] = b
        else:
            saida.append([a, b])
    return [tuple(round(v, 6) for v in t) for t in saida]


def test_bordo_livre_colado_na_face_de_pilar_de_fachada():
    """Revisão do K.3c, laje lisa (malha 0,5) com P5 20 × 20 em (2,0; 0,1), face inferior no bordo y = 0: a linha y = 0
    corre colada na face do P5 entre x = 1,9 e 2,1, sem laje de nenhum lado (fora do contorno abaixo, pilar acima),
    e sai só ali. Cobertura esperada: [0,1; 1,9] (da face do P1 à do P5) e [2,1; 3,9]."""
    proj, ed, cob, _laje = _caso(espacamento=0.5, vigas=())
    _pilar(ed, "P5", 2.0, 0.1, ed.pavimentos[0], ed.pavimentos[0])
    s = _gerar(proj, ed, cob)
    assert s.erros == []
    assert _cobertura(s, "x", 0.0) == [(0.1, 1.9), (2.1, 3.9)]


def test_bordo_livre_colado_na_abertura():
    """Revisão do K.3c: sem a V1 e com abertura x ∈ [1,5; 2,5], y ∈ [0; 1] no bordo y = 0, a linha y = 0 fica só onde há
    laje: [0; 1,5] e [2,5; 4] (as pontas nas faces da V3 e da V4 vão até o eixo delas, regra do K.3; antes do K.3c saía
    também uma barra sobre o vazio, de 1,5 a 2,5)."""
    proj, ed, cob, laje = _caso(vigas=("V2", "V3", "V4"), plastifica=False)
    proj.criterios.append(Criterio("grelha_laje_no_pilar_antes_da_viga", 0.0, "edifício", ed.id))   # D-91 (D-1937)
    cob.aberturas.append(el.Abertura("A1", laje_id=laje.id, contorno=[(1.5, 0.0), (2.5, 0.0), (2.5, 1.0), (1.5, 1.0)]))
    s = _gerar(proj, ed, cob)
    assert s.erros == []
    assert _cobertura(s, "x", 0.0) == [(0.0, 1.5), (2.5, 4.0)]


def test_bordo_livre_colado_na_face_de_viga_que_termina_antes():
    """Revisão do K.3c: no lugar da V3, viga de (0,1; 0) a (0,1; 1,5), 20 cm, com a face externa no bordo x = 0. A linha
    x = 0 corre colada nela até y = 1,5 (sem laje dos lados) e depois tem laje à direita até a face da V2 (y = 2,4),
    prolongada até o eixo dela (regra do K.3): cobertura [1,5; 2,5]."""
    proj, ed, cob, _laje = _caso(vigas=("V1", "V2", "V4"), plastifica=False)
    proj.criterios.append(Criterio("grelha_laje_no_pilar_antes_da_viga", 0.0, "edifício", ed.id))   # D-91 (D-1937)
    cob.vigas.append(el.Viga("V3", b=0.20, h=0.50, pontos=[(0.1, 0.0), (0.1, 1.5)]))
    s = _gerar(proj, ed, cob)
    assert _cobertura(s, "y", 0.0) == [(1.5, 2.5)]


def test_mola_em_z_do_apoio_da_laje_no_pilar_g11():
    """K.3c: o apoio G11 guarda os dois divisores do mapa de calibração (4,0 na rotação e 4,0 em Z); a mola das vigas
    (G7) continua sem divisor em Z (Z preso pela restrição)."""
    proj, ed, cob, _laje = _caso(espacamento=0.5, vigas=())
    s = _gerar(proj, ed, cob)
    assert s.vinculos and all((v.mola_regra.redmol, v.mola_regra.redmol_z) == (4.0, 4.0) for v in s.vinculos)
    proj, ed, cob, _laje = _caso()
    assert all(v.mola_regra.redmol_z is None for v in _gerar(proj, ed, cob).vinculos)


def test_laje_rebaixada_avisa():
    """K.3c: laje com rebaixo de 5 cm fica no plano da grelha, com aviso K3-REBAIXO; sem rebaixo, sem aviso."""
    proj, ed, cob, laje = _caso()
    assert not [d for d in _gerar(proj, ed, cob).diagnosticos if d.codigo == "K3-REBAIXO"]
    laje.rebaixo = 0.05
    s = _gerar(proj, ed, cob)
    assert s.erros == []
    (d,) = [d for d in s.diagnosticos if d.codigo == "K3-REBAIXO"]
    assert d.gravidade == "aviso" and d.elemento_id == laje.id and "5 cm" in d.mensagem


def test_laje_lisa_apoia_nos_pilares_g11():
    """Sem vigas, malha de 0,50 m (para que 2,5 e 4,0 sejam múltiplos do espaçamento): as linhas sobre o contorno
    (x = 0 e 4, y = 0 e 2,5) entram, com meia largura de um lado só (0,25); onde cortam um pilar, a barra para na face
    dele e ganha apoio próprio (G11). 4 pilares × 2 linhas = 8 apoios."""
    proj, ed, cob, _laje = _caso(espacamento=0.5, vigas=())
    s = _gerar(proj, ed, cob)
    assert s.erros == []
    assert len(s.vinculos) == 8
    assert all(v.mola_regra is not None and "G11" in v.mola_regra.regra for v in s.vinculos)
    (no,) = _no_em(s, 0.0, 0.1)
    assert any(v.no == no.id for v in s.vinculos)
    borda = {round(b.largura_tributaria, 9) for b in _de_tipo(s, "grelha_laje")
             if _direcao(s, b) == "y" and _pontos(s, b)[0][0] == 0.0}
    assert borda == {0.25}


def test_pilar_dentro_da_laje_sem_linha_ganha_linhas_proprias():
    """Revisão do K.3: P5 20 × 20 em (1,2; 1,2), malha de 35 cm (linhas em 1,05 e 1,40, nenhuma corta o pilar). O
    gerador põe uma linha pelo centroide em cada direção (x = 1,2 e y = 1,2), que param nas faces e apoiam nele (G11).
    S.3c-1 e CT-D1-0 (D-186, .GRE do TQS): pilar de 0,20 > 1,5 × 0,12, uma mola por face, sem elo: 4 apoios.
    Largura da linha x = 1,2 longe do pilar: metade dos vãos às vizinhas, 0,15/2 + 0,20/2 = 0,175."""
    proj, ed, cob, _laje = _caso(espacamento=None)
    # D-1070: no meio da laje e sem viga o padrão é o nó no centroide (test_grelha_pilar_na_laje); aqui, o G11 por face
    proj.criterios.append(Criterio("grelha_pilar_sem_viga_no_centroide", 0.0, "edifício", ed.id))
    # D-1931: a linha que atravessa o pilar também iria ao centroide; aqui, o G11 por face (D-186)
    proj.criterios.append(Criterio("grelha_linha_atravessa_pilar_no_centroide", 0.0, "edifício", ed.id))
    _pilar(ed, "P5", 1.2, 1.2, ed.pavimentos[0], ed.pavimentos[0])
    p5 = ed.pilares[-1]
    s = _gerar(proj, ed, cob)
    assert s.erros == []
    assert sum(1 for v in s.vinculos if v.origem[0].elemento_id == p5.id) == 4
    for x, y in ((1.2, 1.1), (1.2, 1.3), (1.1, 1.2), (1.3, 1.2)):
        assert len(_no_em(s, x, y)) == 1
    larg = {round(b.largura_tributaria, 9) for b in _de_tipo(s, "grelha_laje")
            if _direcao(s, b) == "y" and abs(_pontos(s, b)[0][0] - 1.2) < 1e-9}
    assert larg == {0.175}


def test_viga_inclinada_recebe_as_barras_de_laje():
    """Revisão do K.3: laje trapezoidal com a V4 a 45° de (4, 0) a (6,5; 2,5). A linha y = 1 para na face da V4 e
    prolonga até o eixo dela em (5, 1) (o alcance ao longo da linha é b/2 / sen 45°); y = 2 até (6, 2); as linhas
    x = 5 e 6 descem até os mesmos nós. V4: apoio em (4, 0), nós (5, 1) e (6, 2), apoio em (6,5; 2,5) → 3 barras.
    Nenhuma ponta de laje fica livre."""
    ed = Edificio("Grelha", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                       Pavimento("Cobertura", 3.0, 3.0, "Cobertura")])
    proj = Projeto(edificios=[ed])
    fund, cob = ed.pavimentos
    proj.criterios.append(Criterio("grelha_espacamento_macica", 1.0, "edifício", ed.id))
    proj.criterios.append(Criterio("grelha_barra_maxima", 0.0, "edifício", ed.id))   # K.3d6a dividiria a V4 (1,41)
    for i, (x, y) in enumerate(((0.0, 0.0), (4.0, 0.0), (6.5, 2.5), (0.0, 2.5)), start=1):
        _pilar(ed, f"P{i}", x, y, fund, fund)
    for nome, pts in (("V1", [(0.0, 0.0), (4.0, 0.0)]), ("V2", [(0.0, 2.5), (6.5, 2.5)]),
                      ("V3", [(0.0, 0.0), (0.0, 2.5)]), ("V4", [(4.0, 0.0), (6.5, 2.5)])):
        cob.vigas.append(el.Viga(nome, b=0.20, h=0.50, pontos=pts))
    cob.lajes.append(el.Laje("L1", contorno=[(0.0, 0.0), (4.0, 0.0), (6.5, 2.5), (0.0, 2.5)], espessura=0.12))
    s = _gerar(proj, ed, cob)
    assert s.erros == []
    v4 = next(v for v in cob.vigas if v.nome == "V4")
    assert sorted(_pontos(s, b) for b in s.barras_de(v4.id)) == [((4.0, 0.0), (5.0, 1.0)), ((5.0, 1.0), (6.0, 2.0)),
                                                                  ((6.0, 2.0), (6.5, 2.5))]
    apoios = {v.no for v in s.vinculos}
    assert [n for n, g in _grau(s).items() if g == 1 and n not in apoios] == []


def test_laje_menor_que_a_malha_ganha_linha_pelo_centroide():
    """Revisão do K.3: laje de 0,8 × 0,6 com vigas nos eixos do contorno e malha de 1,00 m: só x = 0 e y = 0, ambas
    dentro de vigas. O gerador põe uma linha pelo centroide em cada direção (x = 0,4, y = 0,3), com a largura até as
    faces: 0,3 + 0,3 = 0,6 e 0,2 + 0,2 = 0,4; 2 barras em cada."""
    ed = Edificio("Grelha", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                       Pavimento("Cobertura", 3.0, 3.0, "Cobertura")])
    proj = Projeto(edificios=[ed])
    fund, cob = ed.pavimentos
    proj.criterios.append(Criterio("grelha_espacamento_macica", 1.0, "edifício", ed.id))
    proj.criterios.append(Criterio("grelha_plastifica_lajes_vigas", 0.0, "edifício", ed.id))   # malha sem o G12
    cantos = [(0.0, 0.0), (0.8, 0.0), (0.8, 0.6), (0.0, 0.6)]
    for i, (x, y) in enumerate(cantos, start=1):
        _pilar(ed, f"P{i}", x, y, fund, fund)
    for i, (a, b) in enumerate(zip(cantos, cantos[1:] + cantos[:1]), start=1):
        cob.vigas.append(el.Viga(f"V{i}", b=0.20, h=0.50, pontos=[a, b]))
    cob.lajes.append(el.Laje("L1", contorno=cantos, espessura=0.12))
    s = _gerar(proj, ed, cob)
    assert s.erros == []
    larg = sorted((_direcao(s, b), round(b.largura_tributaria, 9)) for b in _de_tipo(s, "grelha_laje"))
    assert larg == [("x", 0.4), ("x", 0.4), ("y", 0.6), ("y", 0.6)]


def test_viga_excentrica_ainda_apoia_no_pilar():
    """Revisão do K.3: V1 com excentricidade de 0,30 m (eixo analítico em y = 0,3, fora dos pilares de 20 cm): a linha
    desenhada chega aos pilares, então a viga apoia neles (8 vínculos, como no caso base)."""
    proj, ed, cob, _laje = _caso()
    proj.criterios.append(Criterio("grelha_laje_no_pilar_antes_da_viga", 0.0, "edifício", ed.id))   # D-91 (D-1937)
    next(v for v in cob.vigas if v.nome == "V1").excentricidade = 0.30
    s = _gerar(proj, ed, cob)
    assert s.erros == []
    assert len(s.vinculos) == 8


def test_laje_sem_apoio_e_erro():
    proj, ed, cob, _laje = _caso(vigas=(), pilares=False)
    s = _gerar(proj, ed, cob)
    assert "K3-SEM-APOIO" in {d.codigo for d in s.erros}


def test_laje_nervurada_ainda_nao_tem_regra():
    proj, ed, cob, _laje = _caso(tipo_laje="Nervurada")
    s = _gerar(proj, ed, cob)
    assert "K3-TIPO-LAJE" in {d.codigo for d in s.erros}


@pytest.mark.usefixtures("elo_rigido_antes_d2419")   # D-2419: oráculo com o elo de corpo rígido (sem a seção RIGID)
def test_ocorrencia_com_excecao_tem_grelha_propria():
    """Tipo × 2: na 2.ª ocorrência a laje tem 15 cm (exceção); a 1.ª fica com 12 cm. Os pilares vêm do lance de baixo
    (cota 4,5 na 2.ª ocorrência)."""
    ed = Edificio("Grelha", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 1.5, "Fundação"),
                                                       Pavimento("Tipo", 1.5, 3.0, "Tipo", repeticoes=2)])
    proj = Projeto(edificios=[ed])
    fund, tipo = ed.pavimentos
    proj.criterios.append(Criterio("grelha_espacamento_macica", 1.0, "edifício", ed.id))
    for i, (x, y) in enumerate(((0.0, 0.0), (4.0, 0.0), (4.0, 2.5), (0.0, 2.5)), start=1):
        _pilar(ed, f"P{i}", x, y, fund, tipo)
    for nome, pts in (("V1", [(0.0, 0.0), (4.0, 0.0)]), ("V2", [(0.0, 2.5), (4.0, 2.5)]),
                      ("V3", [(0.0, 0.0), (0.0, 2.5)]), ("V4", [(4.0, 0.0), (4.0, 2.5)])):
        tipo.vigas.append(el.Viga(nome, b=0.20, h=0.50, pontos=pts))
    laje = el.Laje("L1", contorno=[(0.0, 0.0), (4.0, 0.0), (4.0, 2.5), (0.0, 2.5)], espessura=0.12)
    laje.excecoes[pt.chave(tipo.id, 2)] = {"espessura": 0.15}
    tipo.lajes.append(laje)
    s1, s2 = grelha.gerar(proj, ed, tipo.id, 1), grelha.gerar(proj, ed, tipo.id, 2)
    assert s1.erros == [] and s2.erros == []
    assert all(n.z == pytest.approx(1.5) for n in s1.nos) and all(n.z == pytest.approx(4.5) for n in s2.nos)
    h = {s: {dict(x.dimensoes)["h"] for x in snap.secoes} - {0.5} for s, snap in (("1", s1), ("2", s2))}
    assert h == {"1": {0.12}, "2": {0.15}}
    assert all(n.ocorrencia == 2 for n in s2.nos)


def test_hash_deterministico():
    proj, ed, cob, _laje = _caso()
    a, b = _gerar(proj, ed, cob), _gerar(proj, ed, cob)
    assert a.hash == b.hash and a.hash
    proj.criterios.append(Criterio("grelha_espacamento_macica", 0.5, "edifício", ed.id))
    assert _gerar(proj, ed, cob).hash != a.hash


def test_canto_em_l_face_a_face_na_grelha():
    """Revisão do K.2c: sem P1 e com a V3 desenhada da face da V1, de (0; 0,1) a (0; 2,5): a grelha liga o canto por
    elo rígido (antes abortava ao ordenar a origem do elo) e não acusa erro."""
    proj, ed, cob, _laje = _caso()
    ed.pilares = [p for p in ed.pilares if p.nome != "P1"]
    next(v for v in cob.vigas if v.nome == "V3").pontos = [(0.0, 0.1), (0.0, 2.5)]
    s = _gerar(proj, ed, cob)
    assert s.erros == []
    (elo,) = _de_tipo(s, "elo_rigido")
    assert sorted(_pontos(s, elo)) == [(0.0, 0.0), (0.0, 0.1)]
    # K.3c: a linha x = 0 corre na testa da V1 entre y = 0 e 0,1, no bordo da laje, sem laje de nenhum lado: não vira
    # barra de laje sobre o elo (antes saía uma barra de 0,1 m com largura 1,0)
    assert not [b for b in _de_tipo(s, "grelha_laje") if _pontos(s, b)[0][0] == 0.0 and _pontos(s, b)[1][0] == 0.0
                and max(_pontos(s, b)[0][1], _pontos(s, b)[1][1]) <= 0.1 + 1e-9]


def test_pilar_poligonal_apoia_a_grelha():
    """Revisão do K.2c: P1 poligonal em L (abas de 0,30 × 0,20, a partir do canto (−0,1; −0,1)) no lugar do quadrado:
    as vigas V1 e V3 continuam apoiadas nele (8 vínculos, sem erro)."""
    proj, ed, cob, _laje = _caso()
    p1 = next(p for p in ed.pilares if p.nome == "P1")
    p1.forma = "Poligonal"
    for lc in p1.lances:
        lc.poligono = [(-0.1, -0.1), (0.3, -0.1), (0.3, 0.1), (0.1, 0.1), (0.1, 0.3), (-0.1, 0.3)]
    s = _gerar(proj, ed, cob)
    assert s.erros == []
    assert len(s.vinculos) == 8
    assert sum(1 for v in s.vinculos if v.origem[0].elemento_id == p1.id) == 2


def test_toco_g12_em_viga_inclinada():
    """K.3d1: o toco G12 em viga inclinada vai da face ao eixo ao longo da linha da malha, com comprimento
    (b/2)/sen θ. Laje trapézio (0,0)-(4,0)-(6,5;2,5)-(0,2,5); V4 de (4,0) a (6,5;2,5), a 45°, b = 0,20. Cálculo à mão:
    linha y = c corta o eixo da V4 em x = 4 + c; a face fica 0,10/sen 45° = 0,141421356 antes, em x = 4 + c − 0,1414.
    As linhas y = 1 e y = 2 (malha de 1 m) dão os dois tocos horizontais na V4; ponto final no eixo."""
    ed = Edificio("Grelha", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                       Pavimento("Cobertura", 3.0, 3.0, "Cobertura")])
    proj = Projeto(edificios=[ed])
    fund, cob = ed.pavimentos
    proj.criterios.append(Criterio("grelha_espacamento_macica", 1.0, "edifício", ed.id))
    cantos = [(0.0, 0.0), (4.0, 0.0), (6.5, 2.5), (0.0, 2.5)]
    for i, (x, y) in enumerate(cantos, start=1):
        _pilar(ed, f"P{i}", x, y, fund, fund)
    for i, (a, b) in enumerate(zip(cantos, cantos[1:] + cantos[:1]), start=1):
        cob.vigas.append(el.Viga(f"V{i}", b=0.20, h=0.50, pontos=[a, b]))
    cob.lajes.append(el.Laje("L1", contorno=cantos, espessura=0.12))
    s = _gerar(proj, ed, cob)
    assert s.erros == []
    v2 = next(v for v in cob.vigas if v.nome == "V2")
    na_v2 = set()
    for b in _de_tipo(s, "grelha_laje"):
        if not b.origem[0].motivo.endswith("_plastificada"):
            continue
        (xa, ya), (xb, yb) = sorted(_pontos(s, b))
        if abs(ya - yb) < 1e-9 and xb > 4.0 + ya - 1e-9:          # horizontal, terminando no eixo da V2
            na_v2.add((round(ya, 6), round(xa, 6), round(xb, 6)))       # _pontos arredonda a 1e-6
    meia = 0.10 / math.sin(math.radians(45.0))
    assert na_v2 == {(c, round(4.0 + c - meia, 6), round(4.0 + c, 6)) for c in (1.0, 2.0)}
    # os dois nós do eixo são da V2 (a inclinada, de (4,0) a (6,5;2,5))
    assert {b.origem[0].elemento_id for b in _de_tipo(s, "grelha_viga")
            if any(abs(s.no(n).y - 1.0) < 1e-9 and abs(s.no(n).x - 5.0) < 1e-9 for n in (b.no_i, b.no_j))} == {v2.id}


def test_toco_g12_termina_no_no_da_mola_g7():
    """K.3d1: a linha da malha que chega à viga dentro de um pilar termina no nó da mola G7 daquela viga; o toco vai
    da face da viga a esse nó. Caso base (malha de 1 m) com um P5 de 20 × 20 no meio da V4, em (4; 1), com a face na
    face da viga (x = 3,9): a linha y = 1 corta a V4 em (4; 1), dentro do P5. Oráculo: o toco de (3,9; 1) a (4; 1)
    termina no nó com vínculo G7 da V4 no P5 (apoio_viga_grelha, mola de regra, UZ preso). Com o pilar mais largo que
    a viga a linha para antes, na face do pilar (apoio G11), e não há toco."""
    proj, ed, cob, _laje = _caso()
    proj.criterios.append(Criterio("grelha_laje_no_pilar_antes_da_viga", 0.0, "edifício", ed.id))   # D-91 (D-1937)
    fund = ed.pavimentos[0]
    p5 = _pilar(ed, "P5", 4.0, 1.0, fund, fund)
    s = _gerar(proj, ed, cob)
    assert s.erros == []
    v4 = next(v for v in cob.vigas if v.nome == "V4")
    (toco,) = [b for b in _de_tipo(s, "grelha_laje") if b.origem[0].motivo.endswith("_plastificada")
               and tuple(sorted(_pontos(s, b))) == ((3.9, 1.0), (4.0, 1.0))]
    no_eixo = next(n for n in (toco.no_i, toco.no_j) if abs(s.no(n).x - 4.0) < 1e-9)
    (v,) = [v for v in s.vinculos if v.no == no_eixo]
    assert v.origem[0].elemento_id == p5.id and v.origem[0].motivo == "apoio_viga_grelha"
    assert v.mola_regra is not None and v.restricoes == (False,) * 6        # G7: Z também é mola (S.2b2b-4)
    assert {b.origem[0].elemento_id for b in _de_tipo(s, "grelha_viga") if no_eixo in (b.no_i, b.no_j)} == {v4.id}
    for lc in p5.lances:
        lc.b, lc.h = 0.30, 0.30
    s = _gerar(proj, ed, cob)
    assert not [b for b in _de_tipo(s, "grelha_laje") if b.origem[0].motivo.endswith("_plastificada")
                and abs(_pontos(s, b)[0][1] - 1.0) < 1e-9 and _pontos(s, b)[0][0] > 3.0]
    assert [v.origem[0].motivo for v in s.vinculos if abs(s.no(v.no).x - 3.85) < 1e-9] == ["apoio_laje_grelha"]


def test_malha_na_face_de_pilar_com_viga_nao_cria_g11():
    """Revisão do K.3d1: P5 de 20 × 20 em (4; 0,9) sobre a V4, com a face no alinhamento da face da viga (x = 3,9), e
    malha de 0,3 m (linhas x = 3,9 e y = 0,9). O cruzamento (3,9; 0,9) é o nó da face do toco G12 da linha y = 0,9 e
    também nó da linha x = 3,9: um nó só, comum, sem G11 (o pilar já tem a mola G7 da V4)."""
    proj, ed, cob, _laje = _caso(espacamento=0.3)
    proj.criterios.append(Criterio("grelha_laje_no_pilar_antes_da_viga", 0.0, "edifício", ed.id))   # D-91 (D-1937)
    fund = ed.pavimentos[0]
    p5 = _pilar(ed, "P5", 4.0, 0.9, fund, fund)
    s = _gerar(proj, ed, cob)
    assert s.erros == [] and not [d for d in s.diagnosticos if d.codigo.startswith("K6-")]
    assert not [v for v in s.vinculos if v.origem[0].elemento_id == p5.id and v.origem[0].motivo == "apoio_laje_grelha"]
    nos = [n for n in s.nos if abs(n.x - 3.9) < 1e-9 and abs(n.y - 0.9) < 1e-9]
    assert len(nos) == 1


def test_canto_de_pilar_sem_linha_chegando_nao_ganha_g11():
    """Revisão do K.3d1: laje lisa 2 × 2 (sem vigas) com pilar de 1 × 1 no centro (faces em 0,5 e 1,5) e malha de
    0,5: as linhas x = 0,5 e y = 0,5 só passam junto do canto (0,5; 0,5); nenhuma chega à face ali, então o canto não é
    apoio. Oráculo à mão: apoios G11 só onde uma linha chega à face, e não nos 4 cantos."""
    ed = Edificio("Grelha", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                       Pavimento("Cobertura", 3.0, 3.0, "Cobertura")])
    proj = Projeto(edificios=[ed])
    fund, cob = ed.pavimentos
    proj.criterios.append(Criterio("grelha_espacamento_macica", 0.5, "edifício", ed.id))
    _pilar(ed, "P1", 1.0, 1.0, fund, fund, b=1.0, h=1.0)
    cob.lajes.append(el.Laje("L1", contorno=[(0.0, 0.0), (2.0, 0.0), (2.0, 2.0), (0.0, 2.0)], espessura=0.12))
    s = _gerar(proj, ed, cob)
    g11 = sorted((round(s.no(v.no).x, 6), round(s.no(v.no).y, 6)) for v in s.vinculos
                 if v.origem[0].motivo == "apoio_laje_grelha")
    cantos = {(0.5, 0.5), (0.5, 1.5), (1.5, 0.5), (1.5, 1.5)}
    assert g11 and not cantos & set(g11)


def test_canto_em_l_encostado_fora_do_pilar_sem_elo_entre_apoios_d1223():
    """D-1223 (VI.10b, obra real): as duas vigas do canto em L terminam 1 cm fora da face do pilar (P1 deslocado para
    (0,11; 0,11), canto a 1,4 cm da quina, dentro de b/2). Cada viga ganha o seu nó de apoio no canto (G7, ponta
    encostada na face); o encontro em L no mesmo ponto não pode ligar esses dois nós apoiados por elo rígido (o solver
    recusa: S2-ELO-APOIO). Cada viga vai ao seu apoio, como quando o encontro cai dentro do pilar."""
    proj, ed, cob, _laje = _caso()
    p1 = next(p for p in ed.pilares if p.nome == "P1")
    p1.x, p1.y = 0.11, 0.11
    s = _gerar(proj, ed, cob)
    apoiados = {v.no for v in s.vinculos}
    elos = [b for b in s.barras if b.tipo == "elo_rigido" and b.no_i in apoiados and b.no_j in apoiados]
    assert elos == []
    assert len([n for n in _no_em(s, 0.0, 0.0) if n.id in apoiados]) == 2
