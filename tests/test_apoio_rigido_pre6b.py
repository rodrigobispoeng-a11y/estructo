"""PRE.6b (24/12/2026, ADR-0022, D-2837 a D-2839): a peça pré-moldada assenta fora do eixo do apoio.

Oráculos à mão. Pilares 40 × 40 em x = 0 e 8 m, viga 20 × 60 e consolos de 40 cm: a peça assenta a 0,6667 · 0,40 = 0,2667 m da face,
0,4667 m do eixo. Com as pontas articuladas, cada pilar recebe a reação R e o momento R · 0,4667, e o vão é 8 − 2 · 0,4667 = 7,0667 m.
A viga pesa de eixo a eixo: R = w · 8 / 2, e o trecho até o eixo desce no ponto de apoio, sem momento no vão (D-2838).
Na aba do T invertido de 60 × 60 com alma de 20, a aba tem 20 cm: a peça assenta a 0,10 + 0,6667 · 0,20 = 0,2333 m do eixo dele, e a
reação R no meio do vão torce o T com R · 0,2333, metade para cada pilar.
"""
import copy
import math

import pytest

from estructo.analitico import cargas, grelha, portico as pt, transferencia
from estructo.analitico.solver import snapshot as ss
from estructo.modelo import Criterio
from estructo.modelo import elementos as el
from estructo.modelo import ligacoes_pre_moldadas as lig
from estructo.vigas import diagramas as dg
from tests.test_apoio_viga_pre5b import com_consolos
from tests.test_apoio_viga_pre5c import T_INV, planta
from tests.test_consolo_global_p12e1c2 import pre_moldado_continuo

E = 0.6667 * 0.40 + 0.20
ABA = 0.6667 * 0.20 + 0.10


def _criterio(p, e, chave, valor):
    p.criterios[:] = [c for c in p.criterios if c.chave != chave] + [Criterio(chave, valor, "edifício", e.id)]


def _lig(p, e, viga):
    return lig.ligacoes(e, e.pavimentos[1].id, 1, p.criterios)[viga.id]


def _apoios(p, e, viga):
    return [(a["lado"], None if a[lig.APOIO] is None else round(a[lig.APOIO], 4)) for a in _lig(p, e, viga)]


def _snaps(p, e):
    g = grelha.carregada(p, e, e.pavimentos[1].id, 1)
    s = cargas.carregar_portico(p, e, pt.gerar(p, e))
    assert not list(g.erros) and not list(s.erros)
    return s, g


def _barras(s, viga):
    return sorted((b for b in s.barras if b.origem and b.origem[0].elemento_id == viga.id and b.origem[0].papel == "barra"
                   and b.origem[0].ocorrencia == 1), key=lambda b: b.origem[0].intervalo)


def _rigidas(g, viga):
    return [b for b in g.barras if b.origem and b.origem[0].motivo == pt.MOTIVO_APOIO_DA_PECA and b.origem[0].elemento_id == viga.id]


def _peso(s, viga):
    ids = {b.id for b in _barras(s, viga)}
    geo = cargas._Geometria(s)
    return sum(-c.q[2] * geo.trecho(c.barra_id)[2] for c in s.cargas if c.caso == "PP" and c.barra_id in ids) \
        - sum(c.forca[2] for c in s.cargas_concentradas if c.caso == "PP" and c.barra_id in ids)


W = 0.20 * 0.60 * 25.0          # kN/m, da viga


# --- onde a peça assenta --------------------------------------------------------------------------------------------
def test_no_consolo_a_fracao_do_comprimento():
    p, e, v = com_consolos()
    assert _apoios(p, e, v) == [("inicio", 0.4667), ("fim", 7.5333)]
    _criterio(p, e, "pre_moldados_ponto_de_apoio", 0.5)
    assert _apoios(p, e, v) == [("inicio", 0.4), ("fim", 7.6)]


def test_sem_consolo_fica_no_eixo_como_antes():
    p, e, v = com_consolos()
    e.pavimentos[1].consolos.clear()
    assert _apoios(p, e, v) == [("inicio", None), ("fim", None)]


def test_na_aba_a_partir_da_alma():
    p, e, v = planta(**T_INV)
    assert _apoios(p, e, v) == [("inicio", 0.2333), ("fim", 5.7667)]
    ids = {x.nome: x.id for x in e.pavimentos[1].vigas}
    assert lig.vigas_torcidas({v.id: _lig(p, e, v)}) == {ids["V1"], ids["V3"]}


def test_no_topo_o_meio_da_area_em_que_encosta():
    """Pilar do meio de 7,80 a 8,20 com duas peças e folga de 2 cm: uma encosta de 7,80 a 7,99 e a outra de 8,01 a 8,20. Nas pontas
    da viga, a peça cobre o topo inteiro: o apoio é o eixo."""
    from tests.test_peca_pre_moldada_pre4 import portico
    p, e = portico(pontos=((0.0, 0.0), (8.0, 0.0), (16.0, 0.0)))
    for q in e.pilares:
        q.desnivel_topo = 0.61
    assert _apoios(p, e, e.pavimentos[1].vigas[0]) == [("inicio", 0.0), ("fim", 7.895), ("inicio", 8.105), ("fim", 16.0)]


