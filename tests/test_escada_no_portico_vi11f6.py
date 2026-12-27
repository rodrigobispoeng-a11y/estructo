"""VI.11f6 (D-2936): os lances e o patamar da escada como lajes inclinadas dentro do pórtico em Modelo VI, como o superelemento do TQS.

O caso é o U do BOT4 (`test_patamar_solto_bot4`): E1 sobe de (0; 0,6; 0,20) a (4; 0,6; 1,60), o patamar L1 vai de x = 4,0 a 5,2 e de
y = 0 a 2,5 na cota 1,60, e o E2 sobe de (4; 1,9; 1,60) a (0; 1,9; 3,00). O pé está na VE2 (cota 0,20) e o topo na V4 (cota 3,00).
Oráculos à mão: a malha de 0,35 m com origem em zero, a seção de cada barra (A ÷ 10, I × 0,3 e torção ÷ 6 com a largura na inclinação) e a
estática do corpo livre da escada inteira cortada em x = 0.
"""
from __future__ import annotations

import math
from dataclasses import replace
from types import SimpleNamespace

import numpy as np
import pytest

from estructo.analitico import cargas as cg
from estructo.analitico import escadas_no_portico as ep
from estructo.analitico import portico
from estructo.analitico import transferencia as tr
from estructo.analitico.solver import snapshot as ss
from estructo.geometria.secoes import j_retangulo
from estructo.modelo import Criterio, Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el

from test_patamar_solto_bot4 import PP_LANCE, PP_PATAMAR
from test_patamar_solto_bot4 import _caso as caso_bot4

CASOS = ("PP", "Permanente", "Variável")
ESCADA = ("E1", "E2", "L1")


def _transferir(ligado=1, mudar=lambda ed, tipo: None, *criterios):
    proj, ed, tipo = caso_bot4()
    ed.modelo_estrutural = "VI"
    mudar(ed, tipo)
    proj.criterios.append(Criterio("portico_vi_escadas", ligado, "edifício", ed.id))
    # a faixa da borda, que o TQS só põe na planta com nervurada ou treliçada (D-3877), fica ligada para ser conferida
    criterios = {"portico_vi_escadas_faixa_da_borda": 2, **dict(criterios)}
    proj.criterios += [Criterio(c, v, "edifício", ed.id) for c, v in criterios.items()]
    return tr.transferir_edificio(proj, ed, cg.carregar_portico(proj, ed, portico.gerar(proj, ed)), isolar=False).portico


@pytest.fixture(scope="module")
def com():
    return _transferir()


@pytest.fixture(scope="module")
def sem():
    return _transferir(0)


def _xyz(s):
    return {n.id: np.array((n.x, n.y, n.z)) for n in s.nos}


def _barras(s, elemento, motivo=ep.MOTIVO):
    return [b for b in s.barras if b.origem and b.origem[0].elemento_id == elemento and b.origem[0].motivo == motivo]


def _total(s, caso):
    r = ss.resolver_snapshot(s, caso)
    return r, sum(v[2] for v in r.reacoes.values())


