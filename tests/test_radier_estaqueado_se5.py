"""SE.5: radier estaqueado (`fundacoes.radier_estacas`).

Oráculos: radier rígido sobre molas (Winkler) com estacas, resolvido à mão como corpo rígido, w = w0 + θ·x: ΣP = N e ΣP·x = 0 com P_i = k_i·w_i
e o solo com kv·A e kv·L³B/12; matriz do braço rígido termo a termo; perímetro da punção π(D + 4d) da 19.5.2.2 para estaca circular."""
from __future__ import annotations

import math
from types import SimpleNamespace

import numpy as np
import pytest

from estructo.analitico.grelha import MOTIVO_BASE_ELASTICA
from estructo.aplicacoes import pilares_do_modelo as pm
from estructo.fundacoes import radier as ra
from estructo.fundacoes import radier_estacas as re
from estructo.fundacoes import radier_resultados as rr
from estructo.fundacoes.interacao import padrao, profundas
from estructo.modelo import arquivo, comandos
from estructo.modelo import elementos as el
from estructo.modelo.sondagens import CamadaSolo, Sondagem
from tests.test_radier_se4 import _edificio

KV, KE = 4000.0, 60000.0
CONTORNO = [(-3.0, -2.5), (3.0, -2.5), (3.0, 2.5), (-3.0, 2.5)]
PILARES = [(-1.0, -1.0), (1.0, -1.0), (-1.0, 1.0), (1.0, 1.0)]
VIGAS = [[PILARES[0], PILARES[1]], [PILARES[2], PILARES[3]], [PILARES[0], PILARES[2]], [PILARES[1], PILARES[3]]]


def _projeto(estacas, h: float = 0.60, modelo: str = "VI", kv: float = KV):
    proj, ed = _edificio(modelo, CONTORNO, PILARES, VIGAS, h, kv)
    ed.pavimentos[0].lajes[0].estacas = [el.EstacaRadier(f"E{i + 1}", x=x, y=y, **{"mola_vertical": KE, "carga_admissivel": 400.0, **kw})
                                         for i, (x, y, kw) in enumerate(estacas)]
    return proj, ed


def _lido(proj, ed):
    """(solo, estacas, snapshot) sem o dimensionamento: o radier rígido do oráculo é espesso demais para armar."""
    snap, resultados, combs = pm.portico_resolvido(proj, ed, "radier")[:3]
    proc = SimpleNamespace(snapshot=snap, resultados=resultados, combinacoes=combs)
    pav = ed.pavimentos[0]
    laje = pav.lajes[0]
    molas = re.do_radier(proj, ed, pav, laje, pav.cota, re.cargas_usadas(snap))
    return ra.ler_solo(proc, laje, KV, estacas=molas), re.ler(proc, laje, molas), snap


def test_radier_rigido_com_estacas_de_um_lado():
    """Radier 6 × 5 × 3 m (rígido), duas estacas em x = −2,17 e uma em x = 1,33, todas fora dos nós da malha. À mão:
    w0·(kv·A + ΣK) + θ·ΣK·x = N; w0·ΣK·x + θ·(kv·B·L³/12 + ΣK·x²) = 0 (carga centrada)."""
    xs, ys = (-2.17, -2.17, 1.33), (-1.57, 1.57, 0.0)
    solo, estacas, _snap = _lido(*_projeto([(x, y, {}) for x, y in zip(xs, ys)], h=3.0))
    a, i = 30.0, 5.0 * 6.0 ** 3 / 12.0
    m = np.array([[KV * a + 3 * KE, KE * sum(xs)], [KE * sum(xs), KV * i + KE * sum(x * x for x in xs)]])
    w0, giro = np.linalg.solve(m, [1.0, 0.0])
    no_solo = solo.media["CAR1"] * solo.area
    total = no_solo + sum(e.cargas["CAR1"] for e in estacas)
    assert solo.area == pytest.approx(a, rel=0.02)
    # 25 kN/m³: radier, 4 pilares 40 × 40 × 3 m e 8 m de vigas 20 × 50, entre a medida de face a face e a de eixo a eixo
    assert 25.0 * (90.0 + 1.92 + 0.10 * 6.4) * 0.999 <= total <= 25.0 * (90.0 + 1.92 + 0.10 * 8.0) * 1.001
    for e, x in zip(estacas, xs):
        assert e.cargas["CAR1"] / total == pytest.approx(KE * (w0 + giro * x), rel=0.02)
        assert e.cargas["CAR1"] == pytest.approx(KE * e.recalques["CAR1"], rel=1e-6)
    assert re.parcela_das_estacas(estacas, solo)["CAR1"] == pytest.approx(1.0 - no_solo / total)
    assert no_solo / total == pytest.approx(KV * a * w0, rel=0.02)