# --- a excentricidade no pilar --------------------------------------------------------------------------------------
def test_pilar_recebe_a_reacao_vezes_a_distancia():
    p, e, v = com_consolos()
    s, g = _snaps(p, e)
    r = ss.resolver_snapshot(s, "PP")
    b, = _barras(s, v)
    vao = 8 - 2 * E
    peso = W * 8.0
    assert _peso(s, v) == pytest.approx(peso, rel=1e-6) and _peso(g, v) == pytest.approx(peso, rel=1e-6)
    f = r.esforcos[b.id]
    assert abs(f[2]) == pytest.approx(peso / 2, rel=1e-6) and abs(f[4]) < 1e-6
    # no nó do pilar: a soma dos momentos dos lances que chegam a ele
    m = 0.0
    for x in s.barras:
        if x.origem[0].elemento_id == e.pilares[0].id and b.no_i in (x.no_i, x.no_j):
            eixos, fs = r.eixos[x.id], r.esforcos[x.id]
            k = 3 if x.no_i == b.no_i else 9
            m += sum(fs[k + n] * eixos[n][1] for n in range(3))
    assert abs(m) == pytest.approx(peso / 2 * E, rel=1e-4)
    # grelha: o mesmo momento na barra rígida, no eixo do pilar, e a peça biapoiada entre os pontos de apoio
    r = ss.resolver_snapshot(g, "PP")
    rigidas = _rigidas(g, v)
    assert len(rigidas) == 2
    for x in rigidas:
        fs = r.esforcos[x.id]
        assert abs(fs[2]) == pytest.approx(_peso(g, v) / 2, rel=1e-4)
        assert sorted((abs(fs[4]), abs(fs[10]))) == [pytest.approx(0.0, abs=1e-6), pytest.approx(_peso(g, v) / 2 * E, rel=1e-4)]
    maior = max(abs(r.esforcos[x.id][k]) for x in _barras(g, v) for k in (4, 10))
    assert maior == pytest.approx(W * vao ** 2 / 8, rel=0.01)


def test_apoio_do_meio_com_vaos_desiguais():
    """Vãos de 4 e 8 m: o pilar do meio recebe a diferença, (R2 − R1) · e."""
    p, e = pre_moldado_continuo((0.0, 4.0, 12.0), 12.0, ((0, 0), (1, 180), (1, 0), (2, 180)))
    v = e.pavimentos[1].vigas[0]
    s, g = _snaps(p, e)
    for snap in (s, g):
        r = ss.resolver_snapshot(snap, "PP")
        if snap is g:
            fs = {(round(b.origem[0].sentido), k): r.esforcos[b.id] for k, b in enumerate(_rigidas(g, v))}
            assert len(fs) == 4 and all(min(abs(f[4]), abs(f[10])) < 1e-6 for f in fs.values())
        else:
            assert all(abs(r.esforcos[b.id][k]) < 1e-6 for b in _barras(s, v) for k in (4, 10))
            a, c = _barras(s, v)
            m = 0.0
            for x in s.barras:
                if x.origem[0].elemento_id == e.pilares[1].id and a.no_j in (x.no_i, x.no_j):
                    k = 3 if x.no_i == a.no_j else 9
                    m += sum(r.esforcos[x.id][k + n] * r.eixos[x.id][n][1] for n in range(3))
            assert abs(m) == pytest.approx(W * (8.0 - 4.0) / 2 * E, rel=1e-4)


def test_engaste_da_ligacao_na_barra_rigida():
    """Fator f na grelha: M = f · M elástico no ponto de apoio, e nada no peso próprio (PRE.6a)."""
    p, e, v = com_consolos()
    v.capa_ligacao = el.SOLIDARIZADA
    _criterio(p, e, "pre_moldados_engaste_vigas", 0.7)
    _criterio(p, e, "pre_moldados_solidarizada_no_consolo", True)              # o vão até o pilar é da PRE.6j
    _s, g = _snaps(p, e)
    a, b = _rigidas(g, v)
    assert (a.rotula_caso_j, a.momento_imposto_j, a.rotula_caso_i) == (True, (0.7,), False)
    assert (b.rotula_caso_i, b.momento_imposto_i, b.rotula_caso_j) == (True, (0.7,), False)
    assert not any(x.rotula_caso_i or x.rotula_caso_j for x in _barras(g, v))


@pytest.mark.parametrize("elastico", (0.0, 1.0))
def test_vale_com_e_sem_os_elos_elasticos(elastico):
    p, e, v = com_consolos()
    _criterio(p, e, "grelha_elo_elastico_tqs", elastico)
    _s, g = _snaps(p, e)
    r = ss.resolver_snapshot(g, "PP")
    assert abs(r.esforcos[_rigidas(g, v)[0].id][2]) == pytest.approx(_peso(g, v) / 2, rel=1e-4)


def _com_pilares_na_v3():
    """A V1 e a V3 em T invertido, cada uma em dois pilares, com a V2 nas abas no meio delas."""
    p, e, v = planta(**T_INV)
    for q in list(e.pilares):
        novo = copy.deepcopy(q)
        novo.id, novo.nome, novo.x, novo.y = f"{q.id}-6", f"{q.nome}B", q.x, q.y + 6.0
        e.pilares.append(novo)
    return p, e, v


# --- torção na viga de apoio ----------------------------------------------------------------------------------------
def test_a_aba_torce_a_viga_de_apoio():
    """R da V2 = metade do peso dela; T em cada metade da V1 = R · 0,2333 / 2 e a flecha do giro, T · 4/(G · 0,15 · J) · 0,2333."""
    p, e, v = _com_pilares_na_v3()
    v1 = e.pavimentos[1].vigas[0]
    for snap in _snaps(p, e):
        r = ss.resolver_snapshot(snap, "PP")
        reacao = _peso(snap, v) / 2
        assert _peso(snap, v) == pytest.approx(0.20 * 0.39 * 25.0 * 6.0, rel=1e-6)
        torcoes = [abs(r.esforcos[b.id][3]) for b in _barras(snap, v1)]
        assert len(torcoes) >= 2
        assert max(torcoes) == pytest.approx(reacao * ABA / 2, rel=0.02) and min(torcoes) == pytest.approx(max(torcoes), rel=0.02)
        b = _barras(snap, v1)[0]
        assert [m[3] for _c, m in b.modificadores] == [pytest.approx(0.15)] * len(b.modificadores)
        livre = _barras(snap, v)[0]
        assert [m[3] for _c, m in livre.modificadores] == [pytest.approx(0.01)] * len(livre.modificadores)


def test_divisor_de_torcao_da_viga_prevalece():
    p, e, _v = _com_pilares_na_v3()
    v1 = e.pavimentos[1].vigas[0]
    v1.divisor_torcao = 50.0
    for snap in _snaps(p, e):
        fatores = [m[3] for _c, m in _barras(snap, v1)[0].modificadores]
        assert fatores == [pytest.approx(0.02)] * len(fatores)


