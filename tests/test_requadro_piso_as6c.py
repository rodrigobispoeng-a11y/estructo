"""AS.6c: o requadro da abertura larga do piso metálico, no pórtico, com a ligação das pontas. As contas de referência estão feitas à mão em cada teste."""
from __future__ import annotations

import math

import numpy as np
import pytest

from estructo.aco import barras as ba
from estructo.aco import requadros
from estructo.aco import verificacao_edificio as ve
from estructo.aco.materiais import aco as buscar_aco
from estructo.aco.secoes import secao
from estructo.analitico import combinacoes as cm_
from estructo.aplicacoes import pilares_do_modelo as pdm
from estructo.cargas import pisos_metalicos as pc
from estructo.modelo import ERRO, validar
from estructo.modelo import arquivo_provisorio as arq
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import comandos as cm
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import elementos as el
from tests.test_barras_no_portico_met20c2 import _snap
from tests.test_macros_metalicas_met20d import _por
from tests.test_piso_metalico_as6 import CANTOS, COTA, PERFIL, _abertura, _mezanino, _resolvido

LARGA = _abertura(1.0, 1.1, 3.2, 1.9)                    # corta as vigas de 1,5 e de 3,0; as peças acabam em 1,0 e em 3,2


def _barras(e, c) -> dict:
    por_id = {b.id: b for b in e.barras_metalicas}
    return {k: por_id[i] for k, i in c.barras.items() if por_id[i].funcao == bm.REQUADRO}


def _na_planta(b):
    return tuple(round(float(x), 4) for x in (*b.inicio[:2], *b.fim[:2]))


# --- onde fica -------------------------------------------------------------------------------------------------------------------------
def test_barras_de_viga_a_viga_e_travessas_nas_bordas_cortadas():
    p, e = _mezanino()
    c = _por(e, cj.PISO, [*CANTOS, *LARGA])
    q = _barras(e, c)
    # W 150 × 13,0: 100 mm de mesa e 148 mm de altura. A mesa encosta na borda por fora da abertura: 1,1 − 0,05; 1,9 + 0,05; 1,0 − 0,05; 3,2 + 0,05
    assert {k: _na_planta(b) for k, b in q.items()} == {
        "A1L1": (0.0, 1.05, 1.5, 1.05), "A1L2": (0.0, 1.95, 1.5, 1.95), "A1T1": (0.95, 1.05, 0.95, 1.95),
        "A1L3": (3.0, 1.05, 4.5, 1.05), "A1L4": (3.0, 1.95, 4.5, 1.95), "A1T2": (3.25, 1.05, 3.25, 1.95)}
    assert {b.perfil for b in q.values()} == {"W 150 × 13,0"} and all(b.inicio[2] == b.fim[2] == pytest.approx(COTA - 0.074) for b in q.values())
    s = _resolvido(e, c)
    assert not s.avisos and all(f.firme for x in s.pecas for f in x.faixas)
    # duas pontas por barra, cada uma com a chapa, os dois parafusos e a solda dela
    pontas = {k + i for k in q for i in "if"}
    assert {k[:-2] for k in c.criadas if k[0] == "A" and k.endswith("CH")} == pontas == {k[:-2] for k in c.criadas if k[0] == "A" and k.endswith("PF")}
    assert {k[:-1] for k in c.criadas if k[0] == "A" and k[-1] == "S"} == pontas
    assert not [x for x in validar(p) if x.severidade == ERRO and "PM1" in x.mensagem]


def test_so_entra_onde_a_borda_precisa():
    _p, e = _mezanino()
    # de 2,8 a 3,0 sobram 20 cm em balanço: na chapa xadrez de 6,3 mm não passa; na grade passa. A borda de 1,5 está na viga
    curta = _abertura(1.5, 1.1, 2.8, 1.9)
    assert not _barras(e, _por(e, cj.PISO, [*CANTOS, *curta]))
    _p, e = _mezanino()
    c = _por(e, cj.PISO, [*CANTOS, *curta], requadro=cj.SEMPRE)
    assert {k: _na_planta(b) for k, b in _barras(e, c).items()} == {
        "A1L1": (1.5, 1.05, 3.0, 1.05), "A1L2": (1.5, 1.95, 3.0, 1.95), "A1T1": (2.85, 1.05, 2.85, 1.95)}
    _p, e = _mezanino()
    c = _por(e, cj.PISO, [*CANTOS, *LARGA], requadro=cj.SEM_REQUADRO)
    assert not _barras(e, c) and "borda sem apoio" in _resolvido(e, c).avisos[0]


def test_a_viga_rente_a_abertura_dispensa_a_barra():
    _p, e = _mezanino()
    cm.aplicar(e, cm.criar(e, bm.BarraMetalica("B1", inicio=(0.0, 1.0, COTA - 0.1), fim=(1.5, 1.0, COTA - 0.1), perfil=PERFIL)))
    c = _por(e, cj.PISO, [*CANTOS, *_abertura(1.0, 1.1, 2.8, 1.9)])
    # a barra de y = 1,0 tem a mesa até 1,05, a 5 cm da abertura: a travessa vai até o eixo dela
    assert {k: _na_planta(b) for k, b in _barras(e, c).items()} == {"A1L1": (0.0, 1.95, 1.5, 1.95), "A1T1": (0.95, 1.0, 0.95, 1.95)}


