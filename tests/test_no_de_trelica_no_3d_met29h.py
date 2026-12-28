"""MET.29h: o nó de treliça da calculadora nas ligações do projeto e no 3D, com a macro «Chapa de nó» (D-3267).

O 3D se confere contra a geometria da análise (`lt.montar`), que é outro código, nos eixos do nó: X do apoio para fora e Z ao longo dele. As outras medidas
são contas à mão com o catálogo, em mm: W 150 × 22,5 (d 152, bf 152, tw 5,8, tf 6,6), L 2" × 3/16" (b 50,8, t 4,76, centro de gravidade a 14,5 da quina).
"""
from __future__ import annotations

import copy
import math
from dataclasses import replace

import numpy as np
import pytest
from shapely.geometry import Polygon
from test_ligacoes_do_projeto_met29 import galpao, importar, leitura, macro

from estructo.aco import ligacao_guardada as gd
from estructo.aco import ligacao_mef as lm
from estructo.aco import ligacao_tipos as lt
from estructo.aplicacoes import importar_ligacoes as il
from estructo.aplicacoes import ligacoes_do_portico as lp
from estructo.aplicacoes import ligacoes_do_projeto as lj
from estructo.geometria import ligacoes_metalicas as gl
from estructo.geometria import pecas_de_aco as pa
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import ligacoes_modelo as lgm
from estructo.modelo import ligacoes_projeto as lgp
from estructo.modelo import nos_metalicos as nm

L2, W15, U6 = 'L 2" × 3/16"', "W 150 × 22,5", 'U 6" × 12,20'
NO_PLANO, PERPENDICULAR = "No plano do treliçado", "Perpendicular ao treliçado"


def com_pilar(alma: str = PERPENDICULAR, **valores):
    """O galpão com um pilar treliçado de 6 m ao lado: dois banzos W 150 × 22,5 a 0,60 m e diagonais em zigue-zague a cada 0,60 m."""
    g = galpao()
    g.h.executar(cj.lancar(g.e, cj.ConjuntoMetalico("PT1", cj.PILAR, [(20.0, 0.0, 0.0), (20.0, 0.0, 6.0)], parametros={"alma": alma, **valores})))
    return g


def nos(g, calculaveis: bool = True):
    return [x for x in lp.lugares(g.e) if x.barras and x.calculavel is calculaveis]


def no_da_altura(g, z: float):
    return next(x for x in nos(g) if x.ponto[2] == pytest.approx(z))


def nomes(g, x):
    return lj.nome_do_lugar(g.e, x.pecas)


def aprovada(g, x):
    x = copy.deepcopy(x)
    x.origem, x.modelo = lgp.DIGITADOS, ""
    x.resultado = {"ok": True, "aproveitamento": 0.8, "assinatura": lgp.assinatura(x.entrada)}
    g.h.executar(lgp.guardar(g.e, x))
    return next(y for y in g.e.ligacoes_projeto if y.id == x.id)


def trocar(x, **mudar):
    """`x` com o detalhe mudado, como na calculadora."""
    p = gd.ler(x.entrada)
    for k, v in mudar.items():
        setattr(p, k, v)
    y = copy.deepcopy(x)
    y.entrada = gd.guardar(p)
    return y


def test_chapas_de_nos_vizinhos_que_se_sobrepoem_sao_choque():
    """Nós a 1,20 m no mesmo banzo, com chapas de 1,29 m: 90 mm em comum, na folga de 9 a 10 mm entre a mesa e o canto delas."""
    from estructo.aco import conferencia_modelo as cf
    g = com_pilar()
    banzo = nos(g)[0].pecas[0]
    for x in [x for x in nos(g) if x.pecas[0] == banzo]:
        aprovada(g, trocar(lj.nova(leitura(g), [x]), altura_chapa=1290.0))
    importar(g)
    batem = [c for c in cf.conferir(g.e) if c.tipo == cf.CHOQUE]
    assert batem and all(n.endswith(".CH") for c in batem for n in c.nomes) and all("× 90 mm" in c.texto for c in batem)