# --- cargas, diagramas e consolo ------------------------------------------------------------------------------------
def _processada(p, e):
    from estructo.aplicacoes import vigas_do_modelo as vm
    grelhas = {}
    vm._dimensionadas(p, e, grelhas, {e.pavimentos[1].id})
    return grelhas[e.pavimentos[1].id]


def test_diagrama_guarda_o_cortante_do_ponto_de_apoio_ate_o_eixo():
    """Dois vãos de 8 m: entre 7,5333 e 8 o cortante é o da peça da esquerda no ponto de apoio, −1,4 · 3 · 8/2 = −16,8, e de 8 a
    8,4667 o da direita, +16,8. Na estação do ponto de apoio, do lado do vão, 4,2 · 7,0667/2 = 14,84."""
    p, e = pre_moldado_continuo((0.0, 8.0, 16.0), 16.0, ((0, 0), (1, 180), (1, 0), (2, 180)))
    d = dg.montar(_processada(p, e), e.pavimentos[1].vigas[0].id)
    v = next(c for c in d.grandezas["V"].curvas if c.tipo == "ELU")
    m = next(c for c in d.grandezas["M"].curvas if c.combinacao == v.combinacao)
    assert v.s[0] == 0.0 and v.s[-1] == 16.0
    for x, esperado in ((0.1, 16.8), (7.6, -16.8), (7.9, -16.8), (8.1, 16.8), (8.4, 16.8), (15.9, -16.8)):
        assert v.valor(x) == pytest.approx(esperado, rel=1e-3)
    assert v.valor(7.52) == pytest.approx(-4.2 * (7.52 - 4.0), rel=1e-3)
    assert abs(m.valor(7.9)) < 1e-3 and m.valor(4.0) == pytest.approx(4.2 * (8 - 2 * E) ** 2 / 8, rel=1e-3)


def test_carga_por_metro_da_viga_nao_se_perde_no_trecho_rigido():
    """Parede de 10 kN/m na viga inteira: 80 kN nos dois modelos."""
    p, e, v = com_consolos()
    v.cargas.append(el.CargaAplicada("Permanente", 10.0))
    for snap in _snaps(p, e):
        casos = {c.id for c in snap.casos}
        ids = {b.id for b in _barras(snap, v)}
        geo = cargas._Geometria(snap)
        total = 0.0
        for c in casos - {"PP"}:
            total += sum(-x.q[2] * geo.trecho(x.barra_id)[2] for x in snap.cargas if x.caso == c and x.barra_id in ids)
            total -= sum(x.forca[2] for x in snap.cargas_concentradas if x.caso == c and x.barra_id in ids)
        assert total == pytest.approx(80.0, rel=1e-6)


def _com_laje():
    """Duas vigas nos consolos, em y = 0 e 6 m, e uma laje de 12 cm entre elas."""
    p, e, v = com_consolos()
    pav = e.pavimentos[1]
    for q, c in zip(list(e.pilares), list(pav.consolos)):
        novo, consolo = copy.deepcopy(q), copy.deepcopy(c)
        novo.id, novo.nome, novo.y = f"{q.id}-6", f"{q.nome}B", 6.0
        consolo.id, consolo.nome, consolo.hospedeiro_id = f"{c.id}-6", f"{c.nome}B", novo.id
        e.pilares.append(novo)
        pav.consolos.append(consolo)
    pav.vigas.append(el.Viga("V2", b=v.b, h=v.h, pontos=[(0.0, 6.0), (8.0, 6.0)]))
    pav.lajes.append(el.Laje("L1", contorno=[(0.0, 0.0), (8.0, 0.0), (8.0, 6.0), (0.0, 6.0)], espessura=0.12))
    return p, e, v


@pytest.mark.parametrize("modelo", ("IV", "VI"))
def test_a_laje_chega_inteira_ao_portico(modelo):
    """Vigas 2 · 3 · 8 = 48 kN e laje 25 · 0,12 · 8 · 5,8 = 139,2 kN, além dos pilares: nada se perde no trecho rígido, e a peça segue
    articulada nos pontos de apoio."""
    p, e, v = _com_laje()
    e.modelo_estrutural = modelo
    s = cargas.carregar_portico(p, e, pt.gerar(p, e))
    pilares = sum(z[2] for z in ss.resolver_snapshot(s, "PP").reacoes.values()) - 2 * W * 8.0
    t = transferencia.transferir_edificio(p, e, s)
    r = ss.resolver_snapshot(t.portico, "PP")
    assert sum(z[2] for z in r.reacoes.values()) - pilares == pytest.approx(48.0 + 139.2, rel=1e-6)
    barras = sorted((b for b in t.portico.barras if b.tipo in ("portico", "grelha_viga") and b.origem[0].elemento_id == v.id
                     and b.origem[0].papel == "barra"), key=lambda b: b.origem[0].intervalo)
    assert abs(r.esforcos[barras[0].id][4]) < 1e-6 and abs(r.esforcos[barras[-1].id][10]) < 1e-6


def test_carga_alem_do_ponto_de_apoio_faz_a_viga_subir():
    """100 kN em x = 7,7, a 0,1667 m além do ponto de apoio (7,5333): M = −16,667 kN·m nele, e a viga biapoiada de L = 7,0667 m sobe
    no meio M · L²/(16 · E · I). A flecha da carga na ponta da barra sai dos giros dos nós."""
    from estructo.analitico import combinacoes as can
    p, e, v = com_consolos()
    e.pavimentos[1].cargas_pontuais.append(el.CargaPontual(pontos=[(7.7, 0.0)], permanente=[0.0, 0.0, 100.0, 0.0, 0.0]))
    g = grelha.carregada(p, e, e.pavimentos[1].id, 1)
    r = ss.resolver_snapshot(g, "Permanente")
    vao = 8.0 - 2 * E
    barras = _barras(g, v)
    b = next(x for x in barras if x.origem[0].intervalo[1] == pytest.approx(4.0, abs=1e-4))
    no_meio, pontas = r.deslocamentos[b.no_j][2], (r.deslocamentos[barras[0].no_i][2], r.deslocamentos[barras[-1].no_j][2])
    secao = next(x for x in g.secoes if x.id == b.secao_id)
    ei = r.modulos[b.material_id][0] * secao.iy
    subida = 100.0 * (7.7 - 8.0 + E) * vao ** 2 / (16 * ei)
    assert no_meio - sum(pontas) / 2 == pytest.approx(subida, rel=0.01)
    ultima = barras[-1]
    x = next(s for s in can.estacoes(g, ultima.id) if 0 < s.x < 0.5)
    assert can.deslocamento_na_estacao(g, r, x)[2] == can.deslocamentos_das_estacoes(g, r, [x])[0][2]