def test_o_que_nao_cabe_avisa():
    _p, e = _mezanino()
    # a borda a 7 cm do eixo da viga: 7 − 5 cm da mesa dela não deixam lugar para os 10 cm da mesa da travessa
    c = _por(e, cj.PISO, [*CANTOS, *_abertura(0.07, 1.1, 3.0, 1.9)])
    assert not _barras(e, c) and any("perto demais de uma viga" in a for a in _resolvido(e, c).avisos)


# --- o perfil --------------------------------------------------------------------------------------------------------------------------
def test_conta_da_barra_biapoiada_a_mao():
    from estructo.modelo import requadro_piso as rq
    v = {**cj.conferir(cj.PISO, {}), "permanente": 1.0, "variavel": 10.0}
    from estructo.aco import pisos
    peso = pisos.peso_do_piso(v)
    # portantes de 5 mm a cada 30 mm, de 30 mm de altura: 5/30 × 30 × 7.850 = 0,385 kN/m² sem as barras de ligação
    assert 0.385 < peso < 0.45
    t = rq.BarraDoRequadro("T", "W 150 × 13,0", (1.0, 0.0), (1.0, 2.0), (), faixa=0.8)
    w = secao("W 150 × 13,0").area * 77.0                    # kN/m
    m, corte, flecha = rq._aproveitamentos(t, [], v)
    qd = 0.8 * (1.25 * peso + 1.5 * 1.0 + 1.5 * 10.0) + 1.25 * w
    s, aco = secao("W 150 × 13,0"), buscar_aco("ASTM A572 Gr. 50")
    assert m == pytest.approx(qd * 2.0 ** 2 / 8 / ba.flexao_x(s, aco, 2.0).rd, rel=1e-3)
    assert corte == pytest.approx(qd * 2.0 / 2 / (0.6 * 345e3 * 0.148 * 0.0043 / 1.10), rel=0.01)
    qs = 0.8 * (peso + 11.0) + w
    assert flecha == pytest.approx(5 * qs * 2.0 ** 4 / 384 / (200e6 * s.ix) / (2.0 / 350), rel=1e-3)
    # a travessa no meio de uma barra de 3 m: P·L/4 e P·L³/48, mais o peso dela
    x = rq.BarraDoRequadro("L", "W 150 × 13,0", (0.0, 0.0), (3.0, 0.0), (), cargas=[(1.5, t)])
    m, corte, flecha = rq._aproveitamentos(x, [], v)
    P, Ps = 0.8 * (1.25 * peso + 16.5) * 1.0, 0.8 * (peso + 11.0) * 1.0
    assert m == pytest.approx((P * 3.0 / 4 + 1.25 * w * 9 / 8) / ba.flexao_x(s, aco, 3.0).rd, rel=1e-3)
    assert flecha == pytest.approx((Ps * 27 / 48 + 5 * w * 81 / 384) / (200e6 * s.ix) / (3.0 / 350), rel=1e-3)


def test_o_automatico_sobe_o_perfil_ate_passar_e_nao_passa_da_viga():
    _p, e = _mezanino((0.0, 3.0, 6.0))
    larga = _abertura(1.5, 0.5, 4.5, 3.5)
    c = _por(e, cj.PISO, [*CANTOS, *larga], variavel=14.0)
    s = _resolvido(e, c)
    from estructo.modelo import requadro_piso as rq
    v = cj.conferir(c.tipo, c.parametros)
    pior = lambda bs: max(x for b in bs for x in rq._aproveitamentos(b, bs, v))
    nome = s.requadro[0].perfil
    n = cj.REQUADROS.index(nome)
    assert pior(s.requadro) <= 1.0 and n > 0
    antes = _resolvido(e, _com(c, perfil_requadro=cj.REQUADROS[n - 1]))
    assert pior(antes.requadro) > 1.0 and any("mais pesado" in a for a in antes.avisos)
    # com a carga que nenhum de até 200 mm leva, fica o melhor deles e o aviso
    demais = _resolvido(e, _com(c, variavel=20.0, permanente=20.0))
    assert demais.requadro[0].perfil.startswith(("W 200", "W 150")) and any("viga junto da abertura" in a for a in demais.avisos)


def _com(c, **valores):
    import copy
    c = copy.deepcopy(c)
    c.parametros.update(valores)
    return c


# --- a carga e o pórtico ------------------------------------------------------------------------------------------------------------------
def _forcas(s, resultado, ident) -> np.ndarray:
    """(N, Vy, Vz, T, My, Mz) no começo e no fim da barra solta."""
    minhas = sorted((b for b in s.barras if b.origem[0].elemento_id == ident), key=lambda b: b.origem[0].intervalo)
    x = np.asarray(cm_.esforcos_em_bloco(s, resultado, [(b.id, cm_.estacoes(s, b.id, 2)) for b in minhas]))
    return x[0], x[-1]