def test_malha_na_coordenada_da_laje_e_no_plano_do_lance(com):
    """E1, largura 1,20 em y = 0,6: bordas em 0 e 1,2; linhas de 0,35 em y = 0,35, 0,70 e 1,05; transversais de x = 0,35 a 3,85. No
    patamar, x = 4,20, 4,55 e 4,90 e y = 0,35 a 2,45 menos a que fica a menos de 2 cm da borda (nenhuma)."""
    assert com.erros == []
    p = _xyz(com)
    longas, transversais = [], []
    for b in _barras(com, "E1"):
        a, c = p[b.no_i], p[b.no_j]
        for q in (a, c):
            assert q[2] == pytest.approx(0.20 + 1.40 * q[0] / 4.0, abs=1e-5)
        (longas if abs(a[1] - c[1]) < 1e-6 else transversais).append((a, c))
    assert sorted({round(a[1], 3) for a, _c in longas}) == [0.35, 0.70, 1.05]
    assert sorted({round(a[0], 3) for a, _c in transversais}) == [round(0.35 * k, 3) for k in range(1, 12)]
    bordas = _barras(com, "E1", ep.MOTIVO_BORDA)
    assert sorted({round(p[b.no_i][1], 3) for b in bordas}) == [0.0, 1.2]
    do_patamar = _barras(com, "L1")
    assert sorted({round(p[b.no_i][0], 3) for b in do_patamar if abs(p[b.no_i][0] - p[b.no_j][0]) < 1e-6}) == [4.2, 4.55, 4.9]
    # os lances chegam aos nós do patamar
    nos_l1 = {n for b in do_patamar for n in (b.no_i, b.no_j)}
    chegam = {n for e in ("E1", "E2") for b in _barras(com, e) for n in (b.no_i, b.no_j) if abs(p[n][0] - 4.0) < 1e-6}
    assert chegam and chegam <= nos_l1


def test_rigidez_das_barras(com):
    """h 10: longitudinal e transversal de 0,35 × 0,10, borda de 0,0175 × 0,10; área ÷ 10; na ELU inércia × 0,3 e torção ÷ 6; na
    transversal a torção é a da largura medida na inclinação, 0,35 / cos(atan(1,4 / 4)). No plano do lance a inércia é a inteira, na transversal
    a da largura na inclinação, e os eixos dela seguem o lance: normal (−1,4; 0; 4) (D-3879; antes levava os 0,3 da flexão, uma leitura
    da OBRA-7 que o RSX do superelemento da EST-SONDA-ESCADA-R2 desmente)."""
    secoes = {x.id: x for x in com.secoes}
    p = _xyz(com)
    cosseno = 4.0 / math.hypot(4.0, 1.4)
    na_inclinacao = j_retangulo(0.35 / cosseno, 0.10) / j_retangulo(0.35, 0.10)
    for motivo, largura in ((ep.MOTIVO, 0.35), (ep.MOTIVO_BORDA, 0.0175)):
        barras = _barras(com, "E1", motivo)
        assert barras
        for b in barras:
            m = dict(b.modificadores)["ELU_vertical"]
            transversal = abs(p[b.no_i][0] - p[b.no_j][0]) < 1e-6
            assert secoes[b.secao_id].area == pytest.approx(largura * 0.10)
            no_plano = 1.0 / cosseno ** 3 if transversal else 1.0
            assert m == pytest.approx((0.1, 0.3, no_plano, (na_inclinacao if transversal else 1.0) / 6.0))
            assert b.v_ref == pytest.approx((-1.4 / math.hypot(4.0, 1.4), 0.0, cosseno) if transversal else (0.0, 0.0, 1.0))
            assert dict(b.modificadores)["ELS"][:3] == pytest.approx((0.1, 1.0, no_plano))


def test_pesos_e_reacoes_iguais_aos_de_antes(com, sem):
    """Só muda por onde a carga desce: a soma das reações é a mesma com e sem a escada no pórtico, e o peso da escada é o do somatório."""
    for caso in CASOS:
        assert _total(com, caso)[1] == pytest.approx(_total(sem, caso)[1], rel=1e-6)
    p = _xyz(com)
    dono = {b.id: b for e in ESCADA for b in _barras(com, e)}
    peso = {e: np.zeros(4) for e in ESCADA}
    for c in com.cargas:
        if c.caso == "PP" and c.barra_id in dono:
            b = dono[c.barra_id]
            a, z = p[b.no_i], p[b.no_j]
            w = -c.q[2] * math.dist(a, z)
            peso[b.origem[0].elemento_id] += w * np.array((1.0, *(a + z) / 2))
    centros = {"E1": (2.0, 0.6), "E2": (2.0, 1.9), "L1": (4.6, 1.25)}
    for e, total in (("E1", PP_LANCE), ("E2", PP_LANCE), ("L1", PP_PATAMAR)):
        assert peso[e][0] == pytest.approx(total, rel=1e-3)
        assert peso[e][1:3] / peso[e][0] == pytest.approx(centros[e], abs=1e-3)      # a resultante no centro da peça