def eixos_do_no(g, x):
    """X e Z do nó: o apoio é o eixo Z; o sentido é o que faz os ângulos da ligação baterem com as barras."""
    por_id = {b.id: b for b in g.e.barras_metalicas}
    d = []
    for i in x.pecas[1:]:
        b = por_id[i]
        a, c = (np.array(b.inicio), np.array(b.fim)) if math.dist(b.inicio, x.ponto) < math.dist(b.fim, x.ponto) else (np.array(b.fim), np.array(b.inicio))
        d.append((c - a) / np.linalg.norm(c - a))
    for s in (1.0, -1.0):
        Z = np.array([0.0, 0.0, s])
        X = d[0] - (d[0] @ Z) * Z
        X = X / np.linalg.norm(X)
        if all(math.degrees(math.atan2(q @ Z, q @ X)) == pytest.approx(b.angulo, abs=0.006) for q, b in zip(d, x.barras)):
            return X, Z
    raise AssertionError("os ângulos não são os das barras")


def conferir_no_3d(g, ligacao, k: int = 0):
    """A chapa, os furos, a solda e as barras do 3D contra as da análise, em mm."""
    p = gd.ler(ligacao.entrada)
    analise = lt.montar(p)
    m = macro(g, ligacao, k)
    x = next(q for q in lp.lugares(g.e) if q.pecas == tuple(ligacao.lugares[k].pecas))
    X, Z = eixos_do_no(g, x)
    no = np.array(x.ponto)
    vista = lambda q: (1000 * float((np.array(q) - no) @ X), 1000 * float((np.array(q) - no) @ Z))  # noqa: E731
    c = next(q for q in g.e.chapas_metalicas if q.id == m.criadas["CH"])
    no3d = Polygon([vista(c.ponto(a, b, 0.0)) for a, b in c.contorno])
    calculada = Polygon([(1000 * q[0], 1000 * q[2]) for q in analise.peca(lt.CHAPA_DE_NO).poligonos[0]])
    assert no3d.symmetric_difference(calculada).area < 0.002 * calculada.area and no3d.hausdorff_distance(calculada) < 0.3
    assert c.espessura == p.t_chapa and c.aco == p.aco_chapa.nome
    furos = sorted(tuple(np.round(vista(q), 1)) for grupo in g.e.parafusos_metalicos if grupo.id in m.criadas.values() for q in grupo.lugares)
    assert np.array(furos) == pytest.approx(np.array(sorted((round(1000 * b.centro[0], 1), round(1000 * b.centro[2], 1)) for b in analise.parafusos)), abs=0.15)
    # as barras: de onde começam até a ponta da chapa, com a mesma borda dos dois lados
    r = lt.comeco_das_barras(p)
    prismas = pa.prismas(g.e, set(x.pecas[1:]))
    for i, d, b, inicio, na_analise in zip(x.pecas[1:], p.diagonais, x.barras, r, lt._barras_na_chapa(p, lt._face(p))):  # noqa: SLF001
        [q] = [w for w in prismas if w.id == i]
        a = math.radians(d.angulo)
        u, n = np.array([math.cos(a), math.sin(a)]), np.array([-math.sin(a), math.cos(a)])
        pontos = np.array([vista(v) for f in q.faces for v in f])
        meus = pontos[pontos @ u < 1000 * (q.s1 - q.s0) / 2]
        assert min(meus @ u) == pytest.approx(inicio, abs=1.5)
        no_calculo = 1000 * np.array(na_analise.contorno().exterior.coords)
        assert (min(meus @ n), max(meus @ n)) == pytest.approx((min(no_calculo @ n), max(no_calculo @ n)), abs=0.5)
    solda = next(s for s in g.e.soldas_metalicas if s.id == m.criadas["S"])
    assert solda.perna == pytest.approx(p.solda_alma * math.sqrt(2), abs=0.06)
    return m