def test_a_carga_da_borda_vai_a_travessa_e_dela_as_vigas():
    p, e = _mezanino()
    c = _por(e, cj.PISO, [*CANTOS, *LARGA], variavel=4.0)
    q = _barras(e, c)
    soma = lambda i: sum(x.total("Variável") for x in pc.cargas(e) if x.id == i)
    # a travessa de 0,95 leva do meio do vão, 0,475, até a borda, 1,0: 0,525 m; em 0,80 m menos os 5 mm entre as duas tiras. Mais o resto da
    # tira, por cima da mesa da barra ao longo do vão, em cada ponta: 9,875 e 9,75 cm, de 0,475 ao meio do vão até 1,5, 1,225: 0,75 m
    meio, na_ponta = 4.0 * 0.525 * 0.795, [4.0 * 0.75 * x for x in (0.09875, 0.0975)]
    assert soma(q["A1T1"].id) == pytest.approx(meio + sum(na_ponta))
    # a de 3,25, de 3,2 ao meio do vão até 4,5, 3,875; as pontas, de 3,125 a 3,875
    assert soma(q["A1T2"].id) == pytest.approx(4.0 * 0.675 * 0.795 + sum(na_ponta))
    assert not any(soma(q[k].id) for k in ("A1L1", "A1L2", "A1L3", "A1L4"))
    # o total é o do piso: 6,00 × 4,00 menos as juntas entre as quatro tiras e a abertura
    area = sum(x.forma.area for x in _resolvido(e, c).pecas)
    assert sum(x.total("Variável") for x in pc.cargas(e)) == pytest.approx(4.0 * area)
    s, resultados = pdm.portico_resolvido(p, e)[:2]
    r = resultados["Variável"]
    t0, t1 = _forcas(s, r, q["A1T1"].id)
    P, Q = (meio / 2 + x for x in na_ponta)
    assert (abs(t0[2]), abs(t1[2])) == pytest.approx((P, Q), rel=0.02)
    # a barra de 1,50 com a reação da travessa a 0,95 do começo: 0,55/1,50 no começo e 0,95/1,50 no fim, sem momento nas pontas
    a, b = _forcas(s, r, q["A1L1"].id)
    assert abs(a[2]) == pytest.approx(P * 0.55 / 1.5, rel=0.02) and abs(b[2]) == pytest.approx(P * 0.95 / 1.5, rel=0.02)
    assert abs(a[4]) < 1e-6 and abs(b[4]) < 1e-6


def test_o_peso_do_requadro_conta_uma_vez():
    p, e = _mezanino()
    c = _por(e, cj.PISO, [*CANTOS, *LARGA])
    chapas = {x.id: x for x in e.chapas_metalicas}
    g, _q = pc.por_area(c, chapas, {b.id: b for b in e.barras_metalicas})
    area = sum(x.area for k, i in c.criadas.items() if (x := chapas.get(i)) and pc.E_PECA.fullmatch(k))
    # só as chapas (com o rodapé, os grampos e as da ligação); as barras do requadro levam o peso delas no pórtico
    assert g * area == pytest.approx(sum(chapas[i].area * chapas[i].espessura / 1000 * chapas[i].cheio * 77.0 for i in c.criadas.values() if i in chapas), rel=1e-3)
    # e no pórtico o caso do peso próprio traz os 7,8 m de W 150 × 13,0: 16,6 cm² × 77 kN/m³
    s, ids = _snap(p, e), {b.id for b in _barras(e, c).values()}
    proprio = -sum(x.q[2] * s_ for x in s.cargas if x.caso == "PP" and x.origem and x.origem[0].elemento_id in ids for s_ in [_comprimento(s, x.barra_id)])
    assert proprio == pytest.approx((4 * 1.5 + 2 * 0.9) * 16.6e-4 * 77.0, rel=0.01)


def _comprimento(s, ident) -> float:
    nos, b = {n.id: n for n in s.nos}, next(b for b in s.barras if b.id == ident)
    return math.dist(*((nos[n].x, nos[n].y, nos[n].z) for n in (b.no_i, b.no_j)))


def test_barra_mais_baixa_que_a_viga_liga_no_eixo_dela():
    """As vigas como barras soltas de 200 mm e o requadro de 148: 26 mm entre os eixos, com o braço rígido."""
    p, e = _mezanino((0.0, 6.0))
    for x in (1.5, 3.0, 4.5):
        cm.aplicar(e, cm.criar(e, bm.BarraMetalica(f"B{x:g}", inicio=(x, 0.0, COTA - 0.1), fim=(x, 4.0, COTA - 0.1), perfil=PERFIL)))
    for y in (0.0, 4.0):
        cm.aplicar(e, cm.criar(e, bm.BarraMetalica(f"T{y:g}", inicio=(0.0, y, COTA - 0.1), fim=(6.0, y, COTA - 0.1), perfil=PERFIL)))
    c = _por(e, cj.PISO, [*CANTOS, *LARGA], variavel=4.0)
    q = _barras(e, c)
    assert len(q) == 6
    s = _snap(p, e)
    assert not [d for d in s.diagnosticos if "DESCONEXO" in d.codigo or "SOLTO" in d.codigo]
    s, r = pdm.portico_resolvido(p, e)[:2]
    r = r["Variável"]
    a, b = _forcas(s, r, q["A1L1"].id)
    P = 4.0 * (0.525 * 0.795 / 2 + 0.75 * 0.09875)
    # a de 1,5 é barra solta e desce mais que a de 0; a barra rotulada não sente
    assert abs(b[2]) == pytest.approx(P * 0.95 / 1.5, rel=0.02) and abs(a[2]) == pytest.approx(P * 0.55 / 1.5, rel=0.02)