def test_empuxo_pela_estatica_do_corpo_livre(com):
    """A escada cortada em x = 0: V soma o peso, os empuxos do pé e do topo são iguais e contrários e, com o braço de 2,80 m entre as cotas
    0,20 e 3,00, H · 2,80 + My do pé e do topo = 2 · PP_LANCE · 2,0 + PP_PATAMAR · 4,6. A viga de cima é puxada para a escada."""
    r = ss.resolver_snapshot(com, "PP")
    p = _xyz(com)
    F, M = {"E1": np.zeros(3), "E2": np.zeros(3)}, np.zeros(3)
    for e in F:
        for motivo in (ep.MOTIVO, ep.MOTIVO_BORDA):
            for b in _barras(com, e, motivo):
                pontas = [k for k, n in enumerate((b.no_i, b.no_j)) if abs(p[n][0]) < 1e-6]
                if len(pontas) != 1:
                    continue                                                       # a transversal sobre o apoio, se houver
                k, n = pontas[0], (b.no_i, b.no_j)[pontas[0]]
                R, s = np.array(r.eixos[b.id]), np.array(r.esforcos[b.id][6 * pontas[0]:6 * pontas[0] + 6])
                F[e] += R.T @ s[:3]
                M += R.T @ s[3:] + np.cross(p[n], R.T @ s[:3])
    W = 2 * PP_LANCE + PP_PATAMAR
    assert F["E1"][2] + F["E2"][2] == pytest.approx(W, rel=2e-3)
    assert F["E1"][0] == pytest.approx(-F["E2"][0], abs=1e-3 * W)
    assert M[1] == pytest.approx(-(2 * PP_LANCE * 2.0 + PP_PATAMAR * 4.6), rel=2e-3)
    H = F["E1"][0]
    assert H > 0.0                                                                 # o apoio de baixo empurra a escada
    assert 0.6 < H * 2.80 / (2 * PP_LANCE * 2.0 + PP_PATAMAR * 4.6) <= 1.0


def test_ponta_sobre_a_viga_e_articulada_e_o_empuxo_sai_da_estatica(com):
    """D-3873: as barras do lance que saem da VE2 e da V4 têm o giro da flexão solto; as que chegam ao patamar são contínuas. Sem momento no pé e no
    topo, H · 2,80 = 2 · PP_LANCE · 2,0 + PP_PATAMAR · 4,6 (sobram só as faixas das bordas, 0,3 %). Com o critério em 0 nenhuma é solta."""
    p = _xyz(com)
    r = ss.resolver_snapshot(com, "PP")
    for e in ("E1", "E2"):
        for b in _barras(com, e):
            longa = abs(p[b.no_i][1] - p[b.no_j][1]) < 1e-6
            for n, solta, k in ((b.no_i, b.liberacoes_i, 0), (b.no_j, b.liberacoes_j, 6)):
                na_viga = longa and abs(p[n][0]) < 1e-6
                assert solta == ((False, False, False, False, True, False) if na_viga else (False,) * 6)
                if na_viga:
                    assert r.esforcos[b.id][k + 4] == pytest.approx(0.0, abs=1e-6)
    H = 0.0
    for motivo in (ep.MOTIVO, ep.MOTIVO_BORDA):
        for b in _barras(com, "E1", motivo):
            pontas = [k for k, n in enumerate((b.no_i, b.no_j)) if abs(p[n][0]) < 1e-6]
            if len(pontas) == 1:
                k = pontas[0]
                H += (np.array(r.eixos[b.id]).T @ np.array(r.esforcos[b.id][6 * k:6 * k + 3]))[0]
    assert H == pytest.approx((2 * PP_LANCE * 2.0 + PP_PATAMAR * 4.6) / 2.80, rel=5e-3)
    solto = _transferir(1, lambda ed, tipo: None, ("portico_vi_escadas_articuladas_na_viga", 0))
    assert not any(any(b.liberacoes_i) or any(b.liberacoes_j) for e in ("E1", "E2") for b in _barras(solto, e))