@pytest.mark.parametrize("modelo", ("IV", "VI"))
def test_linha_da_laje_no_ponto_de_apoio_vai_a_peca(modelo):
    """O ponto de apoio em cima de uma linha da laje: a força dela entra na peça, e não direto no pilar. A reação da peça no pórtico
    é a da barra rígida da grelha (modelo IV), e a peça gira livre no ponto de apoio nos dois modelos."""
    p, e, v = _com_laje()
    g = grelha.carregada(p, e, e.pavimentos[1].id, 1)
    nos = {n.id: n for n in g.nos}
    da_viga = {n for b in _barras(g, v) for n in (b.no_i, b.no_j)}
    xs = {round(nos[n].x, 4) for b in g.barras if b.tipo == "grelha_laje" for n in (b.no_i, b.no_j) if n in da_viga}
    x = next(x for x in sorted(xs) if 0.22 < x < 0.60)
    _criterio(p, e, "pre_moldados_ponto_de_apoio", (x - 0.20) / 0.40)
    e.modelo_estrutural = modelo
    g = grelha.carregada(p, e, e.pavimentos[1].id, 1)
    s = cargas.carregar_portico(p, e, pt.gerar(p, e))
    pilares = sum(z[2] for z in ss.resolver_snapshot(s, "PP").reacoes.values()) - 2 * W * 8.0
    t = transferencia.transferir_edificio(p, e, s)
    r = ss.resolver_snapshot(t.portico, "PP")
    assert sum(z[2] for z in r.reacoes.values()) - pilares == pytest.approx(48.0 + 139.2, rel=1e-6)
    primeira = min((b for b in t.portico.barras if b.tipo in ("portico", "grelha_viga") and b.origem[0].elemento_id == v.id
                    and b.origem[0].papel == "barra"), key=lambda b: b.origem[0].intervalo)
    assert abs(r.esforcos[primeira.id][4]) < 1e-6
    rigida = next(b for b in _rigidas(g, v) if b.origem[0].sentido > 0)
    na_grelha = abs(ss.resolver_snapshot(g, "PP").esforcos[rigida.id][2])
    if modelo == "IV":
        assert abs(r.esforcos[primeira.id][2]) == pytest.approx(na_grelha, rel=1e-3)
    else:                                       # a linha não se prende ao nó do pilar por elo
        assert not [b for b in t.portico.barras if b.tipo == "elo_rigido" and primeira.no_i in (b.no_i, b.no_j)]
        assert abs(r.esforcos[primeira.id][2]) == pytest.approx(na_grelha, rel=0.15)


def _cortante_do_portico(p, e, v, x):
    """Maior |V| de cálculo (ELU) da viga no ponto de apoio em `x`, no diagrama do pórtico."""
    proc = _processada(p, e)
    curvas = [c for c in dg.montar(proc, v.id).grandezas["V"].curvas if c.tipo == "ELU"]
    return proc, max(abs(c.valor(x)) for c in curvas)


def test_consolo_recebe_a_forca_horizontal_do_portico():
    """100 kN variáveis em x no topo do P1, viga com engaste 0,7: o binário M1 + M2 da viga muda a reação de ΔV = (M1 + M2)/L, e só o
    pórtico tem essa ação. O consolo não pode ficar abaixo do cortante de cálculo no ponto de apoio, e cresce com a força."""
    from estructo.aplicacoes import consolos_do_modelo as cdm
    reacoes = []
    for fx in (0.0, 100.0):
        p, e, v = com_consolos()
        v.capa_ligacao = el.SOLIDARIZADA
        v.cargas.append(el.CargaAplicada("Permanente", 10.0))
        _criterio(p, e, "pre_moldados_engaste_vigas", 0.7)
        e.pavimentos[1].cargas_pontuais.append(el.CargaPontual(pontos=[(0.0, 0.0)], variavel=[fx, 0.0, 0.0, 0.0, 0.0]))
        proc, cortante = _cortante_do_portico(p, e, v, 8.0 - E)
        c2 = cdm.calcular(p, e, {e.pavimentos[1].id: proc})[1]
        assert not c2.aviso and c2.reacao >= cortante * 0.999
        reacoes.append(c2.reacao)
    # sem a força, a simétrica: 1,4 · 13 · 8/2 = 72,8
    assert reacoes[0] == pytest.approx(72.8, rel=1e-3) and reacoes[1] > 1.2 * reacoes[0]


@pytest.mark.parametrize("modelo", ("IV", "VI"))
def test_consolo_com_laje_nao_fica_abaixo_do_diagrama(modelo):
    from estructo.aplicacoes import consolos_do_modelo as cdm
    p, e, v = _com_laje()
    e.pavimentos[1].lajes[0].cargas.append(el.CargaAplicada("Permanente", 4.0))
    e.modelo_estrutural = modelo
    proc, cortante = _cortante_do_portico(p, e, v, E)
    c1 = cdm.calcular(p, e, {e.pavimentos[1].id: proc})[0]
    # a carga toda, com a laje até o eixo das vigas: 1,4 · (48 + 139,2 + 4 · 48)/4 = 132,7 em cada consolo, e a malha não é simétrica.
    # No Modelo VI o diagrama já tem parte da faixa de laje junto do pilar, que conta duas vezes: fica no limite de 1,3 do cortante
    assert not c1.aviso and cortante * 0.999 <= c1.reacao < (132.7 * 1.1 if modelo == "IV" else 1.3 * cortante)