# --- os lugares ---------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("alma, apoio", ((PERPENDICULAR, lt.ALMA), (NO_PLANO, lt.MESA)))
def test_nos_do_pilar_trelicado(alma, apoio):
    """Zigue-zague a 45°: em cada nível intermediário duas diagonais saem para o mesmo lado, uma para cima e outra para baixo."""
    g = com_pilar(alma)
    meio = [x for x in nos(g) if 0.1 < x.ponto[2] < 5.9]
    assert [x.ponto[2] for x in meio] == pytest.approx([0.6 * k for k in range(1, 10)])
    for x in meio:
        assert x.no == lgp.TRELICA and x.apoio == apoio and x.perfis == (L2, W15) and [b.angulo for b in x.barras] == [45.0, -45.0]
        # as duas barras foram lançadas em sentidos opostos: uma aba encosta em cada face da chapa
        assert [b.atras for b in x.barras] == [False, True]
    assert len({x.iguais for x in meio}) == 1
    assert nomes(g, meio[0]) == "PT1-D2 e PT1-D1 com PT1-BZ2"


def test_a_dupla_barra_e_apoio_some_da_lista_quando_ha_o_no():
    """Cada ponta de diagonal entra num nó só, e o par dela com o banzo ou com a outra diagonal não se repete."""
    g = com_pilar()
    meus = {b.id for b in g.e.barras_metalicas}
    todos = [x for x in lp.lugares(g.e) if set(x.pecas) & meus and x.no != lgp.BASE]           # o pé de cada banzo tem a placa de base dele (MET.20o)
    assert todos and all(x.barras for x in todos)
    pontas = [i for x in todos for i in x.pecas[1:]]
    assert len(pontas) == 2 * len(set(pontas)) == 2 * 11                              # 10 diagonais e a travessa do topo


def test_no_na_ponta_do_banzo_diz_que_a_chapa_nao_cabe():
    motivos = {x.motivo for x in nos(com_pilar(), calculaveis=False)}
    assert motivos == {"a chapa de nó passaria da ponta de PT1-BZ1", "a chapa de nó passaria da ponta de PT1-BZ2"}


def contraventado(perfil: str = L2, viga: bool = False, angulo: float = 0.0):
    """O galpão com uma diagonal do meio do 1º lance do P1 ao meio do P2."""
    g = galpao()
    if not viga:
        for pav in g.e.pavimentos:
            pav.vigas.clear()
    a, b = ((0.0, 0.0, 1.0), (6.0, 0.0, 3.0 if not viga else 3.6))
    g.e.barras_metalicas.append(bm.BarraMetalica("CV1", inicio=a, fim=b, perfil=perfil, funcao="Contraventamento", angulo=angulo))
    return g


def test_contraventamento_de_uma_barra_so():
    """De (0; 1) a (6; 3): 18,4° com a horizontal nas duas pontas. A ponta de cima vista de cabeça para baixo é a de baixo."""
    g = contraventado()
    dois = nos(g)
    assert len(dois) == 2 and [x.barras[0].angulo for x in dois] == [round(math.degrees(math.atan2(2, 6)), 2)] * 2
    assert dois[0].iguais[:3] == dois[1].iguais[:3] and nomes(g, dois[0]) == "CV1 com P1"


@pytest.mark.parametrize("angulo, trata", ((0.0, True), (math.pi / 2, False)))
def test_perfil_u_so_com_a_alma_na_chapa(angulo, trata):
    g = contraventado(U6, angulo=angulo)
    assert len(nos(g)) == (2 if trata else 0)
    if not trata:
        assert all("gire o perfil para a alma encostar" in x.motivo for x in nos(g, False))


def test_canto_com_a_viga_fica_com_o_motivo():
    [x] = [x for x in nos(contraventado(viga=True), False)]
    assert "chega ao mesmo canto" in x.motivo


# --- a ligação e o 3D ---------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("alma", (PERPENDICULAR, NO_PLANO))
def test_o_detalhe_calculado_e_o_do_3d_em_todos_os_nos(alma):
    g = com_pilar(alma)
    meio = [x for x in nos(g) if 0.1 < x.ponto[2] < 5.9]
    x = aprovada(g, lj.nova(leitura(g), meio))
    r = importar(g)
    assert not r.fora and r.lugares == 9
    x = next(y for y in g.e.ligacoes_projeto if y.id == x.id)
    for k in range(9):
        conferir_no_3d(g, x, k)
    assert il.situacao(g.e, x).nome == il.NO_3D
    g.h.desfazer()
    assert not g.e.ligacoes_metalicas and not g.e.chapas_metalicas


