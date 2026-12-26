"""MET.20e: macros de linhas de corrente, fechamento (longarinas e montantes) e mão-francesa.

Oráculos à mão: a geometria, a área de telha de cada longarina, pressão × faixa × vão e q·L²/8 na longarina biapoiada, a reação somada do vento
igual à do arrasto e o vão dividido pelos travamentos."""
import copy
import math
from dataclasses import replace

import numpy as np
import pytest

from estructo.aco import verificacao_edificio as ve
from estructo.analitico import desaprumo as dp
from estructo.analitico import vento_cobertura as vcb
from estructo.analitico import vento_paredes as vpa
from estructo.analitico.cargas import _Geometria
from estructo.analitico.solver import snapshot as ss
from estructo.aplicacoes import pilares_do_modelo as pdm
from estructo.cargas import forcas_vento as fv
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import comandos as cm
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import validar
from estructo.modelo.arquivo_provisorio import de_dicionario, para_dicionario
from tests.test_macros_metalicas_met20d import H, PASSO, VAO, _das, _galpao, _por, _superiores, _tesoura

LATERAL = dict(pontos=[(0.0, 0.0, 0.0), (0.0, 15.0, 0.0), (0.0, 15.0, H), (0.0, 0.0, H)], u=(0.0, 1.0, 0.0), normal=(1.0, 0.0, 0.0))
OITAO = dict(pontos=[(0.0, 0.0, 0.0), (VAO, 0.0, 0.0), (VAO, 0.0, H), (0.0, 0.0, H)])
BARLAVENTO = "Vento 0°"


def _com_tercas(**tesoura):
    p, e = _galpao()
    t = _tesoura(e, **tesoura)
    return p, e, t, _por(e, cj.TERCAS, base=_superiores(t))


def _de_aco_cheio():
    """Quatro pórticos com viga de cobertura W 310 em duas águas e terças em quatro painéis por água."""
    p, e = _galpao()
    for j in range(4):
        for a, b in (((0.0, H), (6.0, 6.6)), ((12.0, H), (6.0, 6.6))):
            e.barras_metalicas.append(bm.BarraMetalica(f"B{len(e.barras_metalicas) + 1}", inicio=(a[0], j * PASSO, a[1]), fim=(b[0], j * PASSO, b[1]),
                                                       perfil="W 310 × 38,7", funcao="Viga de cobertura"))
    base = [b.id for b in e.barras_metalicas[:2]]
    return p, e, base, _por(e, cj.TERCAS, base=base, posicao=cj.ESPACAMENTO, espacamento=1.6)


def _vento(e, **k):
    e.vento.v0, e.vento.cobertura, e.vento.paredes = 35.0, False, True
    for a, b in k.items():
        setattr(e.vento, a, b)


# --- linhas de corrente ---------------------------------------------------------------------------------------------
def test_uma_linha_no_meio_do_vao_com_inclinadas_na_cumeeira():
    _p, e, _t, tr = _com_tercas()
    c = _por(e, cj.CORRENTES, base=[next(iter(tr.barras.values()))])                         # uma terça traz a macro inteira
    b = _das(e, c)
    # cinco terças por água em três vãos: três correntes retas, uma escora e duas inclinadas por água
    assert len(b) == 3 * 2 * (3 + 1 + 2) and all(x.funcao == bm.CORRENTE and x.articulada_inicio and x.articulada_fim for x in b.values())
    assert b["C1A.1.1"].inicio == pytest.approx((0.0, 2.5, 6.5)) and b["C1A.1.1"].fim == pytest.approx((1.5, 2.5, 6.65))
    assert b["E1A.1.4"].fim == pytest.approx((6.0, 2.5, 7.1))
    # da penúltima terça, no meio do vão, à cumeeira junto de cada pórtico
    assert b["I1A.1.4.1"].inicio == pytest.approx((4.5, 2.5, 6.95))
    assert {b[f"I1A.1.4.{k}"].fim for k in (1, 2)} == {(6.0, 0.0, 7.1), (6.0, 5.0, 7.1)}