def test_consolo_da_viga_lancada_a_partir_da_face():
    """A viga desenhada de 0,20 a 8 m, com o centro do P1 fora do desenho: o pórtico a leva ao eixo do pilar, e a carga conta até ele
    (D-2838), como na desenhada de 0 a 8: 1,4 · 3 · 8/2 = 16,8 em cada consolo."""
    from estructo.aplicacoes import consolos_do_modelo as cdm
    p, e, v = com_consolos()
    v.pontos = [(0.20, 0.0), (8.0, 0.0)]
    proc = _processada(p, e)
    d = dg.montar(proc, v.id)
    lidas = [cdm.reacao_na_barra_rigida(proc, v.id, d, s, lado) for s, lado in ((-0.20, "depois"), (7.8, "antes"))]
    assert lidas == [pytest.approx(16.8, rel=1e-3)] * 2


def test_puncao_desconta_a_peca_que_chega_pela_barra_rigida():
    """FSd da laje = reação do pilar menos o que a peça entrega. Pelo equilíbrio do nó, é a soma do que as barras da laje entregam a ele
    (e o que resta à reação é a barra rígida)."""
    from estructo.puncao import do_modelo as pdm
    p, e, v = _com_laje()
    _criterio(p, e, "pre_moldados_consolo_laje_no_pilar", 0.0)            # com ele, nenhuma barra de laje chega ao pilar
    proc = _processada(p, e)
    pilar = e.pilares[0]
    com, sem = (pdm.esforcos_do_pilar(proc, pilar.id, (0.0, 0.0), vigas) for vigas in ({v.id}, set()))
    rigida = next(b for b in _rigidas(proc.snapshot, v) if b.origem[0].sentido > 0)
    from estructo.analitico import combinacoes as can
    for a, b in zip(com, sem):
        comb = next(c for c in proc.combinacoes if c.nome == a.combinacao)
        da_peca = abs(can.esforcos_combinados(proc.snapshot, proc.resultados, comb, can.Estacao(rigida.id, 0.0, "esq"))[2])
        assert da_peca > 1.0 and b.f - a.f == pytest.approx(da_peca, rel=1e-6)
        comb = can.combinar(proc.resultados, comb)
        nos, eixos = set(pdm.nos_do_pilar(proc.snapshot, pilar.id)), next(iter(proc.resultados.values())).eixos
        da_laje = sum(comb.esforcos[x.id][k + i] * eixos[x.id][i][2] for x in proc.snapshot.barras if x.tipo == "grelha_laje"
                      for k, no in ((0, x.no_i), (6, x.no_j)) if no in nos for i in range(3))
        assert a.f == pytest.approx(da_laje, rel=1e-3)


@pytest.mark.parametrize("largura, ponta", ((0.40, 8.0), (1.20, 8.0), (0.40, 7.8), (1.20, 7.7), (1.20, 7.4)))
@pytest.mark.parametrize("modo", ("engaste", "fator 1 no topo"))
def test_consolo_com_a_outra_ponta_no_topo_do_pilar(largura, ponta, modo):
    """O P2 termina sob a viga, que assenta no topo dele, no eixo (x = 8). Peça articulada, por momentos nesse apoio, com a carga até
    o eixo do P1: 1,4 · 13 · (0,4667 + 7,5333/2) = 77,05 kN no consolo do P1. O consolo não pode sair abaixo dela, também
    com a viga desenhada só até a face do P2 ou até dentro dele: a peça assenta no eixo."""
    from estructo.aplicacoes import consolos_do_modelo as cdm
    p, e, v = com_consolos()
    e.pavimentos[1].consolos.pop()
    p2 = e.pilares[1]
    p2.morre_pavimento_id, p2.desnivel_topo = e.pavimentos[1].id, 0.61
    el.sincronizar_lances(e, p2)
    for lance in p2.lances:
        lance.b, lance.h = largura, 0.40
    v.capa_ligacao = el.SOLIDARIZADA
    v.cargas.append(el.CargaAplicada("Permanente", 10.0))
    v.pontos = [(0.0, 0.0), (ponta, 0.0)]
    _criterio(p, e, "pre_moldados_solidarizada_no_consolo", True)              # o vão até o pilar é da PRE.6j
    if modo == "engaste":
        _criterio(p, e, "pre_moldados_engaste_vigas", 0.7)
    else:
        v.articulacoes = [{"s": 0.0, "lado": "inicio", "flexao": 0.0}, {"s": ponta, "lado": "fim", "flexao": 1.0}]
    assert _apoios(p, e, v)[0] == ("inicio", 0.4667)
    c1, = cdm.calcular(p, e, {})
    assert not c1.aviso and c1.reacao == pytest.approx(77.05, rel=0.01)


@pytest.mark.parametrize("fator", (0.0, 0.7, 1.0))
def test_consolos_das_pontas_com_o_pilar_do_meio_sem_consolo(fator):
    """Vãos de 8 m com consolo só no primeiro e no último pilar: a peça vai de cada um ao eixo do P2, 77,05 kN como acima, e não de
    ponta a ponta da viga."""
    from estructo.aplicacoes import consolos_do_modelo as cdm
    p, e = pre_moldado_continuo((0.0, 8.0, 16.0), 16.0, ((0, 0), (2, 180)), ligacao=el.SOLIDARIZADA)
    e.pavimentos[1].vigas[0].cargas.append(el.CargaAplicada("Permanente", 10.0))
    _criterio(p, e, "pre_moldados_engaste_vigas", fator)
    _criterio(p, e, "pre_moldados_solidarizada_no_consolo", True)              # o vão até o pilar é da PRE.6j
    assert [x.reacao for x in cdm.calcular(p, e, {})] == [pytest.approx(77.05, rel=0.01)] * 2


def test_consolo_recebe_a_laje_que_cai_no_pilar():
    """Laje de 12 cm nas duas vigas, peso próprio articulado: os quatro consolos levam o peso todo, 1,4 · (48 + 139,2) = 262,1 kN,
    porque a laje chega só às peças. Com o critério desligado, a faixa junto do pilar vai direto a ele e falta."""
    from estructo.aplicacoes import consolos_do_modelo as cdm
    p, e, _v = _com_laje()
    r = [x.reacao for x in cdm.calcular(p, e, {})]
    total = 1.4 * (48.0 + 139.2)
    assert sum(r) == pytest.approx(total, rel=1e-3) and max(r) < 1.05 * total / 4
    _criterio(p, e, "pre_moldados_consolo_laje_no_pilar", 0.0)
    assert sum(x.reacao for x in cdm.calcular(p, e, {})) < 0.95 * total