def test_detalhe_mudado_na_calculadora():
    """Três parafusos numa barra e dois na outra, chapa e solda maiores, furo a 28 mm da quina: o 3D acompanha e refaz a mesma chapa."""
    g = com_pilar(NO_PLANO)
    x = aprovada(g, lj.nova(leitura(g), [no_da_altura(g, 1.2)]))
    assert importar(g).lugares == 1
    antes = macro(g, next(y for y in g.e.ligacoes_projeto if y.id == x.id)).id
    d = gd.ler(x.entrada).diagonais
    d[0].n, d[1].gabarito = 3, 28.0
    x = aprovada(g, trocar(x, diagonais=d, t_chapa=12.5, solda_alma=6.0, altura_chapa=260.0, entre_furos=45.0, folga=20.0))
    assert not importar(g).fora
    x = next(y for y in g.e.ligacoes_projeto if y.id == x.id)
    m = conferir_no_3d(g, x)
    assert m.id == antes and len(g.e.ligacoes_metalicas) == 1
    assert sorted(len(q.lugares) for q in g.e.parafusos_metalicos) == [2, 3]


def test_perfil_u_com_duas_filas_e_com_uma():
    """U 6" com a alma na chapa: duas filas a 0,55 · 152 ≈ 85 mm, simétricas no eixo, ou uma só no meio."""
    g = contraventado(U6)
    x = aprovada(g, lj.nova(leitura(g), nos(g)[:1]))
    assert not importar(g).fora
    x = next(y for y in g.e.ligacoes_projeto if y.id == x.id)
    assert macro(g, x).parametros["gabaritos"] == "85" and len(g.e.parafusos_metalicos[0].lugares) == 4
    conferir_no_3d(g, x)
    d = gd.ler(x.entrada).diagonais
    d[0].gabarito = 0.0
    x = aprovada(g, trocar(x, diagonais=d))
    assert not importar(g).fora and len(g.e.parafusos_metalicos[0].lugares) == 2
    conferir_no_3d(g, next(y for y in g.e.ligacoes_projeto if y.id == x.id))


def test_o_centro_de_gravidade_da_cantoneira_fica_na_linha_lancada():
    """Da quina ao centro de gravidade são 14,5 mm no catálogo; pelo meio do perfil seriam 25,4. A diferença é o que a barra anda no plano da chapa."""
    g = com_pilar()
    x = aprovada(g, lj.nova(leitura(g), [no_da_altura(g, 1.2)]))
    importar(g)
    m = macro(g, next(y for y in g.e.ligacoes_projeto if y.id == x.id))
    for _i, _ponta, (dx, _dy, dz) in m.desvios:
        assert 1000 * math.hypot(dx, dz) == pytest.approx(25.4 - 14.5, abs=0.3)


@pytest.mark.parametrize("mudar, motivo", (
    ({"no_x": 30.0}, "se encontram no eixo do apoio"),
    ({"furos": lt.Furacao(12.0)}, "polegadas")))
def test_o_que_o_3d_nao_repete(mudar, motivo):
    p = lt.sugerir(lt.TRELICA, None, gd.barra("Pilar", W15, "ASTM A572 Gr. 50"),
                   diagonais=[lt.Diagonal(gd.barra("D1", L2, "ASTM A36"), 45.0, pecas=mudar.pop("pecas", 1))], apoio=lt.ALMA)
    for k, v in mudar.items():
        setattr(p, k, v)
    with pytest.raises(il.NaoVaiAo3D, match=motivo):
        il.parametros(p)


def test_o_modelo_que_muda_desatualiza():
    g = com_pilar()
    x = aprovada(g, lj.nova(leitura(g), [no_da_altura(g, 1.2)]))
    importar(g)
    x = next(y for y in g.e.ligacoes_projeto if y.id == x.id)
    diagonal = x.lugares[0].pecas[1]
    b = next(b for b in g.e.barras_metalicas if b.id == diagonal)
    for mudar, motivo in (({"perfil": 'L 1.3/4" × 3/16"'}, "o perfil no nó é"), ({"angulo": math.pi}, "girada"),
                          ({"fim": tuple(np.array(b.fim) + (0.0, 0.0, 0.1))}, "o ângulo de")):
        velho = {k: getattr(b, k) for k in mudar}
        for k, v in mudar.items():
            setattr(b, k, v)
        s = il.situacao(g.e, x)
        assert s.nome == il.DESATUALIZADA and motivo in s.motivo, (mudar, s)
        for k, v in velho.items():
            setattr(b, k, v)
    assert il.situacao(g.e, x).nome == il.NO_3D


