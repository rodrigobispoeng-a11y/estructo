"""K.5: dado da vista analítica (estructo/analitico/vista.py). Oráculos à mão: eixos locais pela seção 2.3 do
MODELO-ANALITICO, pontas pelo offset, setas proporcionais à carga."""
import math

import pytest

from estructo.analitico import contrato as ct
from estructo.analitico import vista

LIVRE = (False,) * 6


def _no(ident, x, y=0.0, z=0.0):
    return ct.NoAnalitico(ident, x, y, z, ct.TODOS_GL, "1", "P", 1, ())


def _barra(ident, i, j, v_ref, *, tipo="portico", motivo="trecho_viga", off_i=None, off_j=None):
    return ct.BarraAnalitica(ident, tipo, i, j, v_ref, "S", "M", "Euler", LIVRE, LIVRE, None, None, off_i, off_j, (),
                             "", (ct.OrigemAnalitica(f"E-{ident}", 1, "barra", None, 1, 1, motivo),))


def _vinc(ident, no, restr, molas=(), regra=None):
    return ct.Vinculo(ident, no, restr, molas, "", False, (ct.OrigemAnalitica("P1", 1, "apoio", None, 1, 1, "t"),), regra)


def _snap(nos, barras, vinculos=(), offsets=(), cargas=(), diafragmas=()):
    return ct.AnalysisSnapshot(ct.VERSAO_ESQUEMA, 1, "h", "IV", "t", (), tuple(nos), tuple(barras), (), (),
                               tuple(offsets), tuple(vinculos), (), (), (), tuple(cargas), tuple(diafragmas))


def test_eixos_locais_da_viga_horizontal():
    """Viga de (0,0,3) a (4,0,3), v_ref = Z: x = (1,0,0), z = (0,0,1), y = z × x = (0,1,0)."""
    b = _barra("V", "A", "B", (0.0, 0.0, 1.0))
    assert vista.eixos_locais(b, (0, 0, 3), (4, 0, 3)) == ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))


def test_eixos_locais_da_viga_em_rampa():
    """Viga de (0,0,0) a (3,0,4) (rampa 4/5), v_ref = Z: x = (0,6; 0; 0,8); z = Z − (Z·x)x = (−0,48; 0; 0,36) →
    |(−0,48; 0; 0,36)| = 0,6 → (−0,8; 0; 0,6); y = z × x = (0; 1; 0)."""
    b = _barra("V", "A", "B", (0.0, 0.0, 1.0))
    x, y, z = vista.eixos_locais(b, (0, 0, 0), (3, 0, 4))
    assert x == pytest.approx((0.6, 0.0, 0.8)) and z == pytest.approx((-0.8, 0.0, 0.6))
    assert y == pytest.approx((0.0, 1.0, 0.0))


def test_eixos_locais_do_pilar_girado():
    """Pilar de (0,0,0) a (0,0,3), girado 30°: o gerador grava v_ref = (−sen 30°, cos 30°, 0) = direção de h = z
    local (ADR-0009, seção D); y = z × x = (−s, c, 0) × (0, 0, 1) = (c, s, 0), a direção de b."""
    c, s = math.cos(math.radians(30)), math.sin(math.radians(30))
    b = _barra("P", "A", "B", (-s, c, 0.0), motivo="lance_pilar")
    x, y, z = vista.eixos_locais(b, (0, 0, 0), (0, 0, 3))
    assert x == (0.0, 0.0, 1.0)
    assert y == pytest.approx((c, s, 0.0)) and z == pytest.approx((-s, c, 0.0))


