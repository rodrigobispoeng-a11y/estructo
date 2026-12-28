"""AS.10d: a escada helicoidal ligada na viga do piso de cima e as forças dela nos dois pisos. As contas de referência estão feitas à mão em cada teste."""
from __future__ import annotations

import math

import numpy as np
import pytest

from estructo.aco import helicoidal as ah
from estructo.aco.conjuntos_soldados import sem_contato
from estructo.aco.marinheiro import _Chata, resolver
from estructo.aco.materiais import aco
from estructo.analitico import cargas as cg
from estructo.analitico import grelha
from estructo.cargas import escadas_helicoidais as eh
from estructo.cargas import guarda_corpos as gcs
from estructo.cargas import somatorios as som
from estructo.geometria import pecas_de_aco as pa
from estructo.modelo import Edificio, Obra, Pavimento, Projeto, adicionar_edificio, validar
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import elementos as el
from estructo.modelo import macros_helicoidal as mh
from tests.test_barras_no_portico_met20c2 import _snap
from tests.test_macros_metalicas_met20d import _das, _galpao, _por

GAMAS = {"gama_peso_proprio": 1.25, "gama_permanente": 1.50, "gama_variavel": 1.50}
PERFIL = "W 310 × 38,7"                  # bf = 165 mm, tw = 5,8 mm, d = 310 mm
P5000 = lambda _nome: aco("ASTM A500 Gr. B")  # noqa: E731


def _predio(perfil: str = "", vao: float = 8.0):
    """Quatro pilares de 40 × 40; no piso de 3 m, uma laje entre vigas; no de 6 m, a viga V9, em y = 0, em que a escada chega."""
    f, t, s = (Pavimento(n, z, h, tipo) for n, z, h, tipo in (("Fundação", 0.0, 1.0, "Fundação"), ("Térreo", 3.0, 3.0, "Tipo"), ("Superior", 6.0, 3.0, "Cobertura")))
    e, p = Edificio(nome="Prédio", uso="Residencial", pavimentos=[f, t, s]), Projeto(obra=Obra("Prédio", autores=["A"]))
    adicionar_edificio(p, e)
    cantos = [(-vao / 2, -vao), (vao / 2, -vao), (vao / 2, 0.0), (-vao / 2, 0.0)]
    for k, (x, y) in enumerate(cantos, 1):
        q = el.Pilar(nome=f"P{k}", x=x, y=y, nasce_pavimento_id=f.id, morre_pavimento_id=s.id)
        q.lances = [el.LancePilar(z.id, b=0.4, h=0.4) for z in (t, s)]
        e.pilares.append(q)
    for pav in (t, s):
        for k, (a, b) in enumerate(zip(cantos, [*cantos[1:], cantos[0]])):
            pav.vigas.append(el.Viga(nome=f"V{k + 1}", pontos=[a, b], b=0.2, h=0.6, apoios=[e.pilares[k].id, e.pilares[(k + 1) % 4].id]))
    if perfil:
        s.vigas[2] = el.Viga(nome="V3", pontos=s.vigas[2].pontos, perfil=perfil, apoios=s.vigas[2].apoios)
    t.lajes.append(el.Laje(nome="L1", contorno=list(cantos), espessura=0.15))
    return p, e


def _alinhada(e, meia: float = 0.1, dist: float = 1.05, z: float = 3.0, desvio: float = 0.0, x: float = 0.0, **v):
    """A escada embaixo da viga em y = 0, com a chegada de frente para ela e a face a `dist` m do poste."""
    par = {"altura": 3.0, **v}
    s = mh.resolver(cj.ConjuntoMetalico("T", cj.HELICOIDAL, [(0.0, 0.0, 0.0), (1.0, 0.0, 0.0)], (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), [], par), cj.conferir(cj.HELICOIDAL, par))
    g = s.degraus[-1]
    inicio = math.remainder(math.pi / 2 - s.sentido * (g.nervuras[0] + g.nervuras[-1]) / 2 + desvio, 2 * math.pi)
    y = -meia - dist
    return _por(e, cj.HELICOIDAL, [(x, y, z), (x + 1.0, y, z)], inicio=inicio, **par)