def test_no_quase_simetrico_segue_na_ligacao():
    """45/−45 que passa a cerca de 46/−45: a maior das inclinações vira a de baixo, e a ligação continua valendo, com o mesmo detalhe no 3D."""
    g = com_pilar()
    x = aprovada(g, lj.nova(leitura(g), [no_da_altura(g, 1.2)]))
    importar(g)
    antes = lp.lugares(g.e)
    b = next(b for b in g.e.barras_metalicas if b.id == x.lugares[0].pecas[2])
    ponta = "fim" if math.dist(b.inicio, next(q for q in antes if q.pecas == tuple(x.lugares[0].pecas)).ponto) < 0.01 else "inicio"
    livre = copy.deepcopy(g.e)
    livre.ligacoes_projeto.clear()
    for e in (livre, g.e):
        q = next(q for q in e.barras_metalicas if q.id == b.id)
        setattr(q, ponta, tuple(np.array(getattr(q, ponta)) - (0.0, 0.0, 0.02)))
    assert tuple(x.lugares[0].pecas) not in {q.pecas for q in lp.lugares(livre)}          # sem a ligação, o nó seria lido no outro sentido
    x = next(y for y in g.e.ligacoes_projeto if y.id == x.id)
    [agora] = [q for q in lp.lugares(g.e) if q.pecas == tuple(x.lugares[0].pecas)]
    do_antes = next(q for q in antes if q.pecas == agora.pecas)
    assert [(q.vira, q.atras) for q in agora.barras] == [(q.vira, q.atras) for q in do_antes.barras]
    assert agora.barras[1].angulo == pytest.approx(-45.94, abs=0.1) and eixos_do_no(g, agora)
    assert il.situacao(g.e, x).nome != il.DESATUALIZADA, il.situacao(g.e, x)
    importar(g)
    assert il.situacao(g.e, next(y for y in g.e.ligacoes_projeto if y.id == x.id)).nome == il.NO_3D
    assert not any(set(q.pecas) == set(agora.pecas) and q.pecas != agora.pecas for q in lp.lugares(g.e))


def test_angulos_a_menos_de_um_grau_ficam_na_mesma_ligacao():
    """45,4° e 45,6° arredondam para graus diferentes, mas são o mesmo nó (D-3267)."""
    a = lp.Lugar(("P", "1", "2"), lgp.TRELICA, (0, 0, 0), (L2, W15), barras=(lp.BarraDoNo(L2, 45.4), lp.BarraDoNo(L2, -45.0, True, True)), apoio=lt.ALMA)
    com = lambda ang, **k: replace(a, pecas=("P", "3", "4"), barras=(lp.BarraDoNo(L2, ang, **k), a.barras[1]))  # noqa: E731
    assert lp.mesmas_barras(a, com(45.6)) and not lp.mesmas_barras(a, com(46.6)) and not lp.mesmas_barras(a, com(45.4, vira=True))