def test_duas_linhas_acima_de_seis_metros_e_inclinadas_no_beiral():
    _p, e, _t, tr = _com_tercas(afastamento=7.5, quantidade=2)
    for q in e.pilares:                                    # pórticos a 7,50 m: só para a geometria
        q.y *= 1.5
    c = _por(e, cj.CORRENTES, base=tr.barras.values(), inclinadas=cj.NAS_DUAS)
    b = _das(e, c)
    assert sorted({round(x.inicio[1], 3) for k, x in b.items() if k[0] in "CE"}) == [2.5, 5.0]                             # terços do vão
    # cada linha tem uma inclinada, ao pórtico mais perto, em cima e embaixo
    assert len([k for k in b if k[0] == "I"]) == 2 * 2 * 2 and len(b) == 2 * 2 * (4 + 2)
    assert b["I1A.2.4.1"].fim[1] == 7.5 and b["I1A.1.1.1"].fim == pytest.approx((0.0, 0.0, 6.5))


def test_duas_naves_com_corrente_nas_quatro_aguas():
    p, e = _galpao()
    base = []
    for x in (0.0, VAO):
        t = _por(e, cj.TESOURA, [(x, 0.0, H), (x + VAO, 0.0, H)], quantidade=4)
        base += _superiores(t)
    tr = _por(e, cj.TERCAS, base=base)
    b = _das(e, _por(e, cj.CORRENTES, base=tr.barras.values()))
    meios = {round((x.inicio[0] + x.fim[0]) / 2 // 6) for k, x in b.items() if k[0] in "CE"}
    assert meios == {0, 1, 2, 3} and {k[2] for k in b} == {"A", "B", "C", "D"}


def test_terca_travada_nas_linhas_so_com_as_inclinadas():
    """Vão de 5 m com uma linha: Lb e KLy de 2,50 m. Linha sem inclinada só liga as terças entre si e não trava nenhuma (D-3147)."""
    p, e, _t, tr = _com_tercas()
    c = _por(e, cj.CORRENTES, base=tr.barras.values())
    r = {q.nome: q for q in ve.verificar(p, e, pdm.portico_resolvido(p, e)).perfis}
    assert r["TR1-3.2"].destravado == pytest.approx(2.5) and r["TR1-3.2"].flambagem == pytest.approx((5.0, 2.5))
    assert r["TR1-5.2"].destravado == pytest.approx(2.5)                                      # a da cumeeira, pela escora
    assert all(q.verificado for q in r.values() if q.tipo == bm.CORRENTE)
    cm.aplicar(e, cj.lancar(e, replace(c, parametros={**c.parametros, "inclinadas": cj.SEM_INCLINADA})))
    r = {q.nome: q for q in ve.verificar(p, e, pdm.portico_resolvido(p, e)).perfis}
    assert r["TR1-3.2"].destravado == pytest.approx(5.0)


def test_a_corrente_no_cruzamento_nao_desfaz_o_x():
    p, e, t, tr = _com_tercas()
    _por(e, cj.COBERTURA, base=_superiores(t), paineis=2)                                    # o X cruza em cima da segunda terça, no meio do vão
    _por(e, cj.CORRENTES, base=tr.barras.values())
    assert not [a for a in ve.verificar(p, e, pdm.portico_resolvido(p, e)).avisos if "sem par em X" in a]


# --- fechamento -----------------------------------------------------------------------------------------------------
def test_longarinas_da_parede_lateral():
    _p, e = _galpao()
    b = _das(e, _por(e, cj.FECHAMENTO, **LATERAL, quantidade=2, afastamento=VAO, linhas=0))
    # de 1,20 m ao topo, 4,80 m em três partes de 1,60 m, sem a do alto; três vãos de 5 m; duas paredes
    assert len(b) == 3 * 3 * 2 and {round(x.inicio[2], 3) for x in b.values()} == {1.2, 2.8, 4.4}
    assert b["2|L1.3"].inicio == pytest.approx((12.0, 10.0, 1.2)) and b["2|L1.3"].fim == pytest.approx((12.0, 15.0, 1.2))
    # a telha inteira pendura nelas: 0 a 2,00, 2,00 a 3,60 e 3,60 a 6,00 m
    assert [b[f"1|L{k}.1"].carga_permanente / 0.06 for k in (1, 2, 3)] == pytest.approx([2.0, 1.6, 2.4])
    altura = bm.eixos_locais(b["1|L1.1"].inicio, b["1|L1.1"].fim, b["1|L1.1"].angulo)[2]
    assert abs(altura[0]) == pytest.approx(1.0)              # a altura do perfil contra o vento


def test_oitao_com_montante_ate_a_cobertura():
    _p, e, *_ = _com_tercas()
    antes = [_das(e, c) for c in e.conjuntos_metalicos]
    b = _das(e, _por(e, cj.FECHAMENTO, **OITAO, espacamento=0.6, linhas=0))
    assert b["M1"].inicio == pytest.approx((6.0, 0.0, 0.0)) and b["M1"].fim == pytest.approx((6.0, 0.0, 7.1))
    # acima do painel, no passo de 0,60 m, onde ela cabe entre o montante do apoio (6,50 m) e o do meio: nenhuma a 6,60 m
    assert max(x.inicio[2] for k, x in b.items() if k[0] == "L") == pytest.approx(5.4)
    assert [_das(e, c) for c in e.conjuntos_metalicos[:-1]] == antes
    # o montante que encosta no banzo não cria nó de terça na tesoura
    t = e.conjuntos_metalicos[0]
    d = cj.lancar(e, replace(t, parametros={**t.parametros, "diagonal": 'L 2.1/2" × 1/4"'}))
    assert not d.criados and not d.apagados


@pytest.mark.parametrize("valores, onde, motivo", [
    ({"vao_maximo": 4.0}, OITAO, "viga ou barra no alto"), ({"primeira": 6.0}, LATERAL, "acima do painel"),
    ({}, dict(pontos=[(1.0, 0.0, 0.0), (5.0, 0.0, 0.0), (5.0, 0.0, H), (1.0, 0.0, H)]), "de pilar a pilar"),
    ({}, dict(pontos=[(0.0, 0.0, 0.0), (0.0, 15.0, 0.0), (3.0, 15.0, H), (3.0, 0.0, H)]), "vista de pé")])
def test_recusa_com_motivo(valores, onde, motivo):
    _p, e = _galpao()
    with pytest.raises(cm.ComandoRecusado, match=motivo):
        _por(e, cj.FECHAMENTO, **onde, **valores)


def test_vento_na_longarina_e_nao_no_pilar():
    """Vento 0° (+x), perpendicular à parede x = 0. A longarina de 2,80 m leva de 2,00 a 3,60 m: (Ce − cpi)·q·1,60 com o S2 da classe A, e o momento
    dela é w·L²/8. O pilar fica com o que sobra: 0 a 0,60 m (metade do pé à primeira) e 5,20 a 6,00 m."""
    p, e = _galpao()
    _vento(e, cpi_max=0.2, cpi_min=0.2)
    f = _por(e, cj.FECHAMENTO, **LATERAL, linhas=0)
    s, resultados = pdm.portico_resolvido(p, e)[:2]
    caso = next(c for c in resultados if c.startswith(BARLAVENTO))
    q = fv.q(fv.vk(35.0, e.vento.s1, fv.s2(6.0, e.vento.categoria, "A"), e.vento.s3))
    w = (0.7 - 0.2) * q * 1.6                                 # NBR 6123, Tabela 6: h/b = 6/12 e a/b = 15/12, barlavento Ce = +0,7
    meio = f.barras["L2.2"]
    (c,) = [c for c in s.cargas if c.caso == caso and c.origem[0].elemento_id == meio]
    assert c.trecho is None and c.q == pytest.approx((w, 0.0, 0.0), abs=1e-5)
    barra = next(b for b in s.barras if b.origem and b.origem[0].elemento_id == meio)
    from estructo.analitico import combinacoes as comb
    ests = comb.estacoes(s, barra.id, 8)
    esf = np.asarray(comb.esforcos_em_bloco(s, resultados[caso], [(barra.id, ests)], {}))
    assert np.abs(esf[:, 4:6]).max() == pytest.approx(w * 5.0 ** 2 / 8, rel=0.02)             # o vão deformável vai de eixo a eixo do pilar
    pilar = next(x for x in e.pilares if (x.x, x.y) == (0.0, 5.0))
    geo, cobertos = _Geometria(s), []
    for c in s.cargas:
        if c.caso == caso and c.origem[0].elemento_id == pilar.id and c.origem[0].motivo == dp.VENTO_NA_PAREDE:
            pi, pj, comp = geo.trecho(c.barra_id)
            x0, x1 = c.trecho or (0.0, comp)
            cobertos.append(tuple(sorted(pi[2] + (pj[2] - pi[2]) * x / comp for x in (x0, x1))))
    assert sum(b - a for a, b in cobertos) == pytest.approx(0.6 + 0.8, abs=1e-3)


@pytest.mark.parametrize("inclinacao", [0.1, 0.3])
def test_vento_na_ultima_longarina_do_oitao_vai_ate_a_cobertura(inclinacao):
    """A última longarina, a 4,40 m, leva de 3,60 m ao meio da distância à cobertura, que sobe de 6,50 m no pilar até a cumeeira. Num vão de 6 m a
    cota média da cobertura é 6,50 + 3·i, e a força total é w·6·(meio − 3,60) para os dois vãos."""
    p, e, *_ = _com_tercas(inclinacao=inclinacao)
    _vento(e, cpi_max=0.2, cpi_min=0.2)
    f = _por(e, cj.FECHAMENTO, **OITAO, linhas=0)
    s = pdm.portico_resolvido(p, e)[0]
    parede = next(a for a in vpa.Paredes(e, s).areas if any(b[0].origem[0].elemento_id == f.barras["L3.1"] for x in a for b in x.barras))
    ultima = [a for a in parede if a.z == pytest.approx(4.4)]
    area = sum((a.x1 - a.x0) * (a.z1 - a.z0) for a in ultima)
    assert area == pytest.approx(12.0 * ((4.4 + 6.5 + 3.0 * inclinacao) / 2 - 3.6), rel=1e-6)


@pytest.mark.parametrize("como, texto", [(dict(paredes=False), "desligada"), (dict(v0=0.0), "não foi informada")])
def test_fechamento_sem_vento_sai_em_aviso(como, texto):
    p, e = _galpao()
    _vento(e)
    for a, b in como.items():
        setattr(e.vento, a, b)
    _por(e, cj.FECHAMENTO, **LATERAL, linhas=0)
    avisos = [a for a in ve.verificar(p, e, pdm.portico_resolvido(p, e)).avisos if "FE1-L1.1" in a]
    assert len(avisos) == 1 and texto in avisos[0]


def test_o_total_do_vento_segue_o_do_arrasto_com_longarinas():
    """Forças e momentos das reações na origem, com e sem a pressão das paredes, no mesmo pórtico com longarinas, montante e correntes."""
    p, e = _galpao()
    for y in (0.0, 15.0):
        from estructo.modelo import elementos as el
        e.pavimentos[1].vigas.append(el.Viga(nome=f"V{len(e.pavimentos[1].vigas) + 1}", pontos=[(0.0, y), (VAO, y)], perfil="W 310 × 38,7"))
    _por(e, cj.FECHAMENTO, **LATERAL, quantidade=2, afastamento=VAO)
    _por(e, cj.FECHAMENTO, **OITAO, quantidade=2, afastamento=15.0)
    somas = {}
    for paredes in (True, False):
        _vento(e, paredes=paredes, cobertura=not paredes, excentricidade=10.0)
        s, resultados = pdm.portico_resolvido(p, e)[:2]
        xyz = {n.id: np.array((n.x, n.y, n.z)) for n in s.nos}
        for caso, r in resultados.items():
            if caso.startswith("Vento"):
                f = sum(np.array(v[:3]) for v in r.reacoes.values())
                m = sum(np.array(v[3:]) + np.cross(xyz[n], v[:3]) for n, v in r.reacoes.items())
                somas.setdefault(caso.split(" cpi")[0], {}).setdefault(paredes, []).append(np.r_[f, m])
    assert len(somas) >= 4
    for com in somas.values():
        for x in com[True]:
            assert x == pytest.approx(com[False][0], abs=1e-4) and np.abs(x[:2]).max() > 5.0


def test_succao_local_so_na_faixa_do_canto():
    """Vento 90° (+y), paralelo à parede x = 0: a faixa vai do canto y = 0 até o menor entre 0,2·b e h; ali cpe médio no lugar do Ce."""
    p, e = _galpao()
    _vento(e)
    f = _por(e, cj.FECHAMENTO, **LATERAL, linhas=0)
    s = pdm.portico_resolvido(p, e)[0]
    local, _de = vcb.com_succao_local(e, s)
    caso = next(c.id for c in local.casos if c.id.startswith("Vento 90°"))
    cargas = [c for c in local.cargas if c.caso == caso]
    assert {c.origem[0].elemento_id for c in cargas} == {f.barras[f"L{k}.1"] for k in (1, 2, 3)}
    (faixa,) = vpa.paredes(e)[0]
    c = next(c for c in cargas if c.origem[0].elemento_id == f.barras["L2.1"])
    largura = min(0.2 * faixa.b, faixa.h) + faixa.lo[0 if abs(faixa.u[1]) > 0.5 else 1]       # do canto da parede ao eixo do pilar
    assert c.trecho == pytest.approx((0.0, largura), abs=1e-3) and c.q[0] < 0                  # para fora
    r = {q.nome: q for q in ve.verificar(p, e, pdm.portico_resolvido(p, e)).perfis}
    assert any("sucção local" in v.combinacao for v in r["FE1-L2.1"].verificacoes)
    assert "Flecha do vento" in {v.nome for v in r["FE1-L2.2"].verificacoes}


def test_montante_nao_segura_a_cobertura_e_a_longarina_nao_vira_travessa():
    """O topo do montante e as pontas da longarina correm (D-3148): a sobrecarga do telhado não desce por ele e a longarina não tem axial."""
    p, e, t, _tr = _com_tercas()
    _vento(e)
    f = _por(e, cj.FECHAMENTO, **OITAO)
    s, resultados = pdm.portico_resolvido(p, e)[:2]
    assert not [d for d in s.diagnosticos if d.gravidade == "erro"]
    no = {n.id: (n.x, n.y, n.z) for n in s.nos}
    pe = next(v.no for v in s.vinculos if math.dist(no[v.no], (6.0, 0.0, 0.0)) < 1e-6)
    r = ss.resolver_snapshot(s, "Variável")
    assert abs(r.reacoes[pe][2]) < 1e-3 and sum(v[2] for v in r.reacoes.values()) == pytest.approx(45.0, rel=1e-6)
    V = ve.Verificador(p, e, pdm.portico_resolvido(p, e))
    da_segunda = next(k for k, q in enumerate(V.pecas) if q.elemento.id == f.barras["L2.1"])                              # a das inclinadas
    assert np.abs(V._esforcos(da_segunda)[..., 0]).max() < 0.05
    assert V.pecas[da_segunda].ly == pytest.approx(3.0)       # vão de 6 m com uma linha
    # o pilar não se parte nas longarinas nem conta com elas
    pilar = next(q for q in V.pecas if q.elemento.nome == "P1")
    assert pilar.L == pytest.approx(H) and pilar.lx == pytest.approx(H)


# --- mão-francesa ---------------------------------------------------------------------------------------------------
def test_mao_francesa_no_banzo_inferior():
    _p, e, t, _tr = _com_tercas()
    b = _das(e, _por(e, cj.MAOS, base=_superiores(t)))
    # terças 1, 3 e 5 de cada água, com a cumeeira uma vez só: cinco lugares; dois lados nos pórticos de dentro e um nos de ponta
    assert len(b) == 5 * (1 + 2 + 2 + 1)
    x = b["2|A3a"]                                           # 45°: a altura entre os banzos ali, 0,50 + 0,30 m
    assert x.inicio == pytest.approx((3.0, 5.8, 6.8)) and x.fim == pytest.approx((3.0, 5.0, 6.0))


def test_banzo_inferior_travado_onde_a_terca_e_contraventada():
    p, e, t, _tr = _com_tercas()
    _por(e, cj.COBERTURA, base=_superiores(t))                # nós na borda e na cumeeira
    m = _por(e, cj.MAOS, base=_superiores(t))
    r = {q.nome: q for q in ve.verificar(p, e, pdm.portico_resolvido(p, e)).perfis}
    assert r["TS1.2-BI1"].flambagem == pytest.approx((1.5, 6.0), abs=1e-3)                    # sem a macro, 12 m
    assert r[f"{m.nome}.2-A3a"].verificado


def test_mao_francesa_nao_trava_no_plano_da_tesoura():
    """Painéis de 3 m e terças a cada 1,50 m: no plano, o banzo inferior flamba entre os nós da alma, com ou sem mão-francesa no meio deles."""
    p, e, t, _tr = _com_tercas(painel=3.02)
    tr = e.conjuntos_metalicos[1]
    cm.aplicar(e, cj.lancar(e, replace(tr, parametros={**tr.parametros, "posicao": cj.ESPACAMENTO, "espacamento": 1.6})))
    _por(e, cj.COBERTURA, base=_superiores(t), paineis=4)
    lx = {}
    for com in (False, True):
        if com:
            _por(e, cj.MAOS, base=_superiores(t), cada=1)
        r = {q.nome: q for q in ve.verificar(p, e, pdm.portico_resolvido(p, e)).perfis}
        lx[com] = r["TS1.2-BI1"].flambagem
    assert lx[False] == pytest.approx((3.0, 12.0), abs=1e-3) and lx[True] == pytest.approx((3.0, 1.5), abs=1e-3)


def test_mao_francesa_na_mesa_da_viga_de_alma_cheia():
    """W 310 × 38,7 (310 mm): a ponta de baixo fica a 155 mm do eixo, perpendicular à água, e liga a ele por braço rígido."""
    p, e, base, _tr = _de_aco_cheio()
    _por(e, cj.COBERTURA, base=base)
    m = _por(e, cj.MAOS, base=base, cada=2)
    b = _das(e, m)
    k = next(k for k in b if k.startswith("2|A1"))
    assert math.dist(b[k].fim, (0.0, 5.0, H)) == pytest.approx(0.155, abs=1e-5) and b[k].fim[2] < H
    s = pdm.portico_resolvido(p, e)
    assert not [d for d in s[0].diagnosticos if d.gravidade == "erro"]
    r = {q.elemento_id: q for q in ve.verificar(p, e, s).perfis}
    v = next(x for x in e.barras_metalicas if x.funcao == "Viga de cobertura" and x.inicio[1] == 5.0)
    L = v.comprimento
    cm.aplicar(e, cj.lancar(e, replace(next(c for c in e.conjuntos_metalicos if c.tipo == cj.COBERTURA), parametros={"paineis": 2, "vaos": cj.TODOS})))
    r2 = {q.elemento_id: q for q in ve.verificar(p, e, pdm.portico_resolvido(p, e)).perfis}
    assert r[v.id].destravado == pytest.approx(L) and r2[v.id].destravado == pytest.approx(L / 2, abs=0.01)


# --- no edifício ----------------------------------------------------------------------------------------------------
def test_as_tres_acompanham_a_tesoura_e_o_desfazer():
    p, e, t, tr = _com_tercas()
    c = _por(e, cj.CORRENTES, base=[next(iter(tr.barras.values()))])
    m = _por(e, cj.MAOS, base=_superiores(t))
    f = _por(e, cj.FECHAMENTO, **OITAO)
    lateral = _por(e, cj.FECHAMENTO, **LATERAL)
    na_mao = next(b for b in e.barras_metalicas if b.id == lateral.barras["L1.1"])
    na_mao.perfil = "Ue 200 × 75 × 25 × 3,00"                 # mudada à mão numa parede que não encosta na cobertura: fica
    antes, h = copy.deepcopy(e), cm.Historico(p)
    h.executar(cj.lancar(e, replace(t, parametros={**t.parametros, "inclinacao": 0.2, "painel": 1.0})))
    atual = {x.id: x for x in e.conjuntos_metalicos}
    assert _das(e, atual[f.id])["M1"].fim == pytest.approx((6.0, 0.0, 7.7))
    # painéis de 1 m: sete terças por água, também as que nasceram agora
    assert len([k for k in atual[c.id].barras if k.startswith("C1A")]) == 5
    assert max(b.inicio[2] for b in _das(e, atual[m.id]).values()) == pytest.approx(7.7)
    assert next(b for b in e.barras_metalicas if b.id == na_mao.id).perfil == "Ue 200 × 75 × 25 × 3,00"
    assert not [x for x in validar(p) if x.severidade == "erro"]
    volta = de_dicionario(para_dicionario(p)).edificios[0]
    assert volta.conjuntos_metalicos == e.conjuntos_metalicos and volta.barras_metalicas == e.barras_metalicas
    h.desfazer()
    assert e == antes


def test_refazer_a_macro_nao_desfaz_o_grupo_de_perfis():
    """MET.21h: os banzos agrupados seguem no grupo quando a tesoura muda, e a troca do perfil na macro vale para o grupo inteiro."""
    from estructo.modelo import grupos_de_perfis as gp
    p, e, t, _tr = _com_tercas()
    h = cm.Historico(p)
    banzos = [i for k, i in t.barras.items() if k[2:4] == "BS"]
    h.executar(gp.agrupar(e, banzos))
    for valores in ({"painel": 1.0}, {"painel": 1.0, "banzo_superior": "U 200 × 75 × 4,75"}):
        atual = next(c for c in e.conjuntos_metalicos if c.id == t.id)
        h.executar(gp.espalhar(e, cj.lancar(e, replace(atual, parametros={**atual.parametros, **valores}))))
        (grupo,) = gp.membros(e).values()
        assert {b.id for b in grupo} == set(banzos) and {b.perfil for b in grupo} == {valores.get("banzo_superior", "U 150 × 60 × 3,00")}


# --- na tela --------------------------------------------------------------------------------------------------------
def test_pela_vista_de_trabalho(qtbot):
    from PySide6.QtCore import QPoint, Qt
    from estructo_ui.janela_principal import JanelaPrincipal
    janela = JanelaPrincipal()
    qtbot.addWidget(janela)
    janela.show()
    p, e, _t, _tr = _com_tercas()
    janela.definir_projeto(p)
    w = janela.abrir_macro_metalica(cj.FECHAMENTO)
    qtbot.waitExposed(w)
    w.abrir_vista(next(v for v in w.vistas if v.nome == "Pilares P1, P2"))
    w.quadro.grab()

    def clicar(x, y):
        q = w.quadro.na_tela((x, y))
        qtbot.mouseClick(w.quadro, Qt.MouseButton.LeftButton, pos=QPoint(round(q.x()), round(q.y())))
    clicar(0.0, 0.0)
    clicar(12.0, 6.0)
    assert w.macro.nome == "FE1" and e.conjuntos_metalicos[-1].barras["M1"]
    w.abrir_vista(next(v for v in w.vistas if v.nome == "Cobertura"))
    w.usar(cj.CORRENTES)
    w._peca_clicada(e.conjuntos_metalicos[0].barras["1|BS1"], False)                          # um banzo não serve
    assert not w.selecao
    w._peca_clicada(next(iter(e.conjuntos_metalicos[1].barras.values())), False)
    assert w.painel.resumo.text().startswith("36 barras")
    w.painel.botao_aplicar.click()
    assert e.conjuntos_metalicos[-1].nome == "LC1"


# --- com a estrutura lançada por nós e barras (MET.20g) --------------------------------------------------------------
def _pilares_em_barras(e):
    """Troca cada pilar do pavimento por uma barra «Pilar» no mesmo lugar, com o mesmo perfil."""
    for q in e.pilares:
        e.barras_metalicas.append(bm.BarraMetalica(f"B{len(e.barras_metalicas) + 1}", inicio=(q.x, q.y, 0.0), fim=(q.x, q.y, H), perfil=q.lances[0].perfil,
                                                   funcao=bm.PILAR))
    e.pilares.clear()
    for v in e.pavimentos[1].vigas:
        v.apoios = []


def test_fechamento_nos_pilares_lancados_como_barras():
    """A longarina apoia na barra «Pilar» e leva a mesma pressão que leva entre pilares do pavimento; a reação somada também é a mesma."""
    quadros = []
    for em_barras in (False, True):
        p, e = _galpao()
        if em_barras:
            _pilares_em_barras(e)
        _vento(e)
        f = _por(e, cj.FECHAMENTO, **LATERAL, linhas=0)
        s, resultados = pdm.portico_resolvido(p, e)[:2]
        caso = next(c.id for c in s.casos if c.id.startswith("Vento 0°"))
        cargas = sorted((c.origem[0].elemento_id == f.barras["L2.2"], np.round(c.q, 4).tolist()) for c in s.cargas
                        if c.caso == caso and c.origem and c.origem[0].elemento_id in f.barras.values())
        quadros.append((cargas, sum(np.array(v[:2]) for v in resultados[caso].reacoes.values())))
    assert quadros[0][0] and quadros[0][0] == quadros[1][0]
    assert quadros[0][1] == pytest.approx(quadros[1][1], abs=1e-3) and abs(quadros[0][1][0]) > 5.0


def test_terca_emendada_no_meio_do_vao():
    """D-3181 com D-3147: a emenda no meio do vão não segura a terça em pé; a corrente que chega à cumeeira a segura de lado."""
    kl = {}
    for com_corrente in (False, True):
        p, e, _t, tr = _com_tercas()
        if com_corrente:
            _por(e, cj.CORRENTES, base=tr.barras.values())
        alvo = next(b for b in e.barras_metalicas if b.id in tr.barras.values() and abs(b.inicio[0] - 3.0) < 1e-6 and min(b.inicio[1], b.fim[1]) == 0.0)
        fim, meio = alvo.fim, tuple((x + y) / 2 for x, y in zip(alvo.inicio, alvo.fim))
        rotula, alvo.fim, alvo.articulada_fim = alvo.articulada_fim, meio, False
        e.barras_metalicas.append(replace(alvo, id="emenda", nome="T-emenda", inicio=meio, fim=fim, articulada_inicio=False, articulada_fim=rotula))
        r = {q.elemento_id: q.flambagem for q in ve.verificar(p, e, pdm.portico_resolvido(p, e)).perfis}
        kl[com_corrente] = (r[alvo.id], r["emenda"])
    assert kl[False] == (pytest.approx((PASSO, PASSO)),) * 2
    assert kl[True] == (pytest.approx((PASSO, PASSO / 2)),) * 2


def test_terca_inteira_partida_num_no_dela_nao_e_emenda():
    """D-3730: com as mãos-francesas, a terça do beiral sobre a viga tem nós no meio, mas é uma barra só."""
    p, e, base, _ = _de_aco_cheio()
    _por(e, cj.COBERTURA, base=base)
    _por(e, cj.MAOS, base=base, cada=2)
    assert not [q.nome for q in ve.verificar(p, e, pdm.portico_resolvido(p, e)).perfis if q.motivo == ve.EMENDADA]


@pytest.mark.parametrize("mudanca, ys", [({"quantidade": 4}, [0.0, 5.0, 10.0, 15.0]), ({"afastamento": 4.0}, [0.0, 4.0, 8.0]), ({"quantidade": 2}, [0.0, 5.0])])
def test_tercas_correntes_e_maos_seguem_o_numero_e_o_passo_das_tesouras(mudanca, ys):
    """As macros se apoiam na primeira tesoura, que não muda: antes, elas ficavam nos pórticos antigos."""
    _p, e = _galpao()
    t = _tesoura(e, quantidade=3)
    superiores = [i for k, i in t.barras.items() if k.startswith("1|BS")]
    tercas = _por(e, cj.TERCAS, base=superiores)
    macros = [tercas, _por(e, cj.COBERTURA, base=superiores, vaos=cj.TODOS), _por(e, cj.CORRENTES, base=tercas.barras.values()), _por(e, cj.MAOS, base=superiores)]
    cm.aplicar(e, cj.lancar(e, replace(t, parametros={**t.parametros, **mudanca})))
    terca, cobertura, corrente, mao = (_das(e, next(c for c in e.conjuntos_metalicos if c.id == m.id)).values() for m in macros)
    for barras in (terca, cobertura):
        assert sorted({round(p[1], 3) for b in barras for p in (b.inicio, b.fim)}) == ys
    assert sorted({round(b.inicio[1], 3) for b in corrente if b.inicio[1] == b.fim[1]}) == [(a + b) / 2 for a, b in zip(ys, ys[1:])]
    assert sorted({round(b.fim[1], 3) for b in mao}) == ys


def test_uma_tesoura_so_nao_sustenta_as_tercas():
    _p, e, t, tr = _com_tercas()
    with pytest.raises(cm.ComandoRecusado, match=f"{tr.nome}: as terças precisam de dois pórticos"):
        cj.lancar(e, replace(t, parametros={**t.parametros, "quantidade": 1}))


def test_de_uma_para_varias_tesouras_as_barras_da_primeira_continuam_as_mesmas():
    _p, e = _galpao()
    t = _tesoura(e, quantidade=1)
    ids = set(t.barras.values())
    for n in (3, 1):
        cm.aplicar(e, cj.lancar(e, replace(e.conjuntos_metalicos[0], parametros={**t.parametros, "quantidade": n})))
        t = e.conjuntos_metalicos[0]
        assert ids <= set(t.barras.values()) and len(e.barras_metalicas) == n * len(ids)