def _s(e, c):
    v = cj.conferir(c.tipo, c.parametros)
    return mh.resolver(c, v, e), v


def _pecas(e, c) -> dict:
    por_id = {x.id: x for x in e.chapas_metalicas}
    return {k: por_id[i] for k, i in c.criadas.items() if i in por_id}


def _verificar(e, c, faltas=None):
    chapas, barras = {x.id: x for x in e.chapas_metalicas}, {x.id: x for x in e.barras_metalicas}
    return {x.nome: x for x in ah.verificar(c, chapas, barras, P5000, GAMAS, {} if faltas is None else faltas, e)}


# --- geometria ------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("sentido", [cj.ANTI_HORARIO, cj.HORARIO])
@pytest.mark.parametrize("perfil", ["", PERFIL])
def test_ligada_na_viga(perfil, sentido):
    p, e = _predio(perfil)
    meia = 0.0825 if perfil else 0.1
    c = _alinhada(e, meia, sentido=sentido)
    s, v = _s(e, c)
    q = s.piso
    assert q is not None and s.avisos == [] and c.base == [q.id] == [e.pavimentos[-1].vigas[2].id]
    # a face a 1,05 m do poste e o eixo da viga meia largura além dela; a alma do perfil, a 2,9 mm do eixo
    assert (q.face, q.eixo) == (pytest.approx(1.05), pytest.approx(1.05 + meia))
    assert q.alma == pytest.approx(1.05 + 0.0825 - 0.0029 if perfil else 1.05, abs=1e-6)
    assert not [x for x in validar(p) if x.severidade == "erro"]
    assert sem_contato(e) == []
    with pa.lendo(e):
        assert not [x.nome for x in e.chapas_metalicas if pa.furos_na_borda(e, x)]
    # a chapa da frente fica em pé e paralela à viga, e nada passa da face dela, fora as chapas que se soldam na alma
    frente = np.array(pa.da_chapa(_pecas(e, c)[f"EX{len(s.degraus)}A"]).caixa)
    assert np.ptp(frente[:, 1]) == pytest.approx(0.0125) and np.ptp(frente[:, 2]) == pytest.approx(0.200)
    ate = max(np.array(pa.da_chapa(x).caixa)[:, 1].max() for k, x in _pecas(e, c).items() if not k.startswith("CT"))
    assert ate <= -meia + 1e-6
    # a passagem entre os montantes dos cantos fica livre, e por ela não corre tubo nenhum
    b = _das(e, c)
    a, d = (b[f"MT{len(s.degraus)}{k}"].inicio for k in "AB")
    assert abs(a[0] - d[0]) - 0.0424 > 0.60 and a[1] == pytest.approx(d[1])
    assert not [x for k, x in b.items() if k[:2] in ("CO", "TV") and {round(q[1], 3) for q in (x.inicio, x.fim)} == {round(a[1], 3)}]


def test_chumbadores_longe_da_borda_e_do_montante():
    _p, e = _predio()
    c = _alinhada(e)
    s, v = _s(e, c)
    # parabolt de 1/2": hef = 70 mm; a fila de cima a 1,5 · 70 = 105 mm do alto da chapa e a de baixo a 30 mm do pé dela, 200 − 30 = 170
    assert mh.filas_no_concreto(v) == (170.0, 105.0)
    assert s.piso.chapa == (pytest.approx(3.0 - 0.00635 - 0.170), pytest.approx(3.0 - 0.00635 - 0.105))
    baixo = v["h_topo"] / 2
    assert baixo > 0 and s.piso.lugares[0] == pytest.approx(-s.piso.lugares[1])