@pytest.mark.parametrize("dx", [0.0, 0.0005, 0.01, 0.10, 0.30])
@pytest.mark.parametrize("perfil,angulo", [(L2, 0.0), (L2, math.pi / 2), (U6, math.pi / 2)])
def test_montante_com_chapa_numa_ponta_so_nao_gira(perfil, angulo, dx):
    """O montante entre dois banzos horizontais, a prumo ou quase, com só o nó de baixo no 3D: a aba ou a alma continua encostada na chapa, e a barra segue
    paralela à lançada."""
    g = galpao()
    g.e.pilares.clear()
    for p in g.e.pavimentos:
        p.vigas.clear()
    g.e.barras_metalicas += [bm.BarraMetalica("BI", inicio=(17, 3, 8), fim=(23, 3, 8), perfil="W 310 × 38,7"), bm.BarraMetalica("BS", inicio=(17, 3, 9.5), fim=(23, 3, 9.5), perfil="W 310 × 38,7"),
                             bm.BarraMetalica("M", inicio=(20, 3, 8), fim=(20 + dx, 3, 9.5), perfil=perfil, angulo=angulo)]
    m = g.e.barras_metalicas[-1]
    if dx and perfil == U6:
        m.angulo = 0.0                                       # fora do prumo a largura já fica perpendicular ao plano da treliça
    [antes] = pa.prismas(g.e, {m.id})
    lida = lj.Leitura(g.projeto, g.e, lp.lugares(g.e), None)
    x = aprovada(g, lj.nova(lida, [next(q for q in nos(g) if q.ponto[2] == pytest.approx(8.0))]))
    importar(g)
    assert il.situacao(g.e, next(y for y in g.e.ligacoes_projeto if y.id == x.id)).nome == il.NO_3D
    [q] = pa.prismas(g.e, {m.id})
    assert all(math.degrees(math.acos(min(1.0, antes.R[:, k] @ q.R[:, k]))) < 0.01 for k in range(3))
    # a chapa de 8 mm está no plano y = 3 m: a barra encosta numa face dela, a 4 mm, e não a atravessa
    [chapa] = g.e.chapas_metalicas
    ys = [1000 * (v[1] - 3.0) for f in q.faces for v in f if v[2] < 8.75]
    assert chapa.espessura == 8.0 and (min(ys) == pytest.approx(4.0, abs=0.01) or max(ys) == pytest.approx(-4.0, abs=0.01)), (min(ys), max(ys))


@pytest.mark.parametrize("dx", [0.0, 0.3])
def test_chapa_de_no_a_mao_nas_duas_pontas_do_u_fica_do_mesmo_lado(dx):
    """O U ligado pela mesa tem as duas faces iguais: as chapas dos dois nós o deslocam para o mesmo lado, e os furos caem na mesa dele nas duas pontas."""
    g = galpao()
    g.e.pilares.clear()
    for p in g.e.pavimentos:
        p.vigas.clear()
    bi, bs, m = (bm.BarraMetalica(n, inicio=a, fim=b, perfil=q) for n, a, b, q in (("BI", (17, 3, 8), (23, 3, 8), "W 310 × 38,7"), ("BS", (17, 3, 9.5), (23, 3, 9.5), "W 310 × 38,7"),
                                                                                  ("M", (20, 3, 8), (20 + dx, 3, 9.5), U6)))
    m.angulo = 0.0 if not dx else math.pi / 2
    g.e.barras_metalicas += [bi, bs, m]
    for apoio in (bi, bs):
        g.h.executar(lgm.lancar(g.e, lgm.LigacaoMetalica(nome=apoio.nome, tipo=lgm.NO, pecas=[apoio.id, m.id])))
    d0, d1 = (next(d for x in g.e.ligacoes_metalicas for i, k, d in x.desvios if k == ponta) for ponta in (0, 1))
    assert abs(d0[1]) > 0.05 and d0 == pytest.approx(d1)
    [q] = pa.prismas(g.e, {m.id})
    furos = [np.array(p) for grupo in g.e.parafusos_metalicos for p in grupo.lugares]
    assert len(furos) >= 4 and all(q.trechos(p, (0.0, 1.0, 0.0)) for p in furos)


def test_montante_com_a_outra_ponta_presa_inclina_sem_girar():
    """Com a outra ponta cortada por outra ligação, ela segue na linha lançada: a barra se inclina, mas a seção não roda em torno do eixo."""
    from estructo.geometria.solidos_metalicos import trechos_da_barra
    b = bm.BarraMetalica("M", inicio=(0, 0, 0), fim=(0, 0, 1.5), perfil=U6, angulo=0.3)
    x = lgm.NoPerfil(cortes=[((0, 0, 1.4), (0, 0, 1.5), (0, 0, 1))], desvios={0: (0.01, 0.03, 0.0)})
    [t] = trechos_da_barra(b, x)
    antes, agora = (np.array(bm.eixos_locais(p, q, a)) for p, q, a in ((b.inicio, b.fim, b.angulo), (t.a, t.b, b.angulo + t.giro)))
    inclina = math.degrees(math.atan(math.hypot(0.01, 0.03) / 1.5))
    assert t.a == pytest.approx((0.01, 0.03, 0.0)) and all(math.degrees(math.acos(p @ q)) <= inclina + 0.01 for p, q in zip(antes, agora))