def test_rigidez_no_no_com_braco():
    """Molas kv = 1000 e kh = 100 na cabeça, 0,30 e 0,20 m ao lado do nó e 0,25 m abaixo. u = U + θ × d, termo a termo."""
    e = re.EstacaMola("a", "E1", 0.30, 0.20, 0.4, 0.0, 0.25, False, 1000.0, 100.0)
    k = e.rigidez((0.0, 0.0, 5.0))
    assert (k[2, 2], k[2, 3], k[2, 4]) == pytest.approx((1000.0, 200.0, -300.0))
    assert k[0, 0] == k[1, 1] == pytest.approx(100.0)
    assert k[3, 3] == pytest.approx(1000.0 * 0.04 + 100.0 * 0.0625) and k[4, 4] == pytest.approx(1000.0 * 0.09 + 100.0 * 0.0625)
    assert k[0, 4] == pytest.approx(-25.0) and k[1, 3] == pytest.approx(25.0)
    assert k[5, 5] == pytest.approx(100.0 * 0.13)
    # recalque de 10 mm e 1 mm em x
    f = e.na_cabeca((0.0, 0.0, 5.0), (0.001, 0.0, -0.010, 0.0, 0.0, 0.0))
    assert (f[4], f[0]) == pytest.approx((10.0, 0.1))


@pytest.fixture(scope="module", params=["IV", "VI"])
def estaqueado(request):
    proj, ed = _projeto([(x, y, {}) for x in (-2.4, 0.0, 2.4) for y in (-1.9, 1.9)], modelo=request.param)
    ed.pavimentos[0].lajes[0].base_elastica_tensao_admissivel = 0.0
    return ra.do_edificio(proj, ed)[0]


def test_equilibrio_e_simetria_nos_dois_modelos(estaqueado):
    r = estaqueado
    peso = 25.0 * (30.0 * 0.60 + 1.92)
    for c, parte in r.parcela_estacas.items():
        nas = sum(e.cargas[c] for e in r.estacas)
        total = nas + r.solo.media[c] * r.solo.area
        assert parte == pytest.approx(nas / total)
    car = sum(e.cargas["CAR1"] for e in r.estacas) + r.solo.media["CAR1"] * r.solo.area
    assert (peso + 25.0 * 0.64) * 0.999 <= car <= (peso + 25.0 * 0.80) * 1.001
    p = [e.cargas["CAR1"] for e in r.estacas]
    assert p[0] == pytest.approx(p[5], rel=1e-3) and p[1] == pytest.approx(p[4], rel=1e-3) and p[2] == pytest.approx(p[3], rel=1e-3)
    assert r.estacas[0].taxa == pytest.approx(max(r.estacas[0].cargas.values()) / 400.0)
    # a área do solo não ganha a mola da estaca
    assert 0.97 * 30.0 <= r.solo.area <= 30.0 + 1e-6