def test_criterio_zero_segue_como_antes(sem):
    assert not any(_barras(sem, e, m) for e in ESCADA for m in (ep.MOTIVO, ep.MOTIVO_BORDA))
    assert not any(d.codigo == "VI-ESCADA-FORA" for d in sem.diagnosticos)


@pytest.mark.parametrize("caso", ["patamar recortado", "sem viga no pé"])
def test_grupo_que_nao_entra_fica_como_antes_com_aviso(caso):
    def mudar(ed, tipo):
        if caso == "patamar recortado":
            tipo.lajes[0].contorno = [(4.0, 0.0), (5.2, 0.0), (5.2, 1.5), (4.8, 2.5), (4.0, 2.5)]
        else:
            tipo.vigas = [v for v in tipo.vigas if v.id != "VE2"]
    um, zero = _transferir(1, mudar), _transferir(0, mudar)
    avisos = [d for d in um.diagnosticos if d.codigo == "VI-ESCADA-FORA"]
    assert {d.elemento_id for d in avisos} == {"E1", "E2"}
    assert not any(_barras(um, e) for e in ESCADA)
    assert [(c.barra_id, c.caso, c.q) for c in um.cargas] == [(c.barra_id, c.caso, c.q) for c in zero.cargas]


def _lance_entre_lajes(y=2.0, fck=(30.0, 30.0), mudar=lambda pisos: None, faixa=1):
    """Um lance só, de (0; y; 3,00) a (4; y; 6,00), largura 1,20, entre dois pisos com laje maciça de y = 0 a 3,50 e x de −3,50 a 0 e de 4 a 7,50."""
    ed = Edificio("Lance", "Residencial", modelo_estrutural="VI", pavimentos=[
        Pavimento("Fundação", 0.0, 3.0, "Fundação"), Pavimento("Piso 1", 3.0, 3.0, "Tipo"), Pavimento("Piso 2", 6.0, 3.0, "Cobertura")])
    proj = Projeto(edificios=[ed])
    fund, *pisos = ed.pavimentos
    for i, (x, yp) in enumerate(((-3.5, 0.0), (0.0, 0.0), (4.0, 0.0), (7.5, 0.0), (-3.5, 3.5), (0.0, 3.5), (4.0, 3.5), (7.5, 3.5))):
        p = el.Pilar(f"P{i}", id=f"P{i}", x=x, y=yp, nasce_pavimento_id=fund.id, morre_pavimento_id=pisos[0].id)
        el.converter_pilar_antigo(ed, p)
        el.sincronizar_lances(ed, p)
        for lc in p.lances:
            lc.b = lc.h = 0.20
        ed.pilares.append(p)
    for k, piso in enumerate(pisos):
        piso.fck = fck[k]
        for a, b in ((-3.5, 0.0), (4.0, 7.5)):
            canto = [(a, 0.0), (b, 0.0), (b, 3.5), (a, 3.5)]
            piso.lajes.append(el.Laje(f"L{k}{a}", id=f"L{k}{a}", contorno=canto, espessura=0.12))
            piso.vigas += [el.Viga(f"V{k}{a}{i}", id=f"V{k}{a}{i}", b=0.20, h=0.50, pontos=[p, q])
                           for i, (p, q) in enumerate(zip(canto, canto[1:] + canto[:1]))]
    pisos[1].escadas.append(el.Escada("E1", id="E1", pontos=[(0.0, y), (4.0, y)], largura=1.20, espessura=0.12, espelho=3 / 17, piso=0.25,
                                      desnivel_inicio=3.0, desnivel_fim=0.0))
    mudar(pisos)
    proj.criterios.append(Criterio("portico_vi_escadas_faixa_da_borda", faixa, "edifício", ed.id))
    return tr.transferir_edificio(proj, ed, cg.carregar_portico(proj, ed, portico.gerar(proj, ed)), isolar=False).portico


