"""TR.3 (10/12/2026): grelhas de obras reais que não montavam e deixavam as treliçadas do pavimento sem dimensionamento.

Cada caso é a geometria da obra reduzida ao mínimo, com o oráculo tirado das listagens do TQS da própria obra
(GREFOR.LST, LDF), não do código:
- D-1433 (OBRA-9, P26 Ø 40): viga encostada no pilar circular com o eixo fora do círculo não apoia nele. GREFOR.LST do
  Subsolo: só «Viga 3 apoio pilar 26» (a V3 corta o círculo); a V2, com a ponta no mesmo nó e o eixo 2,2 cm abaixo do
  círculo, não aparece (fica apoiada na V3).
- D-1432 (OBRA-13 04-ÁTICO, V308 e V309 sobrepostas em planta no P202 e no P204): cada viga tem o seu apoio G7 no
  pilar. GREFOR.LST: «Viga 308 apoio pilar 202» e «Viga 309 apoio pilar 202». Antes as pontas dos trechos rígidos das
  duas fundiam num nó preso aos dois apoios (S2-ELO-APOIO).
- D-1431 (OBRA-11 02-SUPERIOR, P105 nascendo na V902): o LDF põe o nascimento no nó do cruzamento com a V904
  («49RP105 49RV904»); o centroide do lance de cima cai 5 mm ao lado. A viga não ganha barra de 5 mm.
- D-1434 (OBRA-9 Superior): a linha de laje que chega a uma viga a menos de 1 cm de uma estação já existente usa o
  nó dela (antes 5 mm, D-1224); com 8 mm a viga ganhava uma barra de 8 mm e a grelha ficava quase singular.
"""
import pytest

from estructo.analitico import grelha
from estructo.analitico.solver import snapshot as ss
from estructo.modelo import Criterio, Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el
from estructo.modelo.formas_nervura import FormaNervura
from tests.test_grelha_pavimento import _gerar, _pilar

pytestmark = pytest.mark.usefixtures("plastifica_face_ao_eixo")


def _edificio(nome, pavimentos=("Fundação", "Térreo", "Cobertura")):
    ed = Edificio(nome, "Residencial", pavimentos=[Pavimento(n, 3.0 * i, 3.0, n) for i, n in enumerate(pavimentos)])
    proj = Projeto(edificios=[ed])
    proj.criterios.append(Criterio("grelha_apoio_elastico_independente", 1.0, "edifício", ed.id))
    return proj, ed


def _apoios(s, ed):
    """{(viga, pilar)} dos vínculos de apoio de viga em pilar (G7), pelos elementos de origem do nó apoiado."""
    pilares = {p.id: p.nome for p in ed.pilares}
    vigas = {v.id: v.nome for pav in ed.pavimentos for v in pav.vigas}
    nos = {n.id: n for n in s.nos}
    out = set()
    for v in s.vinculos:
        pil = next((pilares[o.elemento_id] for o in v.origem if o.elemento_id in pilares), None)
        if pil is None:
            continue
        for b in s.barras:
            if v.no in (b.no_i, b.no_j) and b.origem and b.origem[0].elemento_id in vigas:
                out.add((vigas[b.origem[0].elemento_id], pil))
        assert v.no in nos
    return out


def _resolve(proj, ed, pav):
    """A grelha carregada (com os casos) resolve todos os casos: nem Bloqueado nem Mecanismo."""
    s = grelha.carregada(proj, ed, pav.id)
    assert [d.codigo for d in s.erros] == []
    assert s.casos
    for c in s.casos:
        ss.resolver_snapshot(s, c.id)


# --- D-1433: pilar circular -----------------------------------------------------------------------------------------
def _caso_circular():
    """PC Ø 40 com centro em (0; 0). V3 vertical em x = 0,148 (14,8 cm do centro: corta o círculo, como a V3 da OBRA-9 a 15 cm), de (0,148; −0,2225) a (0,148; 4); V2 horizontal em y = −0,2225 (o círculo vai até −0,20: eixo
    2,25 cm fora), de (0,148; −0,2225) a (4; −0,2225). As duas nascem no mesmo nó, como «4P26» no LDF do Subsolo."""
    proj, ed = _edificio("Circular")
    fund, ter, cob = ed.pavimentos
    _pilar(ed, "PC", 0.0, 0.0, fund, cob, b=0.40, h=0.40, forma="Circular")
    _pilar(ed, "P1", 4.0, -0.2225, fund, cob)
    _pilar(ed, "P2", 0.148, 4.0, fund, cob)
    ter.vigas.append(el.Viga("V2", b=0.19, h=0.50, pontos=[(0.148, -0.2225), (4.0, -0.2225)]))
    ter.vigas.append(el.Viga("V3", b=0.19, h=0.50, pontos=[(0.148, -0.2225), (0.148, 4.0)]))
    return proj, ed, ter