@pytest.mark.parametrize("mudar, texto", [
    ({"desvio": math.radians(60)}, "gire o começo da escada em"), ({"dist": 1.60}, "a face da viga está a 160 cm do eixo do poste"),
    ({"dist": 0.85}, "a face da viga está a 85 cm"), ({"dist": 3.9}, "nenhuma viga dele passa perto dela")])
def test_sem_ligacao_avisa_e_fica_como_antes(mudar, texto):
    """Sem a viga no lugar, as peças são as da escada solta, já aprovada (AS.10b)."""
    _p, e = _predio()
    c = _alinhada(e, **mudar)
    s, v = _s(e, c)
    assert s.piso is None and any("sem ligação com o piso de cima" in a and texto in a for a in s.avisos), s.avisos
    solta, feita = mh.escada_helicoidal(c, v).feito, mh.escada_helicoidal(c, v, e).feito
    assert c.base == [] and [x.contorno for x in feita.chapas.values()] == [x.contorno for x in solta.chapas.values()]


def test_viga_que_acaba_antes():
    _p, e = _predio()
    e.pavimentos[-1].vigas[2].pontos = [(4.0, 0.0), (0.2, 0.0)]
    c = _alinhada(e)
    assert _s(e, c)[0].piso is None


# --- verificação ----------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("perfil", ["", PERFIL])
def test_equilibrio_com_a_viga(perfil):
    """A soma das reações é a das cargas; com a viga cedendo, ela só segura de lado e o peso todo desce no pé."""
    _p, e = _predio(perfil)
    c = _alinhada(e, 0.0825 if perfil else 0.1)
    s, v = _s(e, c)
    x = ah.Modelada(s, v)
    cargas = [{n: tuple(q) for n, q in caso[2].items()} for caso in x.casos()[:6]]
    for de_lado in (set(), set(x.na_viga)):
        x.m.de_lado = de_lado
        _f, r = resolver(x.m, cargas)
        for k, q in enumerate(cargas):
            assert sum(r[n][k][:3] for n in r) == pytest.approx(-sum(np.array(f[:3]) for f in q.values()), abs=1e-6)
            assert all(r[n][k][3:] == pytest.approx(0.0, abs=1e-6) for n in x.na_viga)            # articulada no eixo da viga
            if de_lado:
                assert r[x.pe][k][2] == pytest.approx(-sum(f[2] for f in q.values()))


def test_area_da_chegada():
    """O piso da chegada, do poste à chapa da frente: o triângulo entre as nervuras de fora menos a fatia do poste."""
    _p, e = _predio()
    c = _alinhada(e)
    s, v = _s(e, c)
    x, g = ah.Modelada(s, v), s.degraus[-1]
    a, b = g.nervuras[0] - s.piso.rumo, g.nervuras[-1] - s.piso.rumo
    assert sum(q for _n, q in x.areas[g.k]) == pytest.approx((1.05 ** 2 * (math.tan(b) - math.tan(a)) - s.r0 ** 2 * (b - a)) / 2, rel=1e-9)


def test_chapa_comprimida_a_mao():
    """Chapa de 140 × 9,5 e 1,0 m, com as pontas seguras: esbeltez 1000/(9,5/√12) = 364,6; λ0 = 364,6/π · √(250/200000) = 4,104; χ = 0,877/λ0² = 0,05208;
    NRd = 0,05208 · 0,140 · 0,0095 · 250000/1,1 = 15,74 kN."""
    c = ah.da_chapa("x", np.array([[10.0, 0.0, 0.0, 0.0, 0.0, 0.0]]), _Chata(0.140, 0.0095), aco("ASTM A36"), 1.0, 1.0)
    assert next(p.valor for p in c.passos if p.simbolo == "NRd") == pytest.approx(15.74, rel=2e-3)
    assert c.aproveitamento == pytest.approx(10.0 / 15.74, rel=2e-3)