# --- a ligação ------------------------------------------------------------------------------------------------------------------------------
def test_ligacao_a_mao():
    _p, e = _mezanino()
    c = _por(e, cj.PISO, [*CANTOS, *LARGA])
    por = {o.id: o for campo in ("chapas_metalicas", "parafusos_metalicos", "soldas_metalicas") for o in getattr(e, campo)}
    b = _barras(e, c)["A1L1"]
    a572 = buscar_aco("ASTM A572 Gr. 50")
    x = requadros.Ponta(b.perfil, a572, por[c.criadas["A1L1iCH"]], por[c.criadas["A1L1iPF"]], por[c.criadas["A1L1iS"]],
                        [r[1:] for r in c.recortes if r[0] == b.id], 4.3, a572, b.comprimento)
    # chapa A36 de 113 × 70 × 6,35, de −59 a +54 do eixo; dois 1/2" A325 (furo de 14) a 40 mm da alma, em +35 e −40; alma de 4,3 mm recortada 20 mm
    # em cima (até +54), de 10 a 57,85 mm; filete de 3 mm dos dois lados, E70
    assert (x.t, x.altura, x.largura, x.d, x.furo, x.perna, x.fw) == pytest.approx((6.35, 113.0, 70.0, 12.7, 14.0, 3.0, 485.0))
    assert x.lugares == [pytest.approx((40.0, -40.0)), pytest.approx((40.0, 35.0))]
    assert (x.recuo, x.recorte, x.cima, x.baixo) == pytest.approx((10.0, 57.85, 54.0, -74.0))
    r = {q.titulo: q for q in x.conferir(20.0, 5.0)}
    # M = 20 × 40 = 800 kN·mm; Σz² = 2 × 37,5² = 2812,5: 800 × 37,5/2812,5 + 5/2 = 13,167 na horizontal e 10 na vertical → 16,533 kN
    fb = math.hypot(13.1667, 10.0)
    espera = {
        "Corte no parafuso": (fb, 0.4 * 126.677 * 825 / 1350),
        # a menor distância livre é 19 − 7 = 12 mm, na chapa e na alma
        "Contato na chapa": (fb, 1.2 * 12 * 6.35 * 400 / 1350),
        "Contato na alma": (fb, 1.2 * 12 * 4.3 * 450 / 1350),
        # corre 94 mm: Agv 596,9; Anv 596,9 − 1,5 × 16 × 6,35 = 444,5; Ant (30 − 8) × 6,35 = 139,7; governa o escoamento, 0,6 × 250 × 596,9
        "Rasgamento em bloco da chapa": (math.hypot(20, 5), (89535 + 400 * 139.7) / 1350),
        # Agv 94 × 4,3 = 404,2; Anv 404,2 − 103,2 = 301,0; Ant (30 − 8) × 4,3 = 94,6; governa a ruptura, 0,6 × 450 × 301
        "Rasgamento em bloco da alma": (math.hypot(20, 5), (81270 + 450 * 94.6) / 1350),
        "Cortante na chapa": (20.0, 0.6 * 400 * (113 - 32) * 6.35 / 1350),
        "Cortante na alma": (20.0, 0.6 * 450 * (128 - 32) * 4.3 / 1350),
        # W = 6,35 × 113²/6 = 13.513,9 mm³ → 3,0713 kN·m; a normal de 5 kN sobre 113 × 6,35 × 250/1,1 = 163,08 kN entra pela parcela dela
        "Flexão da chapa": (0.8 + 3.0713 * 5 / 163.08, 3.0713),
        "Flexão da alma no recorte": (20 * 0.05785, 4.3 * 128 ** 2 / 6 * 345 / 1.1 / 1e6),
        # por mm: V 20/226 = 0,0885; M 800/(2 × 113²/6) = 0,18796 com N 5/226 = 0,02212 → 0,22796 kN/mm; 0,6 × 485 × 2,1213/1,35
        "Solda da chapa": (227.96, 0.6 * 485 * 2.12132 / 1.35),
        "Alma do apoio junto da solda": (227.96, 0.6 * 450 * 4.3 / 1.35),
    }
    assert set(r) == set(espera)
    for titulo, (sd, rd) in espera.items():
        assert (r[titulo].sd, r[titulo].rd) == pytest.approx((sd, rd), rel=1e-3), titulo