def test_tracos_pelo_trecho_deformavel_e_trechos_rigidos():
    """Viga de A (0,0,3) a B (5,0,3) com offsets de 0,2 m nas duas pontas: traço deformável de x = 0,2 a 4,8 e dois
    traços rígidos (A → 0,2 e B → 4,8)."""
    offs = [ct.Offset("OI", "A", (0.2, 0.0, 0.0), "face_pilar", (0.2, 0.0, 3.0), "t"),
            ct.Offset("OJ", "B", (-0.2, 0.0, 0.0), "face_pilar", (4.8, 0.0, 3.0), "t")]
    s = _snap([_no("A", 0.0, z=3.0), _no("B", 5.0, z=3.0)],
              [_barra("V", "A", "B", (0.0, 0.0, 1.0), off_i="OI", off_j="OJ")], offsets=offs)
    c = vista.montar([s])
    porc = {t.tipo: [] for t in c.tracos}
    for t in c.tracos:
        porc[t.tipo].append((t.a, t.b))
    assert porc["viga"] == [((0.2, 0.0, 3.0), (4.8, 0.0, 3.0))]
    assert sorted(porc["rigido"]) == [((0.0, 0.0, 3.0), (0.2, 0.0, 3.0)), ((5.0, 0.0, 3.0), (4.8, 0.0, 3.0))]
    (tri,) = c.triedros
    assert tri.origem == pytest.approx((2.5, 0.0, 3.0))
    assert tri.x == pytest.approx((0.3, 0.0, 0.0))            # min(0,3; 4,6/4)
    assert c.contagem == {"nós": 2, "barras": 1, "vínculos": 0, "cargas": 0}


def test_tipos_de_traco_e_de_apoio():
    nos = [_no("A", 0.0), _no("B", 0.0, z=3.0), _no("C", 4.0, z=3.0), _no("D", 4.0, z=3.0), _no("E", 4.0)]
    barras = [_barra("P", "A", "B", (1.0, 0.0, 0.0), motivo="lance_pilar"),
              _barra("V", "B", "C", (0.0, 0.0, 1.0)),
              _barra("L", "C", "E", (0.0, 0.0, 1.0), tipo="grelha_laje"),
              _barra("G", "C", "E", (0.0, 0.0, 1.0), tipo="grelha_viga"),
              _barra("R", "C", "D", (0.0, 0.0, 1.0), tipo="elo_rigido")]
    vinc = [_vinc("V1", "A", (True,) * 6), _vinc("V2", "B", (True, True, True, False, False, False)),
            _vinc("V3", "C", (False, False, True, False, False, False)),
            _vinc("V4", "D", (False, False, True, False, False, False), regra=ct.MolaLigacao("G7", 1.0, 4.0)),
            _vinc("V5", "E", (False,) * 6, molas=(("UZ", 100.0),))]
    c = vista.montar([_snap(nos, barras, vinc)])
    assert sorted(t.tipo for t in c.tracos) == ["elo", "laje", "pilar", "viga", "viga"]
    assert sorted(a.tipo for a in c.apoios) == ["apoio_z", "articulado", "engaste", "mola", "mola"]
    assert len(c.triedros) == 4                                    # o elo rígido não tem eixos


def test_setas_das_cargas_do_caso():
    """Duas barras: 10 kN/m e 5 kN/m para baixo no caso PP; 3 kN/m no Variável. Com o caso PP e seta máxima de
    0,6 m: seta da primeira com 0,6 m e da segunda com 0,3 m, ponta no meio da barra, cauda acima."""
    nos = [_no("A", 0.0, z=3.0), _no("B", 4.0, z=3.0), _no("C", 8.0, z=3.0)]
    barras = [_barra("V1", "A", "B", (0.0, 0.0, 1.0)), _barra("V2", "B", "C", (0.0, 0.0, 1.0))]
    cargas = [ct.CargaBarra("Q1", "PP", "V1", (0.0, 0.0, -10.0), ()), ct.CargaBarra("Q2", "PP", "V2", (0.0, 0.0, -5.0), ()),
              ct.CargaBarra("Q3", "Variável", "V1", (0.0, 0.0, -3.0), ())]
    s = _snap(nos, barras, cargas=cargas)
    assert vista.montar([s]).setas == ()                            # sem caso, sem setas
    c = vista.montar([s], caso="PP")
    assert c.casos == ("PP", "Variável")
    setas = {x.barra_id: x for x in c.setas}
    assert setas["V1"].ponta == pytest.approx((2.0, 0.0, 3.0)) and setas["V1"].cauda == pytest.approx((2.0, 0.0, 3.6))
    assert setas["V2"].ponta == pytest.approx((6.0, 0.0, 3.0)) and setas["V2"].cauda == pytest.approx((6.0, 0.0, 3.3))
    assert setas["V1"].q == 10.0