def test_carga_no_topo_do_pilar_nao_vai_ao_consolo():
    """500 kN lançados no centro do P1 são do pilar: chegam à reação dele, e os consolos ficam como estavam."""
    from estructo.aplicacoes import consolos_do_modelo as cdm
    consolos, pilar = [], []
    for fz in (0.0, 500.0):
        p, e, _v = _com_laje()
        e.pavimentos[1].cargas_pontuais.append(el.CargaPontual(pontos=[(0.0, 0.0)], permanente=[0.0, 0.0, fz, 0.0, 0.0]))
        proc = _processada(p, e)
        consolos.append([x.reacao for x in cdm.calcular(p, e, {e.pavimentos[1].id: proc})])
        pilar.append(_reacao_na_base(p, e, "Permanente"))
    assert consolos[1] == pytest.approx(consolos[0], rel=1e-6)
    assert pilar[1] - pilar[0] == pytest.approx(500.0, rel=1e-3)


def test_laje_no_pilar_do_meio_vai_ao_consolo_do_lado_dela():
    """Dois vãos de 8 m com a laje só no segundo: o consolo do primeiro fica com os 16,8 kN da viga dele, e os dois do segundo, com a
    laje e a viga."""
    from estructo.aplicacoes import consolos_do_modelo as cdm
    p, e = pre_moldado_continuo((0.0, 8.0, 16.0), 16.0, ((0, 0), (1, 180), (1, 0), (2, 180)))
    pav = e.pavimentos[1]
    pav.vigas.append(el.Viga("V2", b=0.20, h=0.60, pontos=[(8.0, 6.0), (16.0, 6.0)]))
    for q in list(e.pilares)[1:]:
        novo = copy.deepcopy(q)
        novo.id, novo.nome, novo.y = f"{q.id}-6", f"{q.nome}B", 6.0
        e.pilares.append(novo)
    pav.lajes.append(el.Laje("L1", contorno=[(8.0, 0.0), (16.0, 0.0), (16.0, 6.0), (8.0, 6.0)], espessura=0.12))
    c = cdm.calcular(p, e, {})
    assert c[1].reacao == pytest.approx(16.8, rel=0.02) and c[2].reacao + c[3].reacao >= 1.4 * (24.0 + 139.2 / 2) * 0.97


def _reacao_na_base(p, e, caso):
    """Σ das reações verticais do pórtico no caso, com a grelha transferida."""
    t = transferencia.transferir_edificio(p, e, cargas.carregar_portico(p, e, pt.gerar(p, e))).portico
    return sum(z[2] for z in ss.resolver_snapshot(t, caso).reacoes.values())


def _momentos_nos_pilares(p, e, giro, pilares):
    """1,4 · (PP + permanente): o momento que cada pilar de `pilares` = (índice, sentido da peça) recebe no nó do piso, no plano da viga."""
    t = transferencia.transferir_edificio(p, e, cargas.carregar_portico(p, e, pt.gerar(p, e))).portico
    casos = [ss.resolver_snapshot(t, c.id) for c in t.casos if c.id in ("PP", "Permanente")]
    cos, sen = math.cos(math.radians(giro)), math.sin(math.radians(giro))
    momentos = []
    for i, sentido in pilares:
        momento = 0.0
        for b in t.barras:
            if b.origem and b.origem[0].elemento_id == e.pilares[i].id and b.origem[0].motivo == "lance_pilar":
                for k, no in ((3, b.no_i), (9, b.no_j)):
                    if abs(t.no(no).z - 4.0) < 1e-6:
                        mx, my = (1.4 * sum(r.esforcos[b.id][k + j] * r.eixos[b.id][j][g] for r in casos for j in range(3)) for g in (0, 1))
                        momento += sentido * (my * cos - mx * sen)
        momentos.append(float(momento))
    return momentos


def _continua_com_laje(dx=0.0, giro=0.0, b_pilar=None):
    """Duas vigas contínuas de dois vãos de 8 m, em y = 0 e 6 m, com consolos, e laje de 12 cm + 2 kN/m² nos dois vãos; a planta anda `dx`
    e gira `giro` graus."""
    p, e = pre_moldado_continuo((0.0, 8.0, 16.0), 16.0, ((0, 0), (1, 180), (1, 0), (2, 180)))
    pav = e.pavimentos[1]
    for q, cs in [(q, [c for c in pav.consolos if c.hospedeiro_id == q.id]) for q in list(e.pilares)]:
        novo = copy.deepcopy(q)
        novo.id, novo.nome, novo.y = f"{q.id}-6", f"{q.nome}B", 6.0
        e.pilares.append(novo)
        for c in cs:
            outro = copy.deepcopy(c)
            outro.id, outro.nome, outro.hospedeiro_id = f"{c.id}-6", f"{c.nome}B", novo.id
            pav.consolos.append(outro)
    v = pav.vigas[0]
    pav.vigas.append(el.Viga("V2", b=v.b, h=v.h, pontos=[(0.0, 6.0), (16.0, 6.0)]))
    for i, x in enumerate((0.0, 8.0)):
        laje = el.Laje(f"L{i + 1}", contorno=[(x, 0.0), (x + 8.0, 0.0), (x + 8.0, 6.0), (x, 6.0)], espessura=0.12)
        laje.cargas.append(el.CargaAplicada("Permanente", 2.0))
        pav.lajes.append(laje)
    cos, sen = math.cos(math.radians(giro)), math.sin(math.radians(giro))

    def novo_ponto(a, b):
        return cos * a - sen * b + dx, sen * a + cos * b

    for q in e.pilares:
        (q.x, q.y), q.angulo = novo_ponto(q.x, q.y), math.radians(giro)
        for lance in q.lances if b_pilar else ():
            lance.b = b_pilar
    for x in pav.vigas:
        x.pontos = [novo_ponto(*a) for a in x.pontos]
    for x in pav.lajes:
        x.contorno = [novo_ponto(*a) for a in x.contorno]
    return p, e


