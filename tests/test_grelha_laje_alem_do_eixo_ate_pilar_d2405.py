"""D-2405 (VI.11d2c, 20/12/2026): a linha da laje que chega ao eixo da viga segue, do outro lado do eixo, até a face do
pilar girado em que a face oposta da viga está, e dali por barra rígida ao apoio do pilar.

Oráculo: o FOR0006M.GRE/.RSX do TQS V26.8.42 da Cobertura do EST-OP-TRANS-5 (só no material privado). P8 30 × 60 girado
a 45° com centro (12,00; 6,00) no cruzamento da V5 (15 cm, y = 6) e da V7; a linha da laje x = 12,25 chega ao eixo da
V5 vinda de cima e o TQS tem, abaixo do eixo:
- barra 2995 de 1 cm (6,00 → 5,99), 2993 (5,99 → 5,972) e 2994 de 1 cm (5,972 → 5,962);
- barra RIGID 2991 do nó (12,25; 5,962) ao nó do centro do P8 (o apoio da V5).
Sem ela, a V5 vencia sozinha o trecho até o pilar: reação da V5 no P8 13,5 tf no Estructo (verticais) contra 5,9 no
TQS; com ela, 5,9 tf (cortante da V5 à direita do P8 −1,50 tf; TQS −1,65).

Caso montado à mão com a mesma geometria em volta do pilar: laje maciça 6 × 6 com vigas de borda e a V5 interna
(y = 3), malha de 0,35 (linha x = 3,15) e o pilar 30 × 60 girado 45° com centro (2,90; 3,00). Face do pilar na linha
x = 3,15 (0,25 à direita do centro), à mão: a face u = 0,15 do retângulo girado, (0,25 + dy)·cos 45° = 0,15 →
dy = 0,15·√2 − 0,25 = −0,03787 → y = 2,96213; a outra face (|v| = 0,30) em dy = 0,25 − 0,30·√2 = −0,17426 → 2,82574,
abaixo da face da V5 (2,925): a face da viga fica dentro do pilar."""
import math

import pytest

from estructo import criterios as cr
from estructo.modelo import Criterio, Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el
from tests.test_grelha_pavimento import _gerar, _no_em, _pilar

LADO = 6.0
X = 3.15
CENTRO = (2.90, 3.0)
Y_FACE = 3.0 + 0.15 * math.sqrt(2.0) - 0.25


def _caso(ligado):
    ed = Edificio("Além do eixo", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                             Pavimento("Cobertura", 3.0, 3.0, "Cobertura")])
    proj = Projeto(edificios=[ed])
    fund, cob = ed.pavimentos
    for i, (x, y) in enumerate(((0.0, 0.0), (LADO, 0.0), (LADO, LADO), (0.0, LADO)), start=1):
        _pilar(ed, f"P{i}", x, y, fund, fund)
    _pilar(ed, "P5", *CENTRO, fund, fund, b=0.30, h=0.60, angulo=math.radians(45.0))
    for nome, pts in (("V1", [(0.0, 0.0), (LADO, 0.0)]), ("V2", [(0.0, LADO), (LADO, LADO)]),
                      ("V3", [(0.0, 0.0), (0.0, LADO)]), ("V4", [(LADO, 0.0), (LADO, LADO)]),
                      ("V5", [(0.0, 3.0), (LADO, 3.0)])):
        cob.vigas.append(el.Viga(nome, b=0.15, h=0.50, pontos=pts))
    for nome, y0, y1 in (("L1", 0.0, 3.0), ("L2", 3.0, LADO)):
        cob.lajes.append(el.Laje(nome, contorno=[(0.0, y0), (LADO, y0), (LADO, y1), (0.0, y1)], espessura=0.12))
    proj.criterios.append(Criterio("grelha_laje_alem_do_eixo_ate_pilar", 1.0 if ligado else 0.0, "edifício", ed.id))
    return proj, ed, cob


def _laje_abaixo_do_eixo(s):
    out = []
    for b in s.barras:
        a, c = s.no(b.no_i), s.no(b.no_j)
        if b.tipo == "grelha_laje" and abs(a.x - X) < 1e-6 and abs(c.x - X) < 1e-6 and \
                Y_FACE - 1e-6 <= min(a.y, c.y) and max(a.y, c.y) <= 3.0 + 1e-6:
            out.append((round(min(a.y, c.y), 5), round(max(a.y, c.y), 5)))
    return sorted(out)