def test_puncao_da_estaca_como_circular(estaqueado):
    """A estaca do meio de um lado, a 60 cm do bordo: sem o corte do bordo, u = π(D + 4d); com ele, menor. F = 1,4 × a carga da permanente."""
    e = estaqueado.estacas[2]
    c1, d = e.puncao.resultado.c1, e.puncao.entrada.laje.d
    assert max(n for _c, n, _mx, _my in e.elu) == pytest.approx(1.4 * e.cargas["CAR1"], rel=1e-6)
    assert c1.u < math.pi * (40.0 + 4.0 * d)
    lado = re.lado_equivalente(0.40) * 100.0
    assert 4.0 * lado + 4.0 * math.pi * d == pytest.approx(math.pi * (40.0 + 4.0 * d))
    # h = 60 cm, menos o embutimento de 5 cm, o cobrimento e as barras de cima
    assert d < 55.0 - 100.0 * estaqueado.cobrimento
    assert e.puncao.ok


def test_memoria_e_verificacoes(estaqueado):
    nomes = [v.nome for v in rr.verificacoes(estaqueado)]
    # SE.5b: só a estaca mais solicitada à punção vai à lista; a tabela das estacas traz a razão de todas
    pior = max(estaqueado.estacas, key=lambda e: rr.verificacao_da_puncao(e.puncao).razao).nome
    assert "Carga na estaca" in nomes and [n for n in nomes if n.startswith("Punção estaca")] == [f"Punção estaca {pior}"]
    [secao] = [s for s in rr.memoria(estaqueado).secoes if s.titulo.startswith("Estacas")]
    assert len(secao.blocos[-1].linhas) == 6


def test_no_proprio_da_estaca_e_solo_que_prende():
    """Medido no EST-RADIER-EST e no EST-RADIER-EST-H (24/12/2026, D-2819): nó na posição da estaca, com quatro barras RIGID aos cruzamentos em volta;
    o solo fica com as molas dele e prende X e Y com ou sem mola horizontal nas estacas; a estaca com mola horizontal não é presa."""
    for kh in (0.0, 3000.0):
        solo, estacas, snap = _lido(*_projeto([(-2.4, -1.9, {"mola_horizontal": kh}), (2.4, 1.9, {"mola_horizontal": kh})]))
        do_solo = {v.no: v for v in snap.vinculos if any(o.motivo == MOTIVO_BASE_ELASTICA for o in v.origem)}
        assert {v.restricoes for v in do_solo.values()} == {(True, True, False, False, False, False)}
        nas_estacas = [v for v in snap.vinculos if re.tem_estaca(v)]
        assert len(nas_estacas) == 2 and all(v.no not in do_solo for v in nas_estacas)
        assert {v.restricoes[0] for v in nas_estacas} == {kh == 0.0}
        assert [dict(v.molas)["UZ"] for v in nas_estacas] == pytest.approx([KE, KE])
        assert sum(dict(v.molas).get("UX", 0.0) for v in nas_estacas) == pytest.approx(2.0 * kh)
        assert sorted((e.no[0], e.no[1]) for e in estacas) == [(-2.4, -1.9), (2.4, 1.9)]
        for v in nas_estacas:
            elos = [b for b in snap.barras if v.no in (b.no_i, b.no_j)]
            assert len(elos) == 4 and {b.material_id for b in elos} == {"C30_RIGID"}
            assert all((b.no_j if b.no_i == v.no else b.no_i) in do_solo for b in elos)
        assert solo.area <= 30.0 + 1e-6


def test_cruzamentos_da_estaca():
    """Malha de 0,35 m com nós em x, y = 0; 0,35; 0,70: os quatro mais perto; no nó, só ele; longe da malha, o mais perto."""
    nos = [(f"{i}{j}", (0.35 * i, 0.35 * j, 0.0)) for i in range(3) for j in range(3)]
    assert set(re.cruzamentos_da_estaca(0.10, 0.50, nos, 0.35)) == {"01", "11", "02", "12"}
    assert set(re.cruzamentos_da_estaca(0.45, 0.35, nos, 0.35)) == {"11", "21", "10", "12"}          # na linha: como a E5 do EST-RADIER-EST
    assert re.cruzamentos_da_estaca(0.351, 0.351, nos, 0.35) == ["11"]
    assert re.cruzamentos_da_estaca(1.60, 0.70, nos, 0.35) == ["22"]