@pytest.mark.parametrize("y", [2.0, 1.85, 1.9])
def test_borda_do_lance_sobre_a_linha_da_laje(y):
    """Com y = 2,0 a borda (y − 0,60 = 1,40 = 4 × 0,35) cai no nó da laje nas duas pontas e fica nele; com 1,85 é a outra (2,45); com 1,9 nenhuma cai.
    Em nenhum caso sobram dois nós no mesmo ponto."""
    s = _lance_entre_lajes(y, faixa=2)
    assert s.erros == [] and not [d for d in s.diagnosticos if d.codigo == "VI-ESCADA-FORA"]
    p = _xyz(s)
    da_escada = {n for m in (ep.MOTIVO, ep.MOTIVO_BORDA) for b in _barras(s, "E1", m) for n in (b.no_i, b.no_j)}
    outros = {n for b in s.barras if b.origem and b.origem[0].elemento_id != "E1" for n in (b.no_i, b.no_j)}
    for n in da_escada:
        assert not [k for k in outros - {n} if np.linalg.norm(p[k] - p[n]) < 1e-3]
    bordas = [t for t in (y - 0.6, y + 0.6) if abs(t / 0.35 - round(t / 0.35)) < 1e-6]
    assert len(bordas) == (0 if y == 1.9 else 1)
    for t in bordas:
        for x, z in ((0.0, 3.0), (4.0, 6.0)):
            assert [n for n in da_escada & outros if np.linalg.norm(p[n] - (x, t, z)) < 1e-3]
    peso = sum(-c.q[2] * np.linalg.norm(np.subtract(*(p[n] for n in (b.no_i, b.no_j)))) for b in _barras(s, "E1")
               for c in s.cargas if c.barra_id == b.id and c.caso == "PP")
    # como no BOT4: tg α = espelho/piso = (3/17)/0,25 (17 espelhos, 16 pisos); espessura média 0,12/cos α + espelho/2
    assert peso == pytest.approx(25 * 1.20 * 4.0 * (0.12 * math.hypot(1.0, 3 / 17 / 0.25) + 3 / 34), rel=1e-3)


def test_concreto_da_escada_e_o_da_planta_dela():
    """A escada é do Piso 2: C50, com o Piso 1 em C30, e o contrário."""
    for fck in ((30.0, 50.0), (50.0, 30.0)):
        s = _lance_entre_lajes(1.9, fck)
        mat = {m.id: m.fck for m in s.materiais}
        assert {mat[b.material_id] for b in _barras(s, "E1")} == {fck[1]}