def test_criterio_no_catalogo_ligado_por_padrao():
    d = cr.POR_CHAVE["grelha_laje_alem_do_eixo_ate_pilar"]
    assert d.padrao == 1.0 and (d.minimo, d.maximo) == (0.0, 1.0)


def test_linha_segue_do_eixo_da_viga_ate_a_face_do_pilar_girado():
    proj, ed, cob = _caso(True)
    s = _gerar(proj, ed, cob)
    assert s.erros == []
    # face do pilar → ponta de 1 cm (G13) → ponta de 1 cm junto ao eixo (G12) → eixo da V5, como as barras 2994,
    # 2993 e 2995 do TQS
    assert _laje_abaixo_do_eixo(s) == [(pytest.approx(Y_FACE, abs=1e-5), pytest.approx(Y_FACE + 0.01, abs=1e-5)),
                                       (pytest.approx(Y_FACE + 0.01, abs=1e-5), 2.99), (2.99, 3.0)]
    face = {n.id for n in _no_em(s, X, round(Y_FACE, 9))} or \
        {n.id for n in s.nos if abs(n.x - X) < 1e-6 and abs(n.y - Y_FACE) < 1e-6}
    centro = {n.id for n in _no_em(s, *CENTRO)}
    elos = [b for b in s.barras if b.tipo == "elo_rigido" and {b.no_i, b.no_j} & face and {b.no_i, b.no_j} & centro]
    assert len(elos) == 1                         # RIGID 2991 do TQS


def test_sem_o_criterio_a_linha_para_no_eixo():
    proj, ed, cob = _caso(False)
    s = _gerar(proj, ed, cob)
    assert _laje_abaixo_do_eixo(s) == []
    assert not [n for n in s.nos if abs(n.x - X) < 1e-6 and abs(n.y - Y_FACE) < 1e-6]


def test_modelo_vi_liga_a_face_a_viga_alem_da_p1_do_lado_da_linha():
    """Modelo VI (FOR0006MSE.GRE + FOR0006MSEE2p01.RSX do superelemento da Cobertura, TQS V26): o RIGID 2991 vai da
    face (12,25; 5,962) ao nó 1503, o nó da V5 no centro do P8 (barras RIGID 33/34 até as faces da V5), e esse nó vai ao
    pilar (3280) pela ligação de seção 14 (5728). A face anda com a viga, além da ligação: como a D-1976, elo ao nó da
    V5 1 cm além do trecho P1 da barra do lado da linha (x > 2,90), nunca ao nó do pilar. Ligada ao nó do pilar, a
    rotação do topo do pilar empurrava a carga de volta à V5 (reação da V5 no P8 do EST-OP-TRANS-5 130 → 146 kN)."""
    from estructo.analitico import grelha, modelo_vi, portico

    proj, ed, cob = _caso(True)
    ed.modelo_estrutural = "VI"
    pav, oc, nv = next(k for k in grelha.grelhas_da_transferencia(ed) if k[0] == cob.id)
    g = grelha.gerar(proj, ed, pav, oc, nv)
    s = portico.gerar(proj, ed)
    mapas = {}
    vi = modelo_vi.incorporar_lajes(proj, ed, s, grelhas=[(pav, oc, nv, g)], mapas=mapas)
    nos = {n.id: n for n in vi.nos}
    face = next(k for k, n in nos.items() if abs(n.x - X) < 1e-6 and abs(n.y - Y_FACE) < 1e-6)
    elos = [b for b in vi.barras if b.tipo == "elo_rigido" and face in (b.no_i, b.no_j)]
    assert len(elos) == 1
    outro = nos[elos[0].no_j if elos[0].no_i == face else elos[0].no_i]
    assert not any(o.motivo == "pilar" for o in outro.origem)
    # na V5 (y = 3), do lado da linha, além da face do pilar no eixo (2,90 + 0,15·√2 = 3,1121) + P1 de 0,10 m + 1 cm
    assert outro.y == pytest.approx(3.0, abs=1e-6)
    assert CENTRO[0] < outro.x < X