def test_estaca_a_milimetros_do_cruzamento():
    """Achado da revisão: a barra RIGID de 6 mm virava falso mecanismo. Até 2 cm a estaca fica no cruzamento, com a excentricidade."""
    proj, ed = _projeto([(0.706, 0.0, {"mola_horizontal": 3000.0})])
    ed.pavimentos[0].lajes[0].base_elastica_horizontal = (500.0, 500.0)
    _solo, [e], snap = _lido(proj, ed)
    assert not [b for b in snap.barras if b.origem and b.origem[0].motivo == re.MOTIVO_LIGACAO] and e.cargas["CAR1"] > 0.0


def test_equilibrio_horizontal_nas_estacas():
    """100 kN em x no topo do P1, com kx e ky do solo desprezíveis (0,001 kN/m por nó, o que solta o solo no plano): as estacas somam 100 kN; o
    binário de tombamento não muda a soma vertical, zero."""
    from dataclasses import replace

    from estructo.analitico import contrato as ct
    from estructo.analitico.solver.snapshot import resolver_snapshot
    proj, ed = _projeto([(x, y, {"mola_horizontal": 3000.0}) for x in (-2.4, 2.4) for y in (-1.9, 1.9)])
    ed.pavimentos[0].lajes[0].base_elastica_horizontal = (0.001, 0.001)
    _solo, estacas, snap = _lido(proj, ed)
    topo = max(snap.nos, key=lambda n: (n.z, -n.x, -n.y))
    caso = snap.casos[0].id
    empurrado = ct.com_hash(replace(snap, cargas=(), cargas_concentradas=(), engastamentos=(), cargas_nodais=(
        ct.CargaNodal("H", caso, topo.id, (100.0, 0.0, 0.0), (0.0, 0.0, 0.0), ()),)))
    d = resolver_snapshot(empurrado, caso).deslocamentos
    no_da = {i: v.no for v in snap.vinculos for i in re.ids_no_vinculo(v, ed.pavimentos[0].lajes[0].id)}
    f = sum(e.mola.na_cabeca(e.no, d[no_da[e.mola.id]]) for e in estacas)
    assert f[0] == pytest.approx(100.0, rel=1e-4)
    assert f[2] == pytest.approx(0.0, abs=1e-3)


def _com_sondagem(posicoes, **kw):
    proj, ed = _projeto([(x, y, {"mola_vertical": 0.0, "carga_admissivel": 0.0, "comprimento": 10.0, **kw}) for x, y in posicoes])
    s = Sondagem("SP1", x=0.0, y=0.0, camadas=[CamadaSolo(0.0, 20.0, tipo="Areia siltosa")], nspt=[[float(z), 8 + z] for z in range(1, 21)])
    ed.pavimentos[0].sondagens = [s]
    return proj, ed


def test_estaca_sozinha_pela_sondagem_e_a_da_interacao():
    """Uma estaca: a mola é a da SE.1 com a carga admissível do solo (comparada com o TQS na SE.9), e o grupo só amolece."""
    proj, ed = _com_sondagem([(0.0, 0.0)])
    pav = ed.pavimentos[0]
    [e] = re.do_radier(proj, ed, pav, pav.lajes[0], pav.cota)
    from estructo.fundacoes.interacao import capacidade, perfis
    [furo] = perfis.do_edificio(ed)
    topo = furo.cota_boca - (pav.cota - 0.60 + 0.05)
    par = padrao.parametros(0.40)
    tipo = _tipo(proj, ed)
    c = capacidade.estaca(furo, tipo, 0.40, topo, 10.0, par=par)
    [g] = profundas.estacas_do_grupo(furo, tipo, 0.40, topo, 10.0, [(0.0, 0.0)], c.solo, par=par)
    assert e.admissivel == pytest.approx(c.admissivel)
    assert e.kv == pytest.approx(profundas.rigidez_axial(g.fuste), rel=1e-6)
    assert e.kv == pytest.approx(g.carga / g.recalque, rel=1e-6)
    proj, ed = _com_sondagem([(0.0, 0.0), (1.2, 0.0), (-1.2, 0.0)])
    pav = ed.pavimentos[0]
    tres = re.do_radier(proj, ed, pav, pav.lajes[0], pav.cota)
    assert tres[0].kv < tres[1].kv == pytest.approx(tres[2].kv) and tres[1].kv < e.kv