def test_ligacao_na_verificacao_e_sem_a_chapa():
    p, e = _mezanino()
    c = _por(e, cj.PISO, [*CANTOS, *LARGA], variavel=4.0)
    r = ve.verificar(p, e, pdm.portico_resolvido(p, e))
    (x,) = [q for q in r.perfis if q.tipo == requadros.LIGACAO]
    # a mais carregada é a travessa de 3,25: cada ponta com 1,5 × 4,0 × (0,675 × 0,795/2 + 0,75 × 0,09875) = 2,05 kN
    # de sobrecarga, mais os pesos: 1,25 × 0,4 kN/m² na mesma área e 1,25 × 0,128 × 0,45 da barra, 0,24 kN
    assert x.nome.startswith("PM1-A1T2") and x.ok
    V = next(q.valor for q in x.verificacoes[0].passos if q.simbolo == "V")
    assert V == pytest.approx(2.05 + 0.24, rel=0.03)
    assert len([q for q in r.perfis if q.tipo == bm.REQUADRO]) == 6
    e.chapas_metalicas = [q for q in e.chapas_metalicas if q.id != c.criadas["A1L1iCH"]]
    r = ve.verificar(p, e, pdm.portico_resolvido(p, e))
    assert any("sem verificar em A1L1i" in a for a in r.avisos)


def test_na_viga_de_concreto_placa_com_chumbadores():
    _p, e = _mezanino()
    for v in e.pavimentos[1].vigas[:2]:
        v.perfil, v.b, v.h = "", 0.20, 0.50
    c = _por(e, cj.PISO, [*CANTOS, *_abertura(1.0, 1.1, 2.8, 1.9)])
    assert set(_barras(e, c)) == {"A1L1", "A1L2", "A1T1"}
    assert {"A1L1iCB", "A1L1fCB", "A1L2iCB", "A1L2fCB"} <= set(c.criadas) and "A1T1iCB" not in c.criadas
    por = {x.id: x for x in (*e.chapas_metalicas, *e.parafusos_metalicos)}
    placa, grupo = por[c.criadas["A1L1iCH"]], por[c.criadas["A1L1iCB"]]
    # a placa na face da viga, a 10 cm do eixo, com o meio da espessura em 0,10 + 0,00635/2, e quatro chumbadores
    assert placa.origem[0] == pytest.approx(0.10 + 0.00635 / 2) and len(grupo.lugares) == 4 and grupo.chumbador
    assert any("não é verificada" in a for a in _resolvido_com_criar(e, c))


def _resolvido_com_criar(e, c) -> list[str]:
    from estructo.modelo import macros_piso as mp
    return mp.piso(c, cj.conferir(c.tipo, c.parametros), e).avisos


# --- a macro --------------------------------------------------------------------------------------------------------------------------------
def test_refazer_nao_le_as_proprias_barras_e_guarda_os_ids(tmp_path):
    p, e = _mezanino()
    c = _por(e, cj.PISO, [*CANTOS, *LARGA])
    barras, criadas = dict(c.barras), dict(c.criadas)
    outra = _com(c, variavel=3.5)
    d = cj.lancar(e, outra)
    cm.aplicar(e, d)
    agora = next(x for x in e.conjuntos_metalicos if x.id == c.id)
    assert agora.barras == barras and agora.criadas == criadas
    d = cj.lancar(e, _com(agora, requadro=cj.SEM_REQUADRO))
    cm.aplicar(e, d)
    agora = next(x for x in e.conjuntos_metalicos if x.id == c.id)
    assert not [b for b in e.barras_metalicas if b.funcao == bm.REQUADRO] and not [k for k in agora.criadas if k[0] == "A"]
    cm.reverter(e, d)
    agora = next(x for x in e.conjuntos_metalicos if x.id == c.id)
    assert agora.barras == barras and {b.id for b in e.barras_metalicas} == set(barras.values())
    arq.salvar(p, tmp_path / "x.ecalc")
    lido = arq.abrir(tmp_path / "x.ecalc").edificios[0]
    assert lido.barras_metalicas == e.barras_metalicas and lido.conjuntos_metalicos == e.conjuntos_metalicos


def test_copiar_leva_o_recorte_da_barra():
    p, e = _mezanino()
    c = _por(e, cj.PISO, [*CANTOS, *LARGA])
    tudo = [c.id, *c.barras.values(), *c.criadas.values()]
    cm.aplicar(e, cm.copiar(e, tudo, 0.0, 10.0))
    novo = next(x for x in e.conjuntos_metalicos if x.id != c.id)
    assert len(novo.barras) == len(c.barras) and len(novo.recortes) == len(c.recortes) == 4 * 2 + 2 * 4        # nas travessas, em cima e embaixo
    assert {r[0] for r in novo.recortes} == {i for i in novo.barras.values()}


def test_duas_aberturas_na_mesma_linha_dividem_a_barra():
    _p, e = _mezanino((0.0, 3.0, 6.0))
    c = _por(e, cj.PISO, [*CANTOS, *_abertura(0.8, 0.5, 1.2, 1.5), *_abertura(1.9, 0.5, 2.3, 1.5)], requadro=cj.SEMPRE)
    q = _barras(e, c)
    # quatro travessas e só duas barras ao longo do vão de 3 m
    assert sorted(k for k in q if "L" in k) == ["A1L1", "A1L2"] and len([k for k in q if "T" in k]) == 4