def test_viga_com_eixo_fora_do_pilar_circular_nao_apoia_nele():
    proj, ed, ter = _caso_circular()
    s = _gerar(proj, ed, ter)
    apoios = _apoios(s, ed)
    assert ("V3", "PC") in apoios                     # GREFOR.LST: «Viga 3 apoio pilar 26»
    assert ("V2", "PC") not in apoios                 # sem linha da V2 no GREFOR.LST
    assert "K3-G7-CIRCULAR-FORA" not in {d.codigo for d in s.diagnosticos}
    _resolve(proj, ed, ter)


def test_viga_que_corta_o_circulo_continua_apoiada():
    """A V2 descida para y = −0,15 (eixo 5 cm dentro do círculo): apoia no PC, com a corda (D-794)."""
    proj, ed, ter = _caso_circular()
    v2 = next(v for v in ter.vigas if v.nome == "V2")
    v2.pontos = [(0.148, -0.15), (4.0, -0.15)]
    next(v for v in ter.vigas if v.nome == "V3").pontos = [(0.148, -0.15), (0.148, 4.0)]
    next(p for p in ed.pilares if p.nome == "P1").y = -0.15
    s = _gerar(proj, ed, ter)
    assert {("V2", "PC"), ("V3", "PC")} <= _apoios(s, ed)
    _resolve(proj, ed, ter)


# --- D-1432: vigas sobrepostas no mesmo pilar ------------------------------------------------------------------------
def _caso_sobrepostas():
    """PB 25 × 14 (25 em x) com centro em (0; 0) e P1 igual em (0; −3), como o P202 e o P204 da OBRA-13. VA
    (rebaixada 1,5 m) de (0,055; −3) a (0,055; 2), com vértice em (0,055; −0,00024); VB (topo) de (0,055; −3) a
    (0,055; −0,00024), terminando dentro do PB, 0,24 mm antes da projeção do centro (como a V309 no P202). P2 no fim
    da VA. Pontas dos trechos rígidos: a face do PB menos 0,3·h nas duas vigas, a menos de 0,06 mm uma da outra."""
    proj, ed = _edificio("Sobrepostas")
    fund, ter, cob = ed.pavimentos
    for nome, y in (("PB", 0.0), ("P1", -3.0)):
        _pilar(ed, nome, 0.0, y, fund, cob, b=0.25, h=0.14)
    _pilar(ed, "P2", 0.055, 2.0, fund, cob)
    ter.vigas.append(el.Viga("VA", b=0.14, h=0.20, dfs=1.5,
                             pontos=[(0.055, -3.0), (0.055, -0.00024), (0.055, 2.0)]))
    ter.vigas.append(el.Viga("VB", b=0.14, h=0.20, pontos=[(0.055, -3.0), (0.055, -0.00024)]))
    return proj, ed, ter


def test_vigas_sobrepostas_cada_uma_com_o_seu_apoio_no_pilar():
    proj, ed, ter = _caso_sobrepostas()
    s = _gerar(proj, ed, ter)
    assert {("VA", "PB"), ("VB", "PB"), ("VA", "P1"), ("VB", "P1")} <= _apoios(s, ed)
    _resolve(proj, ed, ter)                           # antes: Bloqueado S2-ELO-APOIO


# --- D-1431: pilar que nasce a milímetros do nó da viga --------------------------------------------------------------
def _caso_nascendo(x_pilar):
    """V1 de (0; 0) a (6; 0) entre P1 e P2; V2 de (3; −2) a (3; 2) entre P3 e P4, cruzando a V1 em x = 3; PN 19 × 30
    nasce na V1 em (x_pilar; 0) no Térreo e vai à Cobertura."""
    proj, ed = _edificio("Nascendo")
    fund, ter, cob = ed.pavimentos
    for nome, (x, y) in zip(("P1", "P2", "P3", "P4"), ((0.0, 0.0), (6.0, 0.0), (3.0, -2.0), (3.0, 2.0))):
        _pilar(ed, nome, x, y, fund, cob)
    pn = _pilar(ed, "PN", x_pilar, 0.0, ter, cob, b=0.19, h=0.30)
    pn.nasce_em = el.APOIOS_PILAR[1]
    ter.vigas.append(el.Viga("V1", b=0.30, h=0.50, pontos=[(0.0, 0.0), (6.0, 0.0)]))
    ter.vigas.append(el.Viga("V2", b=0.30, h=0.50, pontos=[(3.0, -2.0), (3.0, 2.0)]))
    return proj, ed, ter


def _xs_da_viga(s, ed, nome):
    vid = next(v.id for pav in ed.pavimentos for v in pav.vigas if v.nome == nome)
    return sorted({round(s.no(n).x, 6) for b in s.barras_de(vid) for n in (b.no_i, b.no_j)})