def test_linha_que_entra_no_pilar_apoia_nele():
    """D-3874: P1 com 0,80 m em x (−0,40 a 0,40) por 0,20 em y (−0,10 a 0,10). A transversal do E1 em x = 0,35 acabava na borda, y = 0, dentro do
    pilar: acaba na face, y = 0,10, na cota 0,20 + 1,40 · 0,35 / 4 = 0,3225, e daí vai rígida a d/2 = 0,075 para dentro (d = 1,5 · 0,10 = 0,15, menor que
    a corda de 0,20). A ligação tem k_n = 4 · (0,35 · 0,15³ / 12) · (1 / 3,00) / 4, com um lance só (o P1 morre no Tipo), e torção 0,10 · 2,4 · k_n. A soma das
    reações não muda."""
    def largo(ed, tipo):
        for lc in next(p for p in ed.pilares if p.id == "P1").lances:
            lc.b = 0.80
    com, sem = (_transferir(1, largo, ("portico_vi_escadas_no_pilar", v)) for v in (1, 0))
    p = _xyz(com)
    face = [n for n, x in p.items() if np.linalg.norm(x - (0.35, 0.10, 0.3225)) < 1e-4]
    assert len(face) == 1
    ligadas = [b for b in com.barras if b.origem and b.origem[0].elemento_id == "E1" and b.origem[0].motivo == "vi_laje_pilar_p1"]
    assert len(ligadas) == 1
    meio = ligadas[0].no_i
    assert p[meio] == pytest.approx((0.35, 0.025, 0.3225), abs=1e-4)
    assert [b.tipo for b in com.barras if {b.no_i, b.no_j} == {face[0], meio}] == ["elo_rigido"]
    # a barra de 0,01 m junto da face, com a inércia ÷ 40 (D-1083)
    ponta = [b for b in _barras(com, "E1") if face[0] in (b.no_i, b.no_j) and abs(np.linalg.norm(p[b.no_i] - p[b.no_j]) - 0.01) < 1e-6]
    assert len(ponta) == 1 and dict(ponta[0].modificadores)["ELU_vertical"][:3] == pytest.approx((0.1, 0.3 / 40.0, (math.hypot(4.0, 1.4) / 4.0) ** 3))
    k_n = 4.0 * (0.35 * 0.15 ** 3 / 12.0) * (1.0 / 3.0) / 4.0
    secao = next(x for x in com.secoes if x.id == ligadas[0].secao_id)
    assert secao.j / (0.10 * 2.4 * k_n) == pytest.approx(1.04, abs=0.01)                       # × Eci do pilar / E da laje no pórtico (D-2628)
    assert not [b for b in sem.barras if b.origem and b.origem[0].motivo == "vi_laje_pilar_p1" and b.origem[0].elemento_id == "E1"]
    for caso in CASOS:
        assert _total(com, caso)[1] == pytest.approx(_total(sem, caso)[1], rel=1e-6)


def _secoes(s, viga):
    """{(largura da mesa, espessura) de cada barra da viga}; (0, 0) na retangular."""
    secoes = {x.id: dict(x.dimensoes) for x in s.secoes}
    return {(round(d.get("b_esq", 0.0) + d.get("b_dir", 0.0), 4), max(d.get("hf_esq", 0.0), d.get("hf_dir", 0.0)))
            for b in s.barras if b.origem and b.origem[0].elemento_id == viga and b.origem[0].motivo == "trecho_viga" for d in (secoes[b.secao_id],)}


def test_lance_que_chega_pela_ponta_e_mesa_da_viga():
    """D-3878: na V4 (0 a 3,00 em x = 0) o pé do E1 encosta de y = 0 a 1,20 e o topo do E2 de 1,30 a 2,50: 2,40 m, mais de metade. Vão único,
    a = 3,00 e aba de 0,10 · a = 0,30 (NBR 6118:2023, 14.6.2.2), com os 0,10 m do lance. Com o critério em 0, ou só com o E1 (1,20 m), fica retangular. A
    VE2, no nível auxiliar, também. Na flexão da viga a aba não conta."""
    com = _transferir()
    assert _secoes(com, "V4") == {(0.30, 0.10)}
    assert _secoes(com, "VE2") == {(0.0, 0.0)}
    assert all(dict(x.dimensoes)["b_esq_flexao"] == dict(x.dimensoes)["b_dir_flexao"] == 0.0 for x in com.secoes if x.forma == "T")
    assert _secoes(_transferir(1, lambda ed, tipo: None, ("portico_vi_mesa_do_lance", 0)), "V4") == {(0.0, 0.0)}