def _tipo(proj, ed):
    from estructo.criterios import valor_efetivo
    from estructo.fundacoes.estacas import detalhe as de
    return de.TIPO_DO_NOME[str(valor_efetivo("estacas_tipo", proj.criterios, ed.norma, edificio=ed.id).valor)]


def test_sem_sondagem_e_sem_mola_diz_o_que_falta():
    proj, ed = _projeto([(0.0, 0.0, {"mola_vertical": 0.0})])
    pav = ed.pavimentos[0]
    with pytest.raises(ValueError, match="lance a sondagem ou informe a mola vertical"):
        re.do_radier(proj, ed, pav, pav.lajes[0], pav.cota)


def test_estacas_no_arquivo_e_nos_comandos(tmp_path):
    proj, ed = _projeto([(1.0, 2.0, {})])
    destino = tmp_path / ("r" + arquivo.EXTENSAO)
    arquivo.salvar(proj, destino)
    laje = arquivo.abrir(destino).edificios[0].pavimentos[0].lajes[0]
    assert laje.estacas == ed.pavimentos[0].lajes[0].estacas
    antes = ed.pavimentos[0].lajes[0]
    comandos._transladar(antes, 10.0, -1.0)
    assert (antes.estacas[0].x, antes.estacas[0].y) == (11.0, 1.0)
    comandos._espelhar_objeto(antes, (0.0, 0.0), (0.0, 1.0))
    assert (antes.estacas[0].x, antes.estacas[0].y) == pytest.approx((-11.0, 1.0))


def test_estaca_fora_do_radier_ou_sobreposta_e_erro():
    _proj, ed = _projeto([(2.9, 0.0, {}), (0.0, 0.0, {}), (0.3, 0.0, {}), (-2.0, 0.0, {})])
    laje = ed.pavimentos[0].lajes[0]
    textos = [p.mensagem for p in el.problemas_das_estacas(laje, "x", "R1")]
    assert len(textos) == 2 and "E1: a estaca sai do contorno" in textos[0] and "E3: sobreposta" in textos[1]
    laje.base_elastica_kv = 0.0
    assert "base elástica" in el.problemas_das_estacas(laje, "x", "R1")[-1].mensagem


def _puncao_com(proj, ed, r, elu, x=-2.4, y=0.0):
    """A punção de uma estaca em (x; y) com as ações `elu` impostas, no radier `r`: (EstacaResultado, o que não foi verificado)."""
    from dataclasses import replace

    from estructo.lajes import processamento as lp
    pav = ed.pavimentos[0]
    mola = re.EstacaMola("a", "E1", x, y, 0.40, 0.0, 0.25, True, KE, 0.0)
    e = re.EstacaResultado(mola, (x, y, 0.0), {"CAR1": 1.0}, {"CAR1": 0.0}, {"CAR1": 0.0}, elu)
    par = replace(lp.parametros(proj, ed, pav), bitolas=ra.BITOLAS, cobrimento=r.cobrimento)
    return e, ra._puncao_das_estacas(proj, ed, pav, pav.lajes[0], [e], [], r.malhas, r.reforcos, par)


@pytest.fixture(scope="module")
def armado():
    proj, ed = _projeto([(x, y, {}) for x in (-2.4, 2.4) for y in (-1.9, 1.9)])
    return proj, ed, ra.do_edificio(proj, ed)[0]