def test_pilar_nascendo_a_5_mm_do_cruzamento_nasce_no_no_do_cruzamento():
    proj, ed, ter = _caso_nascendo(2.995)
    s = _gerar(proj, ed, ter)
    xs = _xs_da_viga(s, ed, "V1")
    assert 3.0 in xs and 2.995 not in xs              # o nó do nascimento é o do cruzamento («49RP105 49RV904»)
    assert min(b - a for a, b in zip(xs, xs[1:])) > 0.01
    _resolve(proj, ed, ter)


def test_pilar_nascendo_longe_do_cruzamento_fica_no_centroide():
    """PN em (2,5; 0): o cruzamento (x = 3) está fora do contorno dele; o nó continua no centroide."""
    proj, ed, ter = _caso_nascendo(2.5)
    s = _gerar(proj, ed, ter)
    assert {2.5, 3.0} <= set(_xs_da_viga(s, ed, "V1"))


# --- D-1434: linhas de laje a 8 mm de uma estação --------------------------------------------------------------------
def _caso_8_mm(espacamento=0.3527):
    """O caso da D-1224 com a malha da maciça a 0,3527 m: a linha y = 3 × 0,3527 = 1,0581 chega à V4 a 8,1 mm da
    vigota da treliçada em y = 1,05 (a meio intereixo do bordo: 0,21 + 2 × 0,42)."""
    proj, ed = _edificio("Oito milímetros", pavimentos=("Fundação", "Cobertura"))
    proj.criterios.append(Criterio("grelha_espacamento_macica", espacamento, "edifício", ed.id))
    fund, cob = ed.pavimentos
    for i, (x, y) in enumerate(((0.0, 0.0), (3.0, 0.0), (6.0, 0.0), (6.0, 2.4), (3.0, 2.4), (0.0, 2.4)), start=1):
        _pilar(ed, f"P{i}", x, y, fund, fund)
    for nome, pts in (("V1", [(0.0, 0.0), (6.0, 0.0)]), ("V2", [(0.0, 2.4), (6.0, 2.4)]),
                      ("V3", [(0.0, 0.0), (0.0, 2.4)]), ("V4", [(3.0, 0.0), (3.0, 2.4)]),
                      ("V5", [(6.0, 0.0), (6.0, 2.4)])):
        cob.vigas.append(el.Viga(nome, b=0.20, h=0.50, pontos=pts))
    cob.lajes.append(el.Laje("L1", tipo="Maciça", contorno=[(0.0, 0.0), (3.0, 0.0), (3.0, 2.4), (0.0, 2.4)],
                             espessura=0.12))
    forma = FormaNervura("TR12", "Teste", "unidirecional", 0.12, 0.42, 0.30, 0.33)
    cob.lajes.append(el.Laje("L2", tipo="Treliçada", contorno=[(3.0, 0.0), (6.0, 0.0), (6.0, 2.4), (3.0, 2.4)],
                             espessura=0.16, nervura=el.NervuraLaje(forma, 0.04, 0.0, 0.0)))
    return proj, ed, cob


def test_linhas_a_8_mm_na_mesma_viga_usam_o_mesmo_no():
    """Com a distância de 1 cm da D-1434 (critério `grelha_distancia_estacoes_viga`; o padrão passou a 4 mm, como o
    TQS V26, na D-2350)."""
    proj, ed, cob = _caso_8_mm()
    proj.criterios.append(Criterio("grelha_distancia_estacoes_viga", 0.010, "edifício", ed.id))
    s = _gerar(proj, ed, cob)
    v4 = next(v for v in cob.vigas if v.nome == "V4")
    ys = sorted({round(s.no(n).y, 6) for b in s.barras_de(v4.id) for n in (b.no_i, b.no_j)})
    assert [(a, b) for a, b in zip(ys, ys[1:]) if b - a < 0.01] == []
    assert len({1.05, 1.0581} & set(ys)) == 1


def test_grelha_do_gerador_continua_a_mesma_fora_destes_casos():
    """Sem pilar circular, vigas sobrepostas, nascimento perto de nó nem linhas a menos de 1 cm, nada muda: a grelha
    da D-1224 (linhas a 3 mm) continua com um nó só."""
    from tests.test_grelha_nos_proximos_viga_d1224 import _caso
    proj, ed, cob = _caso()
    s = grelha.gerar(proj, ed, cob.id)
    v4 = next(v for v in cob.vigas if v.nome == "V4")
    ys = sorted({round(s.no(n).y, 6) for b in s.barras_de(v4.id) for n in (b.no_i, b.no_j)})
    assert len({1.05, 1.053} & set(ys)) == 1