def test_viga_ao_longo_do_lance_nao_ganha_mesa():
    """D-3878: uma viga de (0; 0) a (4; 0), rente à lateral do E1, fica retangular, como a V3 do EST-OP-ESCADA."""
    def ao_longo(ed, tipo):
        tipo.vigas.append(el.Viga("V9", id="V9", b=0.20, h=0.50, pontos=[(0.0, 0.0), (4.0, 0.0)]))
        p = el.Pilar("P9", id="P9", x=4.0, y=0.0, nasce_pavimento_id=ed.pavimentos[0].id, morre_pavimento_id=ed.pavimentos[0].id)
        el.converter_pilar_antigo(ed, p)
        el.sincronizar_lances(ed, p)
        for lc in p.lances:
            lc.b = lc.h = 0.20
        ed.pilares.append(p)
    assert _secoes(_transferir(1, ao_longo), "V9") == {(0.0, 0.0)}


def test_faixa_da_borda_so_na_planta_com_nervurada_ou_trelicada():
    """D-3877: na planta só com maciças os lances não têm a faixa de 1/20 da malha na borda; com uma laje treliçada na planta, têm."""
    for tipo_da_laje, tem in (("Maciça", False), ("Treliçada", True)):
        s = _lance_entre_lajes(1.9, mudar=lambda pisos: setattr(pisos[1].lajes[0], "tipo", tipo_da_laje))
        assert bool(_barras(s, "E1", ep.MOTIVO_BORDA)) == tem


def _com_laje_do_outro_lado(tipo_da_laje="Maciça", fixa=0.0):
    """O U com uma laje LX de 0,15 m do outro lado da V4 (x de −3 a 0), com viga e pilares próprios na ponta."""
    def mudar(ed, tipo):
        tipo.lajes.append(el.Laje("LX", id="LX", contorno=[(-3.0, 0.0), (0.0, 0.0), (0.0, 3.0), (-3.0, 3.0)], espessura=0.15, tipo=tipo_da_laje))
        tipo.vigas.append(el.Viga("VX", id="VX", b=0.20, h=0.50, pontos=[(-3.0, 0.0), (-3.0, 3.0)]))
        for nome, y in (("PX", 0.0), ("PY", 3.0)):
            p = el.Pilar(nome, id=nome, x=-3.0, y=y, nasce_pavimento_id=ed.pavimentos[0].id, morre_pavimento_id=ed.pavimentos[0].id)
            el.converter_pilar_antigo(ed, p)
            el.sincronizar_lances(ed, p)
            for lc in p.lances:
                lc.b = lc.h = 0.20
            ed.pilares.append(p)
        if fixa:
            v4 = next(v for v in tipo.vigas if v.id == "V4")
            v4.mesa, v4.mesa_largura = "Fixa", fixa
    return mudar


@pytest.mark.parametrize("fixa, aba", ((0.0, 0.30), (0.80, 0.60)))
def test_o_lance_nao_muda_a_mesa_da_flexao(fixa, aba):
    """D-3878: V4 com a laje de 0,15 m de um lado e os lances de 0,10 m do outro. Na rigidez a espessura é a menor (0,10, D-1557) nos dois lados; na
    flexão fica a mesa só da laje: 0,10 · a = 0,30, ou 0,80 − 0,20 = 0,60 na mesa fixa, com 0,15 m, como sem o lance."""
    from estructo.vigas.processamento import mesas_da_viga

    def flexao(s):
        como_grelha = SimpleNamespace(secoes=s.secoes, barras=[replace(b, tipo="grelha_viga") for b in s.barras if b.tipo == "portico"])
        return {(round(m[2] + m[4], 4), max(m[3] * (m[2] > 0), m[5] * (m[4] > 0))) for m in mesas_da_viga(como_grelha, "V4")}
    com, sem = (_transferir(1, _com_laje_do_outro_lado(fixa=fixa), ("portico_vi_mesa_do_lance", k)) for k in (1, 0))
    assert _secoes(com, "V4") == {(0.60, 0.10)} and _secoes(sem, "V4") == {(aba, 0.15)}
    assert flexao(com) == flexao(sem) == {(aba, 0.15)}