def test_diafragma_e_mestre():
    nos = [_no("A", 0.0, z=3.0), _no("B", 4.0, z=3.0), _no("M", 2.0, z=3.0)]
    dia = ct.DiafragmaRigido("D", "M", ("A", "B"), ("UX", "UY", "RZ"), "P", 1, "1", ())
    c = vista.montar([_snap(nos, [_barra("V", "A", "B", (0.0, 0.0, 1.0))], diafragmas=[dia])])
    assert sorted(c.diafragma) == [((2.0, 0.0, 3.0), (0.0, 0.0, 3.0)), ((2.0, 0.0, 3.0), (4.0, 0.0, 3.0))]
    assert [m.no_id for m in c.marcas if m.mestre] == ["M"]


def test_grelha_do_exemplo_tem_vigas_e_lajes():
    """Integração: a grelha de uma planta do edifício-exemplo vira traços de viga e de laje, com apoios."""
    from pathlib import Path

    from estructo.analitico import grelha
    from estructo.modelo import arquivo
    proj = arquivo.abrir(Path(__file__).resolve().parent.parent / "exemplos" / "Edificio-exemplo-3D.estr")
    ed = proj.edificios[0]
    pav = next(p for p in ed.pavimentos if p.lajes)
    s = grelha.gerar(proj, ed, pav.id)
    c = vista.montar([s])
    tipos = {t.tipo for t in c.tracos}
    assert {"viga", "laje"} <= tipos and c.apoios
    assert c.contagem["barras"] == len(s.barras)
    assert c.aviso.startswith("Modelo analítico")


def test_cena3d_desliga_ou_deixa_transparente_o_solido():
    """K.5: o sólido físico sob a vista analítica: desligado esconde todos os elementos no renderer; transparente
    deixa todos transparentes com a opacidade pedida; normal volta ao ocultar/isolar da vista."""
    from pathlib import Path

    from estructo.cena3d import Cena3D, RendererNulo
    from estructo.modelo import arquivo
    proj = arquivo.abrir(Path(__file__).resolve().parent.parent / "exemplos" / "Edificio-exemplo-3D.estr")
    r = RendererNulo()
    cena = Cena3D(r)
    cena.carregar(proj.edificios[0])
    todos = frozenset(cena.por_elemento)
    um = sorted(todos)[0]
    cena.ocultar([um])
    cena.definir_solido("desligado")
    assert r.escondidos == todos and r.transparentes == frozenset()
    cena.definir_solido("transparente", 0.2)
    assert r.escondidos == frozenset([um]) and r.transparentes == todos - {um}
    cena.definir_solido("normal")
    assert r.escondidos == frozenset([um]) and r.transparentes == frozenset()
    with pytest.raises(ValueError):
        cena.definir_solido("meio")


def test_modelos_do_edificio_exemplo():
    """O pórtico e uma grelha por planta com vigas ou lajes (a Fundação do exemplo não tem nenhuma)."""
    from pathlib import Path

    from estructo.modelo import arquivo
    proj = arquivo.abrir(Path(__file__).resolve().parent.parent / "exemplos" / "Edificio-exemplo-3D.estr")
    ed = proj.edificios[0]
    modelos = vista.modelos_do_edificio(ed)
    com = [p for p in sorted(ed.pavimentos, key=lambda p: p.cota) if p.vigas or p.lajes]
    assert modelos == [("Pórtico espacial", "")] + [(f"Grelha • {p.nome}", p.id) for p in com]
    s = vista.gerar_modelo(proj, ed, "")
    assert s.estrategia == "IV" and s.cargas
    g = vista.gerar_modelo(proj, ed, com[0].id)
    assert g.estrategia == "IV_grelha" and g.cargas