@pytest.mark.parametrize("nervura", [cj.BARRA_CHATA, cj.CANTONEIRA])
def test_a_nervura_para_na_travessa(nervura):
    _p, e = _mezanino((0.0, 3.0, 6.0))
    c = _por(e, cj.PISO, [*CANTOS, *_abertura(2.0, 1.0, 4.0, 3.0)], piso=cj.DE_XADREZ, nervura=nervura)
    q = _barras(e, c)
    assert {"A1T1", "A1T2"} <= set(q)
    s = _resolvido(e, c)
    from estructo.geometria import pecas_de_aco as pa
    ids = {i for k, i in {**c.criadas, **c.barras}.items() if "N" in k}
    assert ids
    meias = {k: (round(float(b.inicio[0]), 3), 0.05) for k, b in q.items() if "T" in k}
    for x in pa.prismas(e, ids):
        pts = np.vstack(x.faces)
        for eixo, meia in meias.values():
            if pts[:, 1].max() > 1.0 and pts[:, 1].min() < 3.0:      # nenhuma atravessa a mesa da travessa
                assert pts[:, 0].max() <= eixo - meia + 1e-6 or pts[:, 0].min() >= eixo + meia - 1e-6
    assert not [a for a in s.avisos if "borda" in a]


def test_os_parafusos_do_piso_nao_caem_no_recorte_da_travessa():
    _p, e = _mezanino()
    c = _por(e, cj.PISO, [*CANTOS, *LARGA])
    por = {x.id: x for x in e.parafusos_metalicos}
    lugares = [q for k, i in c.criadas.items() if k.startswith("PL") and i in por for q in por[i].lugares]
    # na mesa da travessa de 0,95, de 0,90 a 1,00: a mesa dela só existe depois do recorte, de 1,05 + 0,06 a 1,95 − 0,06
    na_travessa = [q for q in lugares if 0.90 < q[0] < 1.0 and 1.1 < q[1] < 1.9]
    assert len(na_travessa) >= 2 and all(1.11 <= q[1] <= 1.89 for q in na_travessa)


# --- o que esbarra ----------------------------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("g", [0.10, 0.12, 0.19])
def test_duas_aberturas_perto_demais_nao_poem_uma_travessa_na_outra(g):
    _p, e = _mezanino((0.0, 3.0, 6.0))
    c = _por(e, cj.PISO, [*CANTOS, *_abertura(0.6, 0.5, 1.2, 1.5), *_abertura(1.2 + g, 0.5, 2.3, 1.5)], requadro=cj.SEMPRE)
    xs = sorted(round(float(b.inicio[0]), 3) for k, b in _barras(e, c).items() if "T" in k)
    # entre as duas mesas de 10 cm não há lugar: fica só a primeira, em 1,2 + 0,05
    assert xs == [0.55, 1.25, 2.35]
    assert any("esbarra no da abertura 1" in a for a in _resolvido(e, c).avisos)


@pytest.mark.parametrize("x, y", [(0.75, 2.0), (1.5, 1.2), (1.5, 1.05)])
def test_o_pilar_que_acaba_no_piso_tambem_barra(x, y):
    _p, e = _mezanino()
    pavs = e.pavimentos
    e.pilares.append(el.Pilar(nome="PX", x=x, y=y, nasce_pavimento_id=pavs[0].id, morre_pavimento_id=pavs[1].id,
                              lances=[el.LancePilar(pavs[1].id, perfil="HP 250 × 62,0")]))
    c = _por(e, cj.PISO, [*CANTOS, *LARGA])
    assert {k for k, b in _barras(e, c).items() if b.inicio[0] < 1.4} == set()
    assert any("abertura 1: ele esbarra em PX" in a for a in _resolvido(e, c).avisos)


def test_abertura_marcada_alem_do_piso():
    _p, e = _mezanino()
    c = _por(e, cj.PISO, [*CANTOS, *_abertura(1.0, -0.01, 3.2, 1.0)])
    assert len(_barras(e, c)) == 6 and not _resolvido(e, c).avisos


def test_tira_deitada_na_barra_nao_vence_vao():
    """A tira de 1,9 a 1,9975 está inteira na mesa da barra de 1,95, de 1,90 a 2,00; sem abertura o mesmo piso passa, e com ela também."""
    p, e = _mezanino()
    c = _por(e, cj.PISO, [*CANTOS, *LARGA], piso=cj.DE_XADREZ)
    s = _resolvido(e, c)
    (f,) = [f for x in s.pecas for f in x.faixas if 1.85 < f.t0 < f.t1 < 1.9976]
    # vãos 0–0,95–1,5 e 3–3,25–4,5 em cima das duas barras; os livres são 1,5–3 e 4,5–6
    assert [tuple(round(float(v), 3) for v in x) for x in f.vaos_livres] == [(1.5, 3.0), (4.5, 6.0)]
    assert not s.avisos and not [a for a in _resolvido_com_criar(e, c) if "chapa" in a]
    r = ve.verificar(p, e, pdm.portico_resolvido(p, e))
    assert all(x.ok for x in r.perfis if x.tipo == "Peça de piso")