@pytest.mark.parametrize("dx", (0.0, 0.10, 0.20))
def test_consolos_do_pilar_do_meio_levam_cada_um_a_sua_laje(dx):
    """Dois vãos iguais: cada peça leva 3 · 8 + 5 · 8 · 2,9 = 140 kN, e cada consolo do pilar do meio, 1,4 · 140/2 = 98 kN, onde quer que
    caia a linha da malha dentro do pilar. A linha dentro do pilar conta nos dois consolos, com excesso a favor da segurança."""
    from estructo.aplicacoes import consolos_do_modelo as cdm
    p, e = _continua_com_laje(dx)
    r = {x.consolo.nome: x.reacao for x in cdm.calcular(p, e, {})}
    assert r["C2"] >= 98.0 and r["C3"] >= 98.0 and max(r["C2"], r["C3"]) < 98.0 * 1.25


@pytest.mark.parametrize("giro", (0.0, 15.0, 30.0, 45.0, 60.0))
def test_peca_articulada_nao_ganha_engaste_da_laje_no_pilar(giro):
    """Com a laje também no pilar (critério desligado). Planta girada, pilares de 1,00 × 0,40 e ligação articulada: o momento da viga é nulo nos pontos de apoio, a 0,50 + 0,4 · 2/3 =
    0,7667 do eixo do pilar. A linha oblíqua da laje que cruza a viga a 1 cm da face do pilar não pode escorar a ponta da peça nele: o
    par com a barra rígida seria um engaste, e tiraria positivo do vão."""
    p, e = _continua_com_laje(giro=giro, b_pilar=1.0)
    _criterio(p, e, "pre_moldados_consolo_laje_no_pilar", 0.0)
    proc = _processada(p, e)
    for v in e.pavimentos[1].vigas:
        for m in (c for c in dg.montar(proc, v.id).grandezas["M"].curvas if c.tipo == "ELU"):
            pontos = [(s, y) for s, y in zip(m.s, m.valores) if (s <= 7.234 or s >= 8.766)]
            assert min(y for _s, y in pontos) > -0.06 * max(y for _s, y in pontos), (v.nome, giro)


@pytest.mark.parametrize("modelo", ("IV", "VI"))
@pytest.mark.parametrize("giro, dx, b_pilar", ((0.0, 0.0, None), (0.0, 0.05, 1.0), (15.0, 0.16, 1.0), (20.0, 0.15, 1.0), (30.0, 0.08, 0.6),
                                               (45.0, 0.0, 1.0), (60.0, 0.24, 1.0)))
def test_o_pilar_recebe_a_reacao_vezes_a_distancia(giro, dx, b_pilar, modelo):
    """O pilar de ponta recebe R · e, com R = 1,4 · (3 · 8 + 5 · 8 · 2,9)/2 = 98 kN e e = meia largura do pilar + 0,4 · 2/3, no sentido
    que a peça puxa, também na planta girada, em que a malha oblíqua corta a peça junto do pilar."""
    p, e = _continua_com_laje(dx, giro, b_pilar)
    e.modelo_estrutural = modelo
    assert _momentos_nos_pilares(p, e, giro, ((0, 1), (2, -1), (3, 1), (5, -1))) == [
        pytest.approx(98.0 * ((b_pilar or 0.4) / 2 + 0.4 * 2 / 3), rel=0.15)] * 4


def _um_vao(alem=0.0, b_pilar=0.4, giro=0.0, balanco=0.0):
    """Duas vigas de um vão de 8 m, em y = 0 e 6 m, nos consolos, desenhadas `alem` do centro dos pilares, com laje de 12 cm até a ponta delas
    e mais `balanco`."""
    p, e, _v = _com_laje()
    cos, sen = math.cos(math.radians(giro)), math.sin(math.radians(giro))

    def novo(a, b):
        return cos * a - sen * b, sen * a + cos * b

    x0, x1 = -alem - balanco, 8.0 + alem + balanco
    for q in e.pilares:
        (q.x, q.y), q.angulo = novo(q.x, q.y), math.radians(giro)
        for lance in q.lances:
            lance.b = b_pilar
    pav = e.pavimentos[1]
    for v, y in zip(pav.vigas, (0.0, 6.0)):
        v.pontos = [novo(-alem, y), novo(8.0 + alem, y)]
    pav.lajes[0].contorno = [novo(x0, 0.0), novo(x1, 0.0), novo(x1, 6.0), novo(x0, 6.0)]
    return p, e


@pytest.mark.parametrize("modelo", ("IV", "VI"))
@pytest.mark.parametrize("b_pilar, viga, laje", ((0.4, 0.2, 0.2), (1.0, 0.5, 0.5), (0.4, 0.0, 0.2), (1.0, 0.0, 0.05), (0.4, -0.1, 0.0), (1.0, -0.05, 0.0)))
@pytest.mark.parametrize("giro", (0.0, 20.0, 30.0))
def test_onde_a_viga_e_a_laje_terminam_no_pilar(giro, b_pilar, viga, laje, modelo):
    """`viga` e `laje`: quanto cada uma passa do centro dos pilares de ponta, até a face de fora, só a laje ou nenhuma. O consolo leva um quarto
    do peso, 1,4 · (48 + 25 · 0,12 · 5,8 · (8 + 2 · laje))/4, e o pilar, isso vezes b/2 + 0,4 · 2/3. A malha oblíqua reparte a laje com até
    15 % de diferença entre os consolos. No ponto de apoio, a peça só tem o momento da carga além dele, em balanço,
    com folga de 25 % + 3 kN·m para a malha, que junta a carga em poucos nós."""
    from estructo.aplicacoes import consolos_do_modelo as cdm
    p, e = _um_vao(viga, b_pilar, giro, laje - viga)
    e.modelo_estrutural = modelo
    r = 1.4 * (48.0 + 25 * 0.12 * 5.8 * (8.0 + 2 * laje)) / 4
    folga = 0.05 if giro == 0.0 else 0.15
    grelhas = {}
    assert [x.reacao for x in cdm.calcular(p, e, grelhas)] == [pytest.approx(r, rel=folga)] * 4
    braco = b_pilar / 2 + 0.4 * 2 / 3
    assert _momentos_nos_pilares(p, e, giro, ((0, 1), (1, -1), (2, 1), (3, -1))) == [pytest.approx(r * braco, rel=folga + 0.05)] * 4
    for v in e.pavimentos[1].vigas:
        curvas = [c for c in dg.montar(grelhas[e.pavimentos[1].id], v.id).grandezas["M"].curvas if c.tipo == "ELU"]
        balanco = 1.4 * (3.0 + 25 * 0.12 * 2.9) * (braco + max(laje, 0.0)) ** 2 / 2
        assert min(min(c.valores) for c in curvas) > -(1.25 * balanco + 3.0)