def test_outra_chapa_no_mesmo_no_nao_fica_por_baixo():
    g = com_pilar()
    no = no_da_altura(g, 1.2)
    [m] = gl.candidatas(g.e, lgm.NO, no.pecas[:2])
    g.h.executar(lgm.lancar(g.e, m))
    aprovada(g, lj.nova(leitura(g), [no]))
    r = importar(g)
    assert r.diferenca is None and "já prende barras deste nó" in r.fora[0][1]


def test_macro_gravada_antes_continua_igual():
    """A chapa de nó posta à mão, sem os campos novos, sai com as mesmas medidas de antes."""
    g = com_pilar()
    no = no_da_altura(g, 1.2)
    novos = {"pe", "eixo", "recuos", "quantidades", "gabaritos"}
    velhos = {k: v for k, v in lgm.padroes(lgm.NO).items() if k not in novos}
    a = gl.gerar(g.e, lgm.LigacaoMetalica("CN1", lgm.NO, list(no.pecas), velhos))
    b = gl.gerar(g.e, lgm.LigacaoMetalica("CN1", lgm.NO, list(no.pecas), lgm.padroes(lgm.NO)))
    assert a.chapas["CH"].contorno == b.chapas["CH"].contorno
    assert all(abs(d[0]) < 1e-9 and abs(d[2]) < 1e-9 for *_x, d in a.desvios)                 # a barra só anda para encostar na chapa


@pytest.mark.parametrize("campo, valor, motivo", (
    ("recuos", "10", "aumente o recuo"), ("recuos", "60; 60; 60", "são 2 barras"), ("gabaritos", "70", "fora da barra"),
    ("quantidades", "2,5", "inteiros"), ("gabaritos", "abc", "não entendi")))
def test_valores_por_barra_recusados(campo, valor, motivo):
    g = com_pilar()
    with pytest.raises(lgm.LigacaoInvalida, match=motivo):
        gl.gerar(g.e, lgm.LigacaoMetalica("CN1", lgm.NO, list(no_da_altura(g, 1.2).pecas), {**lgm.padroes(lgm.NO), campo: valor}))


# --- os esforços --------------------------------------------------------------------------------------------------------
def test_normais_do_no_na_mesma_combinacao():
    """Painel de 2 × 2 m preso ao P1, com 100 kN para baixo e 30 kN para fora no canto de baixo: a diagonal leva 100·√2 de compressão, e a barra de
    baixo, 30 de tração. As duas ações são da mesma natureza, e a razão entre as normais é a mesma em toda combinação."""
    g = contraventado()
    g.e.barras_metalicas.clear()
    for nome, a, b in (("D", (0.0, 2.0), (2.0, 4.0)), ("H1", (0.0, 2.0), (2.0, 2.0)), ("H2", (0.0, 4.0), (2.0, 4.0)), ("V", (2.0, 2.0), (2.0, 4.0))):
        g.e.barras_metalicas.append(bm.BarraMetalica(nome, inicio=(a[0], 0.0, a[1]), fim=(b[0], 0.0, b[1]), perfil=L2, articulada_inicio=nome == "D",
                                                     articulada_fim=nome == "D"))
    g.e.nos_metalicos.append(nm.NoMetalico(ponto=(2.0, 0.0, 2.0), cargas=[nm.CargaNoNo(fx=30.0, fz=100.0)]))
    lida = leitura(g)
    [x] = [x for x in lida.lugares if len(x.barras) == 2]
    assert nomes(g, x) == "D e H1 com P1" and [b.angulo for b in x.barras] == [45.0, 0.0]
    v = lida.demanda(x).valores
    com_carga = v[v[:, 1] > 25.0]
    assert len(com_carga) and com_carga[:, 0] / com_carga[:, 1] == pytest.approx(-100 * math.sqrt(2) / 30, rel=0.03)
    y = lj.nova(lida, [x])
    assert y.origem == lgp.DO_PORTICO and min(c[0] for c in y.entrada["casos"].values()) == pytest.approx(v[:, 0].min(), abs=0.01)
    assert all(len(c) == 2 for c in y.entrada["casos"].values())