def test_piso_da_chegada_a_mao():
    """Entre a chapa da frente e a viga de aço o piso fica em balanço: 1,05 − 0,005 − frente."""
    _p, e = _predio(PERFIL)
    c = _alinhada(e, 0.0825)
    s, v = _s(e, c)
    x = {q.titulo: q for q in ah.do_piso_da_chegada(s, v, aco("ASTM A36"), GAMAS)}
    b = 1.05 - 0.005 - s.piso.frente
    # P = 1,5 · 2,5 = 3,75 kN num quadrado de 10 cm encostado na borda, com a faixa aberta a 45°
    braco = max(b - 0.05, b / 2)
    assert x["Flexão do piso entre a chegada e a viga"].sd == pytest.approx(3.75 * braco / (0.10 + 2 * braco) + 1.25 * 0.00635 * 77.0 * b * b / 2, rel=1e-6)
    # MRd de uma faixa de 1 m: 6,35²/4 · 250/1,1 = 2291 N·mm/mm = 2,291 kN·m/m
    assert x["Flexão do piso entre a chegada e a viga"].rd == pytest.approx(2.291, rel=1e-3)


FUROS = [(i * 32.5, j * 34.0) for i in (-1, 1) for j in (-1, 1)]


def _no_concreto(fs, ys, bloco=(400.0, 8000.0, 200.0)):
    """O pior dos dois lugares e dos dois sentidos do momento, em cada conferência."""
    todas = ah.chegada_no_concreto(fs, ys, FUROS, 12.5, 9.5, 100.0, 12.0, bloco, 25.0, aco("ASTM A36"))
    return {q.titulo: q for q in sorted(todas, key=lambda q: q.aproveitamento)}


def test_chumbadores_da_chegada_a_mao():
    """Dois lugares a 75 cm, cada um puxado com 6 kN: 1,5 kN em cada chumbador, e cada quatro com o cone deles.
    N0 = 7,7 · √25 · 70^1,5 / 1000 = 22,55 kN com hef = 70; área (65 + 210)·(68 + 210) = 76450 mm² sobre 210² = 44100: 1,7336; ψre = 0,5 + 70/200 = 0,85;
    NRd = 22,55 · 1,7336 · 0,85/1,5 = 22,15 kN."""
    c = _no_concreto([(-6.0, 0.0, 0.0)] * 2, [-375.0, 375.0])
    cone = c["Chumbadores da chegada: cone de concreto"]
    assert (cone.sd, cone.rd) == (pytest.approx(6.0), pytest.approx(22.15, rel=2e-3))
    assert c["Chumbadores da chegada: arrancamento"].sd == pytest.approx(1.5)


def test_momento_ate_o_eixo_da_viga():
    """2 kN para baixo a 100 mm da face: 0,2 kN·m nas filas a 65 mm, 3,077 kN em cada uma e 1,538 em cada chumbador."""
    c = _no_concreto([(0.0, 0.0, -2.0), (0.0, 0.0, 0.0)], [-375.0, 375.0])
    assert c["Chumbadores da chegada: arrancamento"].sd == pytest.approx(2.0 * 100 / 65 / 2)
    # e 2 kN de través, nas colunas a 68 mm: 2 · 100/68/2 = 1,471
    c = _no_concreto([(0.0, 2.0, 0.0), (0.0, 0.0, 0.0)], [-375.0, 375.0])
    assert c["Chumbadores da chegada: arrancamento"].sd == pytest.approx(2.0 * 100 / 68 / 2)


def test_perto_um_do_outro_o_grupo_e_um_so():
    """A 25 cm os cones se cruzam: a área é (65 + 210) · (250 + 68 + 210) = 145200 mm², menos que duas de 76450."""
    c = _no_concreto([(-6.0, 0.0, 0.0)] * 2, [-125.0, 125.0])["Chumbadores da chegada: cone de concreto"]
    assert c.sd == pytest.approx(12.0) and c.rd == pytest.approx(22.55 * 145200 / 44100 * 0.85 / 1.5, rel=2e-3)