def test_lances_sobrepostos_contam_uma_vez_na_viga():
    """D-3878: o E1 (1,20 m) e outro lance igual em planta, 0,70 m abaixo, cobrem 1,20 m dos 3,00 m da V4: menos de metade, sem mesa."""
    def dois_iguais(ed, tipo):
        tipo.escadas[1].pontos = [(4.0, 0.6), (0.0, 0.6)]
    assert _secoes(_transferir(1, dois_iguais), "V4") == {(0.0, 0.0)}


def test_sem_a_escada_no_portico_nao_ha_mesa_do_lance():
    assert _secoes(_transferir(0), "V4") == {(0.0, 0.0)}


@pytest.mark.parametrize("pe_direito", (0.0, 3.0))
def test_lance_da_planta_mais_baixa_apoia_no_pilar_com_o_lance_ficticio(pe_direito):
    """D-3874: lance lançado na Fundação, do nível dela ao Piso 1, encostado em P0 e P1 (0,80 × 0,30). A mola usa o lance fictício de 1,00 m da grelha na planta
    mais baixa (D-183), com ou sem pé-direito: k_n = 4 · (0,35 · d³ / 12) · (1 / 1,00) / 4, d = 1,5 · 0,12 = 0,18. Antes o pé-direito zero derrubava o pórtico."""
    ed = Edificio("F", "Residencial", modelo_estrutural="VI", pavimentos=[
        Pavimento("Fundação", 0.0, pe_direito, "Fundação"), Pavimento("Piso 1", 3.0, 3.0, "Tipo"), Pavimento("Piso 2", 6.0, 3.0, "Cobertura")])
    proj, (fund, _p1, topo) = Projeto(edificios=[ed]), ed.pavimentos
    for i, (x, y) in enumerate(((0.0, 0.0), (4.0, 0.0), (0.0, 4.0), (4.0, 4.0))):
        p = el.Pilar(f"P{i}", id=f"P{i}", x=x, y=y, nasce_pavimento_id=fund.id, morre_pavimento_id=topo.id)
        el.sincronizar_lances(ed, p)
        for lc in p.lances:
            lc.b, lc.h = 0.80, 0.30
        ed.pilares.append(p)
    for q in ed.pavimentos:
        for n, (a, b) in {"VA": ((0, 0), (0, 4)), "VB": ((4, 0), (4, 4)), "VC": ((0, 0), (4, 0)), "VD": ((0, 4), (4, 4))}.items():
            q.vigas.append(el.Viga(n, id=n + q.nome, b=0.20, h=0.50, pontos=[a, b]))
    fund.escadas.append(el.Escada("E1", id="E1", pontos=[(0.0, 0.75), (4.0, 0.75)], largura=1.20, espessura=0.12, espelho=3 / 17, piso=0.25,
                                  desnivel_inicio=0.0, desnivel_fim=-3.0))
    s = tr.transferir_edificio(proj, ed, cg.carregar_portico(proj, ed, portico.gerar(proj, ed)), isolar=False).portico
    assert _barras(s, "E1")
    secoes = {x.id: x for x in s.secoes}
    molas = [secoes[b.secao_id].j for b in s.barras if b.origem and b.origem[0].elemento_id == "E1" and b.origem[0].motivo == "vi_laje_pilar_p1"]
    k_n = 4.0 * (0.35 * 0.18 ** 3 / 12.0) * 1.0 / 4.0
    assert molas and all(j / (0.10 * 2.4 * k_n) == pytest.approx(1.04, abs=0.01) for j in molas)       # × Eci do pilar / E da laje no pórtico (D-2628)


def test_viga_de_mesa_maxima_so_com_o_lance():
    """D-3878 e D-3950: a mesa «Máxima» sem o limite da laje é a calculada, 0,10 · a = 0,10 · 3,00 = 0,30, também no lado do lance."""
    def maxima(ed, tipo):
        next(v for v in tipo.vigas if v.id == "V4").mesa = "Máxima"
    assert _secoes(_transferir(1, maxima), "V4") == {(0.30, 0.10)}
