"""D-1972 (11/12/2026, OBRA-9, P101 do Superior e P26 do Térreo; superelemento FOR000nMSE.GRE do TQS V22 em Modelo VI).

1. Grelha: a linha de laje que só encontraria o eixo da viga DENTRO de um pilar apoia no pilar (G11), na face em que
   entra nele, e não no nó da viga (critério `grelha_laje_no_pilar_antes_da_viga`; contradiz a hipótese da D-91 e
   nasceu desligado; ligado por padrão desde a D-1937, conferido no .GRE do TQS V26 das OBRA-1 e OBRA-2).
2. Modelo VI: o apoio G11 não vira elo rígido. A face vai por elo rígido ao nó do meio (d/2 dentro) e dali ao nó do
   pilar por uma barra de 0,10 m PERPENDICULAR à barra de laje, com torção G·J/L = k_n (o k_n da mola G11) e flexão
   vertical E·I = k_n·0,10/140 (critério `portico_vi_laje_pilar_p1`, também desligado por padrão até o P26 da OBRA-9
   conferir; os testes o ligam).

Caso: quadrado 6 × 6 m, pilares 40 × 40 nos cantos e o P5 40 × 20 em (3; 0), atravessado pela V1 20 × 50 (eixo y = 0):
as faces da viga e do pilar no mesmo alinhamento y = 0,10, como a V210 de 14 cm no P101 14 × 30 da OBRA-9; laje L1 de
12 cm, malha de 0,35 m (linha x = 3,15 dentro do P5), Piso 1 no topo (o pilar acaba nele).

Oráculos (à mão):
- face do P5 do lado da laje: y = 0,20/2 = 0,10;
- mola G11 (D-186, S.3c-1): b = 0,35 (a malha), d = mín(corda 0,20; 1,5 × 0,12 = 0,18) = 0,18, L = 3,0, Σ = 1/L;
  k_n/E = 4·(b·d³/12)·Σ/4 = 0,35 × 0,18³/36 = 5,67·10⁻⁵ m⁴/m; kz/E = b·d/L/4 = 0,35 × 0,18/12 = 5,25·10⁻³;
- ligação: G = E/2,4 (NBR 6118:2023, 8.2.9, ν = 0,2), G·J/0,10 = E·k_n ⇒ J = 0,10 × 2,4 × k_n = 1,3608·10⁻⁵;
  E·I = k_n·0,10/140 ⇒ I = 4,05·10⁻⁸ (12·E·I/0,10³ = 8,571·E·k_n em Z, o medido no TQS);
- geometria: meio = face − d/2 = (3,15; 0,01); a barra sai do meio para a perpendicular w = (t_y, −t_x) da direção
  t = (0, −1) face → meio, w = (−1, 0): ponta no pilar (3,05; 0,01).
"""
import pytest

from estructo.analitico import grelha, modelo_vi, portico
from estructo.modelo import Criterio, Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el

pytestmark = pytest.mark.usefixtures("viga_apoiada_rotula_antes_d2302", "ponta_equivalente_antes_d2303")   # D-2302/D-2303: oráculos da regra anterior

K_N = 0.35 * 0.18 ** 3 / 36.0
K_Z = 0.35 * 0.18 / 3.0 / 4.0


def _caso(regra=1.0, ligacao=1.0):
    ed = Edificio("D-1972", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                      Pavimento("Piso 1", 3.0, 3.0, "Cobertura")])
    ed.modelo_estrutural = "VI"
    fund, piso = ed.pavimentos
    for nome, x, y, b, h in (("P1", 0.0, 0.0, 0.40, 0.40), ("P2", 6.0, 0.0, 0.40, 0.40), ("P3", 0.0, 6.0, 0.40, 0.40),
                             ("P4", 6.0, 6.0, 0.40, 0.40), ("P5", 3.0, 0.0, 0.40, 0.20)):
        p = el.Pilar(nome, x=x, y=y, nasce_pavimento_id=fund.id, morre_pavimento_id=fund.id)
        el.converter_pilar_antigo(ed, p)
        el.sincronizar_lances(ed, p)
        for lc in p.lances:
            lc.b, lc.h = b, h
        ed.pilares.append(p)
    for nome, pts, b in (("V1", [(0.0, 0.0), (6.0, 0.0)], 0.20), ("V2", [(0.0, 6.0), (6.0, 6.0)], 0.20),
                         ("V3", [(0.0, 0.0), (0.0, 6.0)], 0.20), ("V4", [(6.0, 0.0), (6.0, 6.0)], 0.20)):
        piso.vigas.append(el.Viga(nome, b=b, h=0.50, pontos=pts))
    piso.lajes.append(el.Laje("L1", contorno=[(0.0, 0.0), (6.0, 0.0), (6.0, 6.0), (0.0, 6.0)], espessura=0.12))
    proj = Projeto(edificios=[ed])
    proj.criterios = [Criterio("portico_vi_laje_pilar_p1", ligacao, "edifício", ed.id),
                      Criterio("portico_vi_p1_modulo_tangente", 0.0, "edifício", ed.id)]    # D-2628 tem o próprio teste
    if regra is not None:                                        # None: o padrão do catálogo (D-1937)
        proj.criterios.append(Criterio("grelha_laje_no_pilar_antes_da_viga", regra, "edifício", ed.id))
    return proj, ed, piso