def test_a_viga_que_desce_puxa_a_chegada():
    """Duas molas em série: as quatro nervuras de 140 × 9,5 em balanço, Σ 3·E·I/L³ com I = 0,0095 · 0,14³/12 = 2,172·10⁻⁶ m⁴, e o giro do poste, engastado no pé e
    seguro de lado na chegada: 4·E·I/H com I = π/64 · (0,1413⁴ − 0,1287⁴) = 6,10·10⁻⁶ m⁴, com 1,15 m de braço até o eixo da viga. A chapa da frente, que a
    conta à mão toma como rígida, ainda cede: o modelo dá um pouco menos."""
    _p, e = _predio()
    s, v = _s(e, _alinhada(e))
    L = [(1.05 - 0.00625) / math.cos(a - s.piso.rumo) - s.r0 for a in s.degraus[-1].nervuras]
    rijo = sum(3 * 200e6 * 0.0095 * 0.14 ** 3 / 12 / q ** 3 for q in L) / 1000         # kN/mm
    poste = 4 * 200e6 * 6.10e-6 / (3.0 - 0.00635 - 0.070) / 1.15 ** 2 / 1000
    a_mao = 1 / (1 / rijo + 1 / poste)
    assert a_mao == pytest.approx(1.01, abs=0.02) and 0.70 * a_mao < ah.puxa_por_mm(ah.Modelada(s, v)) < a_mao


@pytest.mark.parametrize("perfil", ["", PERFIL])
def test_a_de_partida_passa(perfil):
    _p, e = _predio(perfil)
    c = _alinhada(e, 0.0825 if perfil else 0.1)
    faltas: dict = {}
    r = _verificar(e, c, faltas)
    assert set(r) == {f"EH1-{k}" for k in ("poste", "degrau", "chegada", "guarda-corpo", "pé")}
    assert all(q.aproveitamento <= 1.0 for x in r.values() for q in x.verificacoes)
    nomes = {q.nome for q in r["EH1-chegada"].verificacoes}
    assert ("Parafusos do topo" if perfil else "Chumbadores da chegada: cone de concreto") in nomes
    assert any("viga do piso de cima, que recebe da chegada até" in t for _tipo, t in faltas)


# --- as forças nos pisos ----------------------------------------------------------------------------------------------
@pytest.mark.parametrize("sentido", [cj.ANTI_HORARIO, cj.HORARIO])
@pytest.mark.parametrize("topo", [cj.PRESO, cj.LIVRE])
def test_forcas_equilibram_as_pecas(topo, sentido):
    """As forças e os momentos em volta do pé são os do peso de cada peça e de 3 kN/m² em cada piso, lidos do desenho."""
    _p, e = _predio()
    c = _alinhada(e, topo=topo, sentido=sentido)
    s, v = _s(e, c)
    chapas, barras = {x.id: x for x in e.chapas_metalicas}, {x.id: x for x in e.barras_metalicas}
    _s2, pontos = eh.reacoes(c, e, gcs.peso_da_macro(c, barras, chapas))
    assert len(pontos) == (3 if topo == cj.PRESO else 1)
    from estructo.aco.secoes import secao
    pesos, pisos = [], []
    for b in _das(e, c).values():
        pesos.append((secao(b.perfil).area * b.comprimento * 77.0, (np.array(b.inicio) + b.fim) / 2))
    for k, x in _pecas(e, c).items():
        q = np.array(x.contorno, float)
        cruz = q[:, 0] * np.roll(q[:, 1], -1) - np.roll(q[:, 0], -1) * q[:, 1]
        centro = [(cruz * (q[:, i] + np.roll(q[:, i], -1))).sum() / (3 * cruz.sum()) for i in (0, 1)]
        lugar = np.array(x.origem) + centro[0] * np.array(x.u) + centro[1] * np.array(x.v)
        pesos.append((x.area * x.espessura / 1000 * 77.0, lugar))
        if k.startswith("DG"):
            pisos.append((3.0 * x.area, lugar))
    # a sobrecarga não conta duas vezes a faixa em que um degrau passa sobre o outro nem os 10 mm de piso além da nervura
    for coluna, partes, perto in ((1, pesos, 1e-6), (2, pisos, 0.05)):
        W = sum(w for w, _q in partes)
        assert sum(x[coluna][2] for x in pontos) == pytest.approx(W, rel=perto)
        # a carga para baixo em (x, y) dá Mx = −y·W e My = x·W em volta do pé
        M = sum(w * np.array([-(q[1] - s.O[1]), q[0] - s.O[0]]) for w, q in partes)
        feito = np.zeros(2)
        for i, ((px, py), *cargas) in enumerate(pontos):
            fx, fy, fz, mx, my = cargas[coluna - 1]
            z = s.piso.z if i else 0.0
            rx, ry = px - s.O[0], py - s.O[1]
            feito += (mx - ry * fz - z * fy, my + rx * fz + z * fx)
        assert feito == pytest.approx(M, abs=0.025 * W)            # 2,5 cm de braço