def test_casos_da_trelica_cobrem_os_extremos():
    """Entre 300 combinações, as escolhidas têm a maior tração e a maior compressão de cada barra e quase toda a maior força na solda."""
    sorte = np.random.default_rng(5)
    v = sorte.uniform(-100, 100, (300, 3))
    d = lp.Demanda([f"C{k}" for k in range(300)], v)
    ang = [50.0, 5.0, -40.0]
    casos = np.array(list(lp.casos_da_trelica({"N1": d}, np.full(3, 200.0), ang).values()))
    assert len(casos) <= 14
    assert casos.max(0) == pytest.approx(v.max(0), abs=0.01) and casos.min(0) == pytest.approx(v.min(0), abs=0.01)
    a = np.radians(ang)
    solda = lambda w: np.hypot(w @ np.cos(a), w @ np.sin(a)).max()  # noqa: E731
    assert solda(casos) == pytest.approx(solda(v), rel=0.01)


def test_grupos_e_leitura_de_novo():
    g = com_pilar()
    lida = leitura(g)
    novas, _saem = lj.sugerir_grupos(lida, 1.0)
    da_trelica = [x for x in novas if x.no == lgp.TRELICA]
    assert sum(len(x.lugares) for x in da_trelica) == 9 and all(x.entrada["tipo"] == lt.TRELICA for x in da_trelica)
    x = aprovada(g, da_trelica[0])
    relida = lj.reler(lida, x)
    assert relida.entrada == x.entrada and relida.resultado == x.resultado
    for b in g.e.barras_metalicas:
        if b.funcao == "Diagonal":
            b.perfil = 'L 1.3/4" × 3/16"'
    relida = lj.reler(leitura(g), x)
    assert {d["perfil"] for d in relida.entrada["diagonais"]} == {'L 1.3/4" × 3/16"'}
    lt.montar(gd.ler(relida.entrada))


# --- a calculadora ------------------------------------------------------------------------------------------------------
def test_quina_para_baixo_e_barra_atras_da_chapa():
    """A mesma ligação de cabeça para baixo dá os mesmos resultados: ângulos trocados de sinal e quinas viradas."""
    def no(sinal):
        d = [lt.Diagonal(gd.barra(f"D{k}", L2, "ASTM A36"), sinal * a, pecas=1, vira=sinal < 0, atras=k == 1) for k, a in enumerate((45.0, -30.0))]
        p = lt.sugerir(lt.TRELICA, None, gd.barra("Pilar", W15, "ASTM A572 Gr. 50"), diagonais=d, apoio=lt.ALMA)
        p.casos, p.elemento = {"ELU 1": (30.0, -20.0)}, 60.0
        return lm.calcular(lt.montar(p))
    a, b = no(1), no(-1)
    fa, fb = ({k: (q.corte, q.tracao) for k, q in r.casos[0].parafusos.items()} for r in (a, b))
    assert set(fa) == set(fb) and all(fa[k] == pytest.approx(fb[k], rel=0.05, abs=0.3) for k in fa)
    # cada barra equilibra a sua força, também na face de trás
    assert sum(q.corte for k, q in a.casos[0].parafusos.items() if k.startswith("D1")) >= 20.0


def test_entrada_guardada_vai_e_volta():
    d = [lt.Diagonal(gd.barra("D1", L2, "ASTM A36"), 40.5, 3, 28.0, 1, True, True), lt.Diagonal(gd.barra("D2", U6, "ASTM A36"), -10.0, 2, 0.0, 2)]
    p = lt.sugerir(lt.TRELICA, None, gd.barra("Pilar", "W 310 × 38,7", "ASTM A572 Gr. 50"), diagonais=d)
    p.casos = {"ELU 1": (10.0, -5.0)}
    assert gd.guardar(gd.ler(gd.guardar(p))) == gd.guardar(p) and gd.ler(gd.guardar(p)).diagonais == d