def test_chapa_dos_dois_lados_da_mesma_alma():
    _p, e = _mezanino((0.0, 3.0, 6.0))
    por = lambda c: {o.id: o for campo in ("chapas_metalicas", "parafusos_metalicos", "soldas_metalicas") for o in getattr(e, campo)}
    c = _por(e, cj.PISO, [*CANTOS, *_abertura(1.0, 1.1, 5.0, 1.9)], requadro=cj.SEMPRE)
    q, o, a572 = _barras(e, c), por(c), buscar_aco("ASTM A572 Gr. 50")
    # A1L1 vai de 0 a 3 e A1L3 de 3 a 6: duas chapas nas costas uma da outra na alma da viga de 3
    fim, comeco = (o[c.criadas[k]] for k in ("A1L1fCH", "A1L3iCH"))
    assert math.dist(fim.origem, comeco.origem) == pytest.approx(math.hypot(0.0043, 0.0), abs=0.02)
    rd = [{x.titulo: x.rd for x in requadros.Ponta(q["A1L1"].perfil, a572, fim, o[c.criadas["A1L1fPF"]], o[c.criadas["A1L1fS"]], [], 4.3, a572, 3.0, dois)
           .conferir(10.0, 0.0)}["Alma do apoio junto da solda"] for dois in (False, True)]
    assert rd == pytest.approx([0.6 * 450 * 4.3 / 1.35, 0.6 * 450 * 4.3 / 1.35 / 2])


def test_o_piso_vizinho_se_refaz_quando_o_requadro_sai():
    p, e = _mezanino()
    canto = lambda y0, y1: _abertura(0.0, y0, 6.0, y1)
    um = _por(e, cj.PISO, [*canto(0.0, 2.0), *_abertura(1.0, 1.0, 3.2, 2.0)])
    dois = _por(e, cj.PISO, [*canto(2.0, 4.0), *_abertura(1.0, 2.0, 3.2, 3.0)])
    antes = len(_barras(e, dois))
    um = next(x for x in e.conjuntos_metalicos if x.id == um.id)
    cm.aplicar(e, cj.lancar(e, _com(um, requadro=cj.SEM_REQUADRO)))
    dois = next(x for x in e.conjuntos_metalicos if x.id == dois.id)
    assert antes < 6 and len(_barras(e, dois)) == 6                  # as que eram do outro agora são dele
    assert ve.verificar(p, e, pdm.portico_resolvido(p, e)).perfis


def test_viga_ao_lado_mais_baixa_que_o_perfil_escolhido():
    _p, e = _mezanino()
    cm.aplicar(e, cm.criar(e, bm.BarraMetalica("B1", inicio=(0.0, 1.0, COTA - 0.074), fim=(1.5, 1.0, COTA - 0.074), perfil="W 150 × 13,0")))
    c = _por(e, cj.PISO, [*CANTOS, *_abertura(1.0, 1.1, 2.8, 1.9)], perfil_requadro="W 200 × 19,3")
    assert not _barras(e, c) and any("mais baixa que as barras" in a for a in _resolvido(e, c).avisos)


def test_editar_o_piso_com_o_vizinho_e_com_barra_que_chega_no_requadro():
    _p, e = _mezanino()
    canto = lambda y0, y1: _abertura(0.0, y0, 6.0, y1)
    um = _por(e, cj.PISO, [*canto(0.0, 2.0), *_abertura(1.0, 1.0, 3.2, 2.0)])
    dois = _por(e, cj.PISO, [*canto(2.0, 4.0), *_abertura(1.0, 2.0, 3.2, 3.0)])
    da = lambda c: next(x for x in e.conjuntos_metalicos if x.id == c.id)
    assert [len(_barras(e, da(c))) for c in (um, dois)] == [6, 4]
    cm.aplicar(e, cj.lancar(e, _com(da(um), variavel=4.0)))
    assert [len(_barras(e, da(c))) for c in (um, dois)] == [6, 4]
    # a abertura do primeiro se afasta meio metro: o segundo perde as barras que eram dele e põe as suas
    movida = _com(da(um))
    movida.pontos[4:] = _abertura(1.0, 0.5, 3.2, 1.5)
    d = cj.lancar(e, movida)
    antes = {b.id: b for b in e.barras_metalicas}
    cm.aplicar(e, d)
    assert [len(_barras(e, da(c))) for c in (um, dois)] == [6, 6]
    cm.reverter(e, d)
    assert {b.id: b for b in e.barras_metalicas} == antes