def _balanco(p, e):
    """{planta: (kN permanentes, variáveis)} da escada no somatório."""
    saida = {}
    for pav in e.pavimentos:
        q = [x for x in som.somar(p, e, pav.id).parcelas if x.parte == "escada helicoidal"]
        if q:
            saida[pav.nome] = tuple(sum(x.total for x in q if x.caso == k) for k in ("Permanente", "Variável"))
    return saida


def test_no_piso_de_baixo_e_no_de_cima():
    p, e = _predio()
    c = _alinhada(e)
    chapas, barras = {x.id: x for x in e.chapas_metalicas}, {x.id: x for x in e.barras_metalicas}
    peso = gcs.peso_da_macro(c, barras, chapas)
    f = eh.forcas(e)
    terreo, superior = e.pavimentos[1:]
    assert f.fora == [] and f.nas_barras == {} and set(f.por_planta) == {(terreo.id, 1), (superior.id, 1)}
    assert [q.ponto[1] for q in f.por_planta[superior.id, 1]] == pytest.approx([0.0, 0.0], abs=1e-5)          # no eixo da viga
    total = _balanco(p, e)
    assert total["Térreo"][0] + total["Superior"][0] == pytest.approx(peso)
    # a laje recebe o pé na grelha, e o pórtico, a chegada na viga
    g = cg.carregar_grelha(p, e, grelha.gerar(p, e, terreo.id), terreo.id)
    minhas = [q for q in g.cargas_concentradas if q.origem[0].motivo == "carga_escada_helicoidal"]
    assert {k: -sum(q.forca[2] for q in minhas if q.caso == k) for k in ("Permanente", "Variável")} == pytest.approx(dict(zip(("Permanente", "Variável"), total["Térreo"])))
    snap = _snap(p, e)
    minhas = [q for q in snap.cargas_concentradas if q.origem[0].motivo == "carga_escada_helicoidal"]
    da_viga = {b.id for b in snap.barras if b.origem[0].elemento_id == superior.vigas[2].id}
    assert minhas and {q.barra_id for q in minhas} <= da_viga
    assert -sum(q.forca[2] for q in minhas) == pytest.approx(sum(total["Superior"]))
    assert not [d for d in (*g.diagnosticos, *snap.diagnosticos) if c.id in getattr(d, "elementos", ()) or c.nome in d.mensagem]