def test_laje_em_balanco_alem_do_pilar_segue_apoiada_nele():
    """Balanço de 1,5 m além dos pilares, sem viga: o pilar continua apoiando a laje, também com o contorno dela no eixo das vigas, e o
    balanço não se pendura na ponta da peça. O positivo do vão não muda se o contorno passa 1 cm além do eixo."""
    positivos = []
    for fora in (0.0, 0.01):
        p, e = _um_vao(balanco=1.5)
        laje = e.pavimentos[1].lajes[0]
        laje.contorno = [(x, y - fora if y < 3.0 else y + fora) for x, y in laje.contorno]
        d = dg.montar(_processada(p, e), e.pavimentos[1].vigas[0].id)
        positivos.append(max(max(c.valores) for c in d.grandezas["M"].curvas if c.tipo == "ELU"))
    assert positivos[0] == pytest.approx(positivos[1], rel=0.03)


def test_vigas_desalinhadas_no_pilar_do_meio():
    """Vigas lançadas por tramo, com a do segundo vão 10 cm fora do alinhamento da do primeiro: a linha da laje na largura do pilar conta nos
    dois consolos do meio, como nas alinhadas (98 kN em cada um, com até 10 % a menos na peça de que a laje se afasta)."""
    from estructo.aplicacoes import consolos_do_modelo as cdm
    p, e = _continua_com_laje()
    pav = e.pavimentos[1]
    for v in list(pav.vigas):
        y, outra = v.pontos[0][1], copy.deepcopy(v)
        outra.id, outra.nome = f"{v.id}-b", f"{v.nome}b"
        v.pontos, outra.pontos = [(0.0, y), (8.0, y)], [(8.0, y + 0.10), (16.0, y + 0.10)]
        pav.vigas.append(outra)
    r = {x.consolo.nome: x.reacao for x in cdm.calcular(p, e, {})}
    assert min(r[c] for c in ("C2", "C3", "C2B", "C3B")) >= 0.9 * 98.0


@pytest.mark.parametrize("balanco, criterio, trecho", ((0.0, 1.0, None), (0.24, 1.0, None), (0.26, 1.0, "passa da face"),
                                                       (1.5, 1.0, "passa da face"), (0.0, 0.0, "critério")))
def test_grelha_avisa_quando_a_laje_segue_apoiada_no_pilar(balanco, criterio, trecho):
    """Pilar de 0,40, meia largura 0,20: a laje até 0,24 m do centro passa 4 cm da face e apoia só na peça; a 0,26 m, mais de 5 cm, ou com o
    critério desligado, ela segue apoiada no pilar, e a grelha avisa em cada um dos quatro."""
    p, e = _um_vao(balanco=balanco)
    _criterio(p, e, "pre_moldados_consolo_laje_no_pilar", criterio)
    avisos = [d for d in _processada(p, e).snapshot.diagnosticos if d.codigo == "K3-LAJE-NO-PILAR-DA-PECA"]
    assert sorted(d.elemento_id for d in avisos) == (sorted(q.id for q in e.pilares) if trecho else [])
    assert all(trecho in d.mensagem and "momento" in d.mensagem for d in avisos)


def test_aviso_da_laje_no_pilar_chega_a_central_pelo_processamento(qtbot, monkeypatch):
    """O processamento global da janela leva o aviso à Central, um por pilar, com o pavimento; refeito sem a laje além da face, ele sai."""
    from estructo import avisos as av
    from estructo import execucao_global as eg
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.janelas import andamento as ja
    monkeypatch.setattr(ja.JanelaAndamento, "exec", ja.JanelaAndamento.executar_aqui)
    for balanco, esperados in ((0.30, 4), (0.0, 0)):
        p, e = _um_vao(balanco=balanco)
        janela = JanelaPrincipal() if balanco else janela
        if balanco:
            qtbot.addWidget(janela)
        janela.definir_projeto(p)
        if not balanco:         # o aviso do processamento anterior não pode ficar
            janela.central.registrar(av.ANALISE, [av.Aviso("ANA-K3-LAJE-NO-PILAR-DA-PECA", av.AVISO, "Antigo.", None, av.ANALISE)])
        janela.processar_global(eg.DIMENSIONAR["vigas"], "Dimensionar vigas", e)
        avisos = janela.central.por_origem.get(av.ANALISE, [])
        assert len(avisos) == esperados and {a.codigo for a in avisos} <= {"ANA-K3-LAJE-NO-PILAR-DA-PECA"}
        assert all(e.pavimentos[1].nome in a.mensagem for a in avisos)


def test_aviso_do_mesmo_pilar_em_dois_pavimentos_sai_numa_linha_so():
    from estructo.analitico import central
    from estructo.analitico import contrato as ct
    d = ct.Diagnostico("aviso", "K3-LAJE-NO-PILAR-DA-PECA", "P1: a laje apoia no pilar", "p1")
    outro = ct.Diagnostico("aviso", "K3-SECAO-T", "V1: seção retangular", "v1")
    lista = central.diagnosticos_do_global({"Tipo 1": (d, outro), "Tipo 2": (d,), "Cobertura": ()})
    assert [(x.codigo, x.elemento_id, x.mensagem) for x in lista] == [(d.codigo, "p1", "P1: a laje apoia no pilar. Pavimentos: Tipo 1, Tipo 2")]