def test_elemento_criado_com_o_solido_desligado_tambem_sai_do_desenho():
    """Revisão do K.5: com a vista analítica aberta (sólido desligado), um elemento criado na janela principal chega
    pela diferença e não pode aparecer opaco por cima; com o sólido transparente, entra transparente."""
    from estructo.cena3d import Cena3D, RendererNulo
    from estructo.modelo import Edificio, Pavimento
    from estructo.modelo import comandos as cm
    from estructo.modelo.elementos import Viga
    e = Edificio("T", "Residencial", pavimentos=[Pavimento("Térreo", 0.0, 3.0, "Térreo"),
                                                 Pavimento("Tipo", 3.0, 3.0, "Tipo")])
    r = RendererNulo()
    cena = Cena3D(r)
    cena.carregar(e)
    cena.definir_solido("desligado")
    v = Viga("V1", b=0.14, h=0.50, pontos=[(0.0, 0.0), (4.0, 0.0)])
    dif = cm.criar(e, v, e.pavimentos[1].id)
    cm.aplicar(e, dif)
    cena.aplicar(dif)
    assert v.id in r.escondidos
    cena.definir_solido("transparente")
    v2 = Viga("V2", b=0.14, h=0.50, pontos=[(0.0, 2.0), (4.0, 2.0)])
    dif = cm.criar(e, v2, e.pavimentos[1].id)
    cm.aplicar(e, dif)
    cena.aplicar(dif)
    assert v2.id in r.transparentes and not r.escondidos


def test_rotulos_um_por_elemento_e_nivel():
    """K.5c: nomes dos elementos nas barras. Oráculo à mão: P1 com dois lances (0–3 e 3–6) dá 2 rótulos, no meio de
    cada lance; V1 de (0,0,3) a (4,0,3) em duas barras (0–2 e 2–4): meios (1,0,3) e (3,0,3), meio médio (2,0,3), os
    dois à mesma distância, vence o menor, (1,0,3); a laje L1 com 3 barras dá 1 rótulo; o elo e o elemento oculto, nada."""
    from estructo.analitico.vista import CenaAnalitica, Traco, rotulos
    tr = (Traco((0, 0, 0), (0, 0, 3), "pilar", "b1", "p1"), Traco((0, 0, 3), (0, 0, 6), "pilar", "b2", "p1"),
          Traco((0, 0, 3), (2, 0, 3), "viga", "b3", "v1"), Traco((2, 0, 3), (4, 0, 3), "viga", "b4", "v1"),
          Traco((0, 1, 3), (1, 1, 3), "laje", "b5", "l1"), Traco((1, 1, 3), (2, 1, 3), "laje", "b6", "l1"),
          Traco((2, 1, 3), (3, 1, 3), "laje", "b7", "l1"), Traco((4, 0, 3), (4, 0, 3.2), "elo", "b8", "v1"),
          Traco((5, 0, 0), (5, 0, 3), "pilar", "b9", "p2"))
    nomes = {"p1": "P1", "v1": "V1", "l1": "L1", "p2": "P2"}
    r = rotulos(CenaAnalitica(tracos=tr), nomes, ocultos={"p2"})
    assert [(x.texto, x.p) for x in r if x.tipo == "pilar"] == [("P1", (0, 0, 1.5)), ("P1", (0, 0, 4.5))]
    assert [(x.texto, x.p) for x in r if x.tipo == "viga"] == [("V1", (1, 0, 3))]
    assert [(x.texto, x.p) for x in r if x.tipo == "laje"] == [("L1", (1.5, 1, 3))]
    assert len(r) == 4
    assert [x.texto for x in rotulos(CenaAnalitica(tracos=tr), nomes, tipos=("viga",))] == ["V1"]