def test_na_barra_de_aco():
    """A chegada num perfil lançado como barra: o pórtico recebe as forças nela."""
    p, e = _galpao(2)
    e.barras_metalicas.append(bm.BarraMetalica(nome="VM1", inicio=(0.0, 0.0, 6.0 - 0.155), fim=(12.0, 0.0, 6.0 - 0.155), perfil=PERFIL, funcao="Barra"))
    vm = e.barras_metalicas[0]
    c = _alinhada(e, 0.0825, x=4.0, z=0.0, altura=6.0)
    f = eh.forcas(e)
    assert set(f.nas_barras) == {vm.id}
    # o pé está na fundação, sem laje: fica no aviso
    (fora, texto), = f.fora
    assert fora.id == c.id and texto.startswith("o pé, com ")
    snap = _snap(p, e)
    minhas = [q for q in snap.cargas_concentradas if q.origem[0].motivo == "carga_escada_helicoidal"]
    assert -sum(q.forca[2] for q in minhas) == pytest.approx(sum(x.permanente[2] + x.variavel[2] for x in f.nas_barras[vm.id]))
    assert _balanco(p, e)["Cobertura"][0] == pytest.approx(sum(x.permanente[2] for x in f.nas_barras[vm.id]))
    assert any("ficaram fora do edifício o pé" in d.mensagem for d in snap.diagnosticos)


def test_escada_mudada_muda_as_forcas():
    _p, e = _predio()
    c = _alinhada(e)
    antes = eh.forcas(e)
    c.parametros["variavel"] = 6.0
    depois = eh.forcas(e)
    q = [sum(x.variavel[2] for lista in f.por_planta.values() for x in lista) for f in (antes, depois)]
    assert q[1] == pytest.approx(2 * q[0])


# --- 1ª revisão independente ------------------------------------------------------------------------------------------
def test_nervuras_da_chegada_juntas_na_parede_do_poste():
    """Três nervuras a −15°, 0 e 15°, cada uma com M = 2 kN·m, h = 140 mm e tubo 141,3 × 6,3 de 290 MPa: ΣM = 2 · (1 + 2·cos 15°) = 5,864 kN·m; punção
    6·M/h² = 1795 N/mm contra 2 · 6,3 · 0,6 · 290/1,1 = 1993 N/mm, os mesmos dois planos de uma nervura só."""
    from estructo.aco.secoes import secao
    f = np.zeros((3, 6))
    f[:, 4] = 2.0
    c = ah.paredes_no_grupo(f, [math.radians(x) for x in (-15, 0, 15)], secao("TC 141,30 × 6,30"), 140.0, 9.5, aco("ASTM A500 Gr. B"), 0.0)
    puncao = next(q for q in c if q.titulo.startswith("Punção"))
    assert (puncao.sd, puncao.rd) == (pytest.approx(1.795, rel=1e-3), pytest.approx(1.993, rel=1e-3))


def test_chegada_larga_reprova_a_parede_fina():
    """A 90° as sete nervuras puxam juntas: a conta de duas em duas passava e a do grupo reprova; com a parede de 9,5 mm passa."""
    _p, e = _predio()
    c = _alinhada(e, chegada=math.pi / 2)
    nome = "Punção na parede do poste nas nervuras da chegada juntas"
    assert max(q.aproveitamento for x in _verificar(e, c).values() for q in x.verificacoes if q.nome == nome) > 1.0
    _p, e = _predio()
    c = _alinhada(e, chegada=math.pi / 2, poste="TC 168,30 × 9,50")
    assert _s(e, c)[0].piso is not None
    assert not [q for x in _verificar(e, c).values() for q in x.verificacoes if q.nome == nome]


def test_nervura_alta_nao_desce_no_degrau_de_baixo():
    _p, e = _predio()
    c = _alinhada(e, h_chegada=250.0, h_topo=250.0)
    s, v = _s(e, c)
    # espelho de 187,5 mm, menos 20 de folga e o piso de 6,35: 161
    assert mh.altura_da_chegada(v, s.e) == 161.0
    n, pecas = len(s.degraus), _pecas(e, c)
    baixo = min(p[2] for p in pa.da_chapa(pecas[f"RB{n}A"]).caixa)
    assert baixo >= max(p[2] for p in pa.da_chapa(pecas[f"DG{n - 1}"]).caixa) + 0.02 - 1e-6