def test_momento_da_estaca_engastada_no_plano_certo(armado):
    """80 kN·m no plano xz e 500 kN: a excentricidade é em x, 16 cm, para o bordo esquerdo, a 40 cm da face da estaca. No plano yz ela corre ao
    longo do bordo, no lado comprido do contorno aberto, e a tensão é menor."""
    proj, ed, r = armado
    ex, _f = _puncao_com(proj, ed, r, [("ELU1", 500.0, 80.0, 0.0)])
    ey, _f = _puncao_com(proj, ed, r, [("ELU1", 500.0, 0.0, 80.0)])
    assert {(round(abs(s.m_dir_x), 6), round(abs(s.m_dir_y), 6)) for s in ex.puncao.esforcos} == {(80.0, 0.0)}
    assert {(round(abs(s.m_dir_x), 6), round(abs(s.m_dir_y), 6)) for s in ey.puncao.esforcos} == {(0.0, 80.0)}
    assert ex.puncao.resultado.c1.tau_sd > 1.03 * ey.puncao.resultado.c1.tau_sd


def test_tracao_em_uma_combinacao_fica_registrada(armado):
    """Comprimida numa combinação e tracionada em outra: a punção sai pela primeira, e o arrancamento fica entre o que não foi verificado."""
    proj, ed, r = armado
    e, faltam = _puncao_com(proj, ed, r, [("ELU1", 500.0, 0.0, 0.0), ("ELU2", -50.0, 0.0, 0.0)])
    assert e.puncao is not None and faltam == ["E1: estaca tracionada em combinação de ELU: arrancamento não verificado"]
    assert _puncao_com(proj, ed, r, [("ELU1", 500.0, 0.0, 0.0)])[1] == []


def test_uma_estaca_so_nao_solta_o_radier_em_planta():
    """Uma mola horizontal só não segura o giro em planta: o solo continua prendendo X e Y, e o pórtico resolve."""
    _solo, estacas, snap = _lido(*_projeto([(0.3, 0.2, {"mola_horizontal": 3000.0})]))
    solo = [v for v in snap.vinculos if any(o.motivo == MOTIVO_BASE_ELASTICA for o in v.origem)]
    assert {v.restricoes[:2] for v in solo} == {(True, True)}
    assert estacas[0].cargas["CAR1"] > 0.0


def test_estacas_nas_excecoes_e_na_copia_de_propriedades():
    """A exceção de uma ocorrência, com as estacas em dicionários (lida do arquivo), anda e gira com a laje; copiar propriedades não leva estacas."""
    _proj, ed = _projeto([(1.0, 2.0, {})])
    laje = ed.pavimentos[0].lajes[0]
    laje.excecoes = {"p:1": {"estacas": [{"nome": "E9", "x": 1.0, "y": 0.5}], "espessura": 0.7}}
    comandos._excecoes_junto(laje, lambda o: comandos._transladar(o, 10.0, -1.0))
    [e] = laje.excecoes["p:1"]["estacas"]
    assert (e.nome, e.x, e.y) == ("E9", 11.0, -0.5) and laje.excecoes["p:1"]["espessura"] == 0.7
    comandos._excecoes_junto(laje, lambda o: comandos._girar_objeto(o, (0.0, 0.0), math.pi / 2.0))
    assert (laje.excecoes["p:1"]["estacas"][0].x, laje.excecoes["p:1"]["estacas"][0].y) == pytest.approx((0.5, 11.0))
    assert "estacas" in comandos.FORA_DA_COPIA["Laje"]


def test_recalque_das_vizinhas_sem_a_curva_inteira():
    """O recalque direto nas distâncias do radier e o da curva em log: as mesmas molas."""
    from estructo.fundacoes.interacao import fonte
    proj, ed = _com_sondagem([(-2.0, 0.0), (0.0, 0.0), (2.0, 0.0), (0.0, 1.8)])
    pav = ed.pavimentos[0]
    diretas = re.do_radier(proj, ed, pav, pav.lajes[0], pav.cota)
    re._MEMORIA.clear()
    mp = pytest.MonkeyPatch()
    with mp.context() as m:
        m.setattr(re, "DISTANCIAS", fonte.DISTANCIAS[:0])          # nada é calculado antes: vale a curva
        curva = re.do_radier(proj, ed, pav, pav.lajes[0], pav.cota)
    re._MEMORIA.clear()
    assert [e.kv for e in diretas] == pytest.approx([e.kv for e in curva], rel=1e-5)