@pytest.mark.parametrize("a", [(0.0, 1.5, COTA - 0.074), (2.0, 1.5, COTA - 1.0)])
def test_barra_que_chega_a_travessa_nao_a_tira(a):
    _p, e = _mezanino()
    c = _por(e, cj.PISO, [*CANTOS, *LARGA])
    cm.aplicar(e, cm.criar(e, bm.BarraMetalica("B1", inicio=(0.95, 1.5, COTA - 0.074), fim=a, perfil="W 150 × 13,0")))
    cm.aplicar(e, cj.lancar(e, _com(c, variavel=4.0)))
    assert len(_barras(e, next(x for x in e.conjuntos_metalicos if x.id == c.id))) == 6


def test_barra_que_atravessa_o_lugar_da_travessa_recusa():
    _p, e = _mezanino()
    cm.aplicar(e, cm.criar(e, bm.BarraMetalica("B1", inicio=(0.0, 1.5, COTA - 0.074), fim=(1.5, 1.5, COTA - 0.074), perfil="W 150 × 13,0")))
    c = _por(e, cj.PISO, [*CANTOS, *LARGA])
    assert "A1T1" in _barras(e, c) and len(_barras(e, c)) == 3 and any("esbarra em B1" in a for a in _resolvido(e, c).avisos)


def test_perfil_mais_alto_que_a_viga_de_apoio_recusa():
    _p, e = _mezanino()
    c = _por(e, cj.PISO, [*CANTOS, *LARGA], perfil_requadro="W 310 × 32,7")
    assert not _barras(e, c) and any("mais baixa que as barras" in a for a in _resolvido(e, c).avisos)


def test_poste_que_passa_pelo_piso_barra_e_o_que_acaba_nele_nao():
    """O poste com a face rente à abertura tem o eixo no eixo do requadro."""
    for topo, sobram in ((COTA + 3.0, 3), (COTA - 0.148 / 2, 6)):
        _p, e = _mezanino()
        cm.aplicar(e, cm.criar(e, bm.BarraMetalica("Q1", inicio=(0.95, 1.05, 0.0), fim=(0.95, 1.05, topo), perfil="W 150 × 13,0")))
        c = _por(e, cj.PISO, [*CANTOS, *LARGA])
        assert len(_barras(e, c)) == sobram and any("esbarra em Q1" in a for a in _resolvido(e, c).avisos) == (sobram == 3)


def test_barra_deitada_no_lugar_do_requadro_barra():
    _p, e = _mezanino()
    cm.aplicar(e, cm.criar(e, bm.BarraMetalica("Q1", inicio=(0.0, 1.05, COTA - 0.074), fim=(0.7, 1.05, COTA - 0.074), perfil="W 150 × 13,0")))
    c = _por(e, cj.PISO, [*CANTOS, *LARGA])
    assert len(_barras(e, c)) == 3 and any("esbarra em Q1" in a for a in _resolvido(e, c).avisos)


@pytest.mark.parametrize("y", [1.5, 1.65, 1.75, 1.9, 2.3])
def test_a_divisa_dos_pisos_nao_depende_do_arredondamento(y):
    _p, e = _mezanino()
    _por(e, cj.PISO, [*_abertura(0.0, 0.0, 6.0, y), *_abertura(1.0, y - 0.8, 3.2, y)])
    dois = _por(e, cj.PISO, [*_abertura(0.0, y, 6.0, 4.0), *_abertura(1.0, y, 3.2, y + 0.8)])
    # as duas barras ao longo do vão do lado da divisa são as do primeiro
    # a borda de cima da abertura cai a menos de 5 cm da junta em dois dos casos e vai até ela, com aviso (D-4433)
    avisos = [a for a in _resolvido(e, dois).avisos if "foi até a junta das peças" not in a]
    assert len(_barras(e, dois)) == 4 and not avisos


def test_marca_da_barra_do_requadro():
    from estructo.aco import numeracao
    from estructo.criterios.catalogo.metalicas import PREFIXOS
    assert PREFIXOS[numeracao.DA_FUNCAO[bm.REQUADRO]][1] == "RQ"


def test_detalhe_da_ligacao_do_requadro_nas_pranchas():
    """A chapa do requadro sai como detalhe de ligação, com o nome dela, e o grampo do piso, que prende a barra na chapinha solta, não vira nó."""
    from estructo.aplicacoes import metalica_cena as mc
    from estructo.aplicacoes import metalica_desenho as md
    p, e = _mezanino()
    c = _por(e, cj.PISO, [*CANTOS, *LARGA])
    obra = md.montar(e, p.criterios)
    das_barras = [n for d in obra.ligacoes for n in d.nos if n.tipo in mc.DAS_BARRAS]
    chapas = {i for k, i in c.criadas.items() if k.startswith("A") and k.endswith("CH")}
    assert len(das_barras) == len(chapas) and all(n.requadro and n.tipo == mc.DE_BARRA for n in das_barras)
    textos = [str(getattr(o.anotacao, "texto", "") or "") for d in md.documentos(e, p.criterios)[0] if d.nome.startswith("Detalhe") for o in d.objetos]
    assert "REQUADRO" in textos and "CONTRAVENTAMENTO" not in textos
    assert "VISTA AO LONGO DA VIGA" in textos and "VISTA AO LONGO DO VIGA" not in textos