@pytest.mark.parametrize("x, ligada", [(3.4, False), (2.8, True)])
def test_pilar_no_lugar_da_chegada(x, ligada):
    _p, e = _predio()
    s, _v = _s(e, _alinhada(e, x=x))
    assert (s.piso is not None) is ligada
    assert ligada or any("o pilar P3 está no lugar dela" in a for a in s.avisos)


def test_chegada_larga_demais_diz_o_que_mudar():
    _p, e = _predio()
    s, _v = _s(e, _alinhada(e, chegada=math.radians(110)))
    dito = next(a for a in s.avisos if "a chegada é larga demais" in a)
    assert s.piso is None
    ate = int(dito.split("use até ")[1].split("°")[0])
    _p, e = _predio()
    assert not any("larga demais" in a for a in _s(e, _alinhada(e, chegada=math.radians(ate)))[0].avisos)


def test_borda_da_viga_com_a_chegada_torta():
    """A borda que vale é a do meio dos chumbadores à ponta mais próxima, e não a do poste."""
    _p, e = _predio()
    s, _v = _s(e, _alinhada(e, desvio=math.radians(20)))
    meio = sum(s.piso.lugares) / 2
    assert abs(meio) > 0.2 and s.piso.pontas == pytest.approx(4.0 - abs(meio), abs=1e-6)


def test_sem_viga_o_pe_leva_tudo():
    _p, e = _predio()
    c = _alinhada(e, dist=1.60)
    com = eh.reacoes(c, e, 6.0)[1]
    c.parametros["topo"] = cj.LIVRE
    assert com == eh.reacoes(c, e, 6.0)[1] and len(com) == 1


@pytest.mark.parametrize("sobe", [1, 3])
def test_no_pavimento_tipo_so_a_repeticao_dela(sobe):
    _p, e = _predio()
    f, t, s = e.pavimentos
    t.repeticoes, s.cota = 3, 15.0
    c = _alinhada(e, z=3.0 * sobe, dist=1.05)
    lugares = set(eh.forcas(e).por_planta)
    assert (t.id, sobe) in lugares and lugares <= {(t.id, sobe), (t.id, sobe + 1)} and c.nome == "EH1"


def test_no_painel_alveolar_como_a_carga_pontual():
    """O pé em cima de uma laje de painéis entra na conta deles igual a uma carga concentrada com as mesmas forças."""
    from estructo.lajes import paineis_alveolares as lpa
    from tests.test_tabela_alveolar_pre8b import com_tabela
    _p, e, pav = com_tabela("pesada")
    laje = pav.lajes[0]
    antes = lpa.verificar(e, pav.id, laje)
    _por(e, cj.HELICOIDAL, [(3.8, 2.5, pav.cota), (4.8, 2.5, pav.cota)], altura=3.0)
    com = lpa.verificar(e, pav.id, laje)
    (pe,), = eh.forcas(e).por_planta.values()
    _p, e2, pav2 = com_tabela("pesada")
    pav2.cargas_pontuais = [el.CargaPontual("EH1", pontos=[pe.ponto], permanente=pe.permanente, variavel=pe.variavel)]
    igual = lpa.verificar(e2, pav2.id, pav2.lajes[0])
    assert antes.ok and not com.ok
    assert [(x.sobrecarga, x.motivo) for x in com.paineis] == [(x.sobrecarga, x.motivo) for x in igual.paineis]
    do_pe = [[x[2:] for x in lpa._concentradas(q, w.id, w.lajes[0], 1)] for q, w in ((e, pav), (e2, pav2))]  # noqa: SLF001
    assert do_pe[0] == do_pe[1] != []