def _grelha(regra):
    proj, ed, piso = _caso(regra)
    pav, oc, nv = next(k for k in grelha.grelhas_da_transferencia(ed) if k[0] == piso.id)
    g = grelha.gerar(proj, ed, pav, oc, nv)
    return g, {n.id: n for n in g.nos}


def _linha(g, nos, x):
    """As barras de laje da linha x que chegam abaixo de y = 0,30 (a ponta junto ao P5)."""
    return [(nos[b.no_i], nos[b.no_j]) for b in g.barras if b.tipo == "grelha_laje"
            and abs(nos[b.no_i].x - x) < 1e-6 and abs(nos[b.no_j].x - x) < 1e-6 and min(nos[b.no_i].y, nos[b.no_j].y) < 0.30]


def test_linha_para_na_face_do_pilar_com_a_mola_g11():
    g, nos = _grelha(1.0)
    pontas = [min((a, c), key=lambda n: n.y) for a, c in _linha(g, nos, 3.15)]
    face = min(pontas, key=lambda n: n.y)
    assert face.y == pytest.approx(0.10, abs=1e-5)
    v = next(v for v in g.vinculos if v.no == face.id)
    assert v.origem[0].motivo == "apoio_laje_grelha"
    k = {(a, b): c for a, b, c in v.mola_regra.coeficientes}
    assert k[("UZ", "UZ")] == pytest.approx(K_Z, rel=1e-4)
    # a mola vai à face com o braço r = d/2 = 0,09 (K3d5): RX da face = k_n + kz·r²
    assert k[("RX", "RX")] == pytest.approx(K_N + K_Z * 0.09 ** 2, rel=1e-3)


def test_por_padrao_a_linha_para_na_face_do_pilar_d1937():
    """D-1937: sem o critério no projeto vale o padrão do catálogo (1): a ponta da linha x = 3,15 é a face y = 0,10."""
    g, nos = _grelha(None)
    pontas = [min((a, c), key=lambda n: n.y) for a, c in _linha(g, nos, 3.15)]
    assert min(n.y for n in pontas) == pytest.approx(0.10, abs=1e-5)


def test_sem_o_criterio_a_linha_vai_ao_no_da_viga_dentro_do_pilar():
    g, nos = _grelha(0.0)
    # a ponta da linha na face (3,15; 0,10) vai por barra ao nó da V1 no P5 (o centro, zona do trecho rígido; D-91)
    assert any({(round(nos[b.no_i].x, 6), round(nos[b.no_i].y, 6)), (round(nos[b.no_j].x, 6), round(nos[b.no_j].y, 6))}
               == {(3.0, 0.0), (3.15, 0.10)} for b in g.barras if b.tipo == "grelha_laje")


def test_modelo_vi_liga_a_face_ao_pilar_por_barra_p1_perpendicular():
    proj, ed, _piso = _caso(1.0)
    vi = modelo_vi.incorporar_lajes(proj, ed, portico.gerar(proj, ed))
    nos = {n.id: n for n in vi.nos}
    secoes = {s.id: s for s in vi.secoes}
    offsets = {o.id: o for o in vi.offsets}
    lig = [b for b in vi.barras if b.origem and b.origem[0].motivo == "vi_laje_pilar_p1"
           and abs(nos[b.no_i].x - 3.15) < 1e-6]
    assert len(lig) == 1
    b = lig[0]
    meio, pilar = nos[b.no_i], nos[b.no_j]
    assert (meio.x, meio.y) == pytest.approx((3.15, 0.01), abs=1e-5)
    assert (pilar.x, pilar.y, pilar.z) == pytest.approx((3.0, 0.0, 3.0), abs=1e-9)
    assert offsets[b.offset_j].ponto_fisico[:2] == pytest.approx((3.05, 0.01), abs=1e-5)
    s = secoes[b.secao_id]
    assert s.j == pytest.approx(0.10 * 2.4 * K_N, rel=1e-3)
    assert s.iy == pytest.approx(0.10 * K_N / 140.0, rel=1e-3)
    # a face liga ao meio por elo rígido (o RIGID de face a d/2 do .GRE)
    assert any(e.tipo == "elo_rigido" and e.origem[0].motivo == "vi_laje_pilar" and meio.id in (e.no_i, e.no_j)
               and any(abs(nos[n].y - 0.10) < 1e-5 for n in (e.no_i, e.no_j)) for e in vi.barras)


def test_sem_o_criterio_vi_fica_o_elo_rigido():
    proj, ed, _piso = _caso(1.0, ligacao=0.0)
    vi = modelo_vi.incorporar_lajes(proj, ed, portico.gerar(proj, ed))
    assert not any(b.origem and b.origem[0].motivo == "vi_laje_pilar_p1" for b in vi.barras)
