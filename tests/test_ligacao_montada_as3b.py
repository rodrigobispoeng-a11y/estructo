"""AS.3b: a ligação montada à mão guardada como modelo na biblioteca do escritório (pedido do Eng. Rodrigo de 25/12/2026).

As posições esperadas são contas à mão no galpão de teste: pilares HP 250 × 62,0 (d 246) a cada 6 m com as mesas para as vigas, e V1 e V2 W 310 × 38,7
(d 310, tw 5,8) com o topo a 4,000 e a 7,000 m. A mesa do pilar fica a 123 mm do eixo, e o eixo da viga, a 155 mm do topo dela. O outro oráculo são as
macros da MET.28, que já têm testes próprios: a chapa da macro, guardada como peça solta, tem de cair onde a mesma macro a põe noutro nó.
"""
from __future__ import annotations

import copy
import json
import math

import numpy as np
import pytest
from test_biblioteca_ligacoes_as3 import abrir, com_vista, nomes  # noqa: F401
from test_ligacoes_do_projeto_met29 import galpao as de_mesa
from test_macros_de_ligacao_met28 import caixa, fazer, galpao

from estructo.aco.ligacao_mef import LigacaoInvalida
from estructo.aplicacoes import ligacoes_da_biblioteca as lb
from estructo.geometria import ligacoes_metalicas as gl
from estructo.modelo import arquivo_provisorio as ap
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import biblioteca_ligacoes as bl
from estructo.modelo import comandos as cm
from estructo.modelo import ligacoes_iguais as lgi
from estructo.modelo import ligacoes_modelo as lgm
from estructo.modelo import pecas_soldadas as ps
from estructo_ui.janelas import biblioteca_ligacoes as bi

HP, W310 = "HP 250 × 62,0", "W 310 × 38,7"
Z = 3.845                                            # m, o eixo das vigas do mezanino


def ret(x0, x1, y0, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def montar(e, viga=None):
    """No P1, à mão: chapa de topo de 200 × 340 × 16 na mesa do pilar, quatro parafusos e, só do lado +y da viga, um console de 80 × 120 × 8 embaixo dela."""
    p1, viga = e.pilares[0], viga or e.pavimentos[1].vigas[0]
    topo = ps.ChapaMetalica("C1", origem=(0.123, 0.0, Z), u=(0.0, 1.0, 0.0), v=(0.0, 0.0, 1.0), contorno=ret(-0.1, 0.1, -0.17, 0.17), espessura=16.0,
                            posicao=ps.FRENTE)
    console = ps.ChapaMetalica("C2", origem=(0.139, 0.0029, Z), u=(1.0, 0.0, 0.0), v=(0.0, 1.0, 0.0), contorno=ret(0.0, 0.08, 0.0, 0.08), espessura=8.0,
                               posicao=ps.ATRAS, furos=[(0.04, 0.04, 14.0)])
    pf = ps.ParafusosMetalicos("PF1", lugares=[(0.123, y, Z + z) for y in (-0.05, 0.05) for z in (-0.1, 0.1)], direcao=(-1.0, 0.0, 0.0), diametro='7/8"',
                               classe="ASTM A490")
    e.chapas_metalicas += [topo, console]
    e.parafusos_metalicos.append(pf)
    e.soldas_metalicas += [ps.SoldaMetalica("S1", principal=viga.id, secundarias=[topo.id, console.id], perna=8.0),
                           ps.SoldaMetalica("S2", principal=topo.id, secundarias=[console.id], uniao=ps.OBRA, lados=ps.UM_LADO)]
    return topo, console, pf


@pytest.fixture
def g():
    g = de_mesa()
    g.topo, g.console, g.pf = montar(g.e)
    return g


def guardada(g, *pecas):
    return lb.da_montada(g.e, [x.id for x in pecas or (g.topo,)], "Obra antiga")


def repetir(n, d, *pecas, **valores):
    return fazer(n, lgm.MONTADA, *pecas, **{**lb.na_macro(d, {}), **valores})


def criada(n, x, chave):
    return next(o for c in ps.CAMPOS for o in getattr(n.e, c) if o.id == x.criadas[chave])


def meio(c):
    a, b = np.mean(c.contorno, axis=0)
    return c.ponto(a, b, sum(c.faixa) / 2)


def furos_de(grupo):
    return sorted(tuple(round(v, 4) for v in p) for p in grupo.lugares)


# --- o que se guarda --------------------------------------------------------------------------------------------------
def test_uma_chapa_traz_a_ligacao_inteira(g):
    solta = ps.ChapaMetalica("C9", origem=(0.123, 0.0, 6.0), u=(0.0, 1.0, 0.0), v=(0.0, 0.0, 1.0))        # de outro nó do mesmo pilar
    g.e.chapas_metalicas.append(solta)
    g.e.soldas_metalicas.append(ps.SoldaMetalica("S9", principal=g.e.pilares[0].id, secundarias=[solta.id]))
    d = guardada(g)
    m = d.parametros["modelo"]
    assert (d.tipo, d.perfis, d.obra, d.entrada) == (lgm.MONTADA, [HP, W310], "Obra antiga", {}) and d.nome == f"Montada à mão, {W310} em {HP}"
    assert (len(m["chapas"]), len(m["parafusos"]), len(m["soldas"]), m["lugar"]) == (2, 1, 2, "encontro")
    assert d.vista["contorno"] and len(d.vista["furos"]) == 4
    assert json.loads(json.dumps(d.parametros)) == d.parametros                             # vai e volta do arquivo igual
    assert guardada(g, g.pf).parametros == d.parametros == guardada(g, g.console, g.topo).parametros


def test_sem_chapa_ou_solta_no_ar_nao_se_guarda(g):
    with pytest.raises(LigacaoInvalida, match="escolha as chapas"):
        guardada(g, g.e.pilares[1])
    solta = ps.ChapaMetalica("C9", origem=(3.0, 2.0, 1.0))
    g.e.chapas_metalicas.append(solta)
    with pytest.raises(LigacaoInvalida, match="não estão presas"):
        guardada(g, solta)


def test_o_modelo_nao_muda_o_projeto(g):
    antes = copy.deepcopy(g.e)
    guardada(g)
    assert g.e == antes


# --- repetir ----------------------------------------------------------------------------------------------------------
def test_no_mesmo_no_de_outra_obra_sai_igual(g):
    n = de_mesa()
    [x] = repetir(n, guardada(g), n.e.pilares[0], n.e.pavimentos[1].vigas[0])
    for chave, c in (("C1", g.topo), ("C2", g.console)):
        nova = criada(n, x, chave)
        assert meio(nova) == pytest.approx(meio(c), abs=1e-6) and (nova.espessura, nova.aco, nova.furos) == (c.espessura, c.aco, c.furos)
    pf = criada(n, x, "PF1")
    assert furos_de(pf) == furos_de(g.pf) and (pf.diametro, pf.classe, pf.direcao) == ('7/8"', "ASTM A490", (-1.0, 0.0, 0.0))
    s1, s2 = criada(n, x, "S1"), criada(n, x, "S2")
    assert (s1.principal, s1.secundarias, s1.perna) == (n.e.pavimentos[1].vigas[0].id, [x.criadas["C1"], x.criadas["C2"]], 8.0)
    assert (s2.principal, s2.uniao, s2.lados) == (x.criadas["C1"], ps.OBRA, ps.UM_LADO)
    assert x.nome == "LM1" and x.pecas == [n.e.pilares[0].id, n.e.pavimentos[1].vigas[0].id]


@pytest.mark.parametrize("atravessa", (True, False))
def test_o_parafuso_que_atravessa_o_tubo_continua_atravessando(g, atravessa):
    """MET.9x: guardado e posto noutra obra, o grupo segue apertando as duas paredes; o comum segue comum."""
    g.pf.atravessa = atravessa
    d, n = guardada(g), de_mesa()
    [x] = repetir(n, d, n.e.pilares[0], n.e.pavimentos[1].vigas[0])
    assert [q.atravessa for q in n.e.parafusos_metalicos if q.id in x.criadas.values()] == [atravessa]


def test_na_outra_ponta_gira_meia_volta_e_nao_espelha(g):
    """No P3, em x = 12, a chapa fica do outro lado e o console, que estava em +y (2,9 + 40 mm), passa a −y. A face de cima dele continua no eixo da viga."""
    n = de_mesa()
    [x] = repetir(n, guardada(g), n.e.pilares[2], n.e.pavimentos[1].vigas[0])
    topo, console = criada(n, x, "C1"), criada(n, x, "C2")
    assert meio(topo) == pytest.approx((12.0 - 0.131, 0.0, Z), abs=1e-6)
    assert meio(console) == pytest.approx((12.0 - 0.179, -0.0429, Z - 0.004), abs=1e-6)
    assert furos_de(criada(n, x, "PF1")) == sorted((11.877, y, round(Z + z, 4)) for y in (-0.05, 0.05) for z in (-0.1, 0.1))
    assert criada(n, x, "PF1").direcao == (1.0, 0.0, 0.0)


def test_os_dois_lados_do_pilar_e_os_dois_pisos(g):
    """No pilar do meio a viga chega dos dois lados: duas vezes o detalhe. O pilar da cobertura acaba no topo da viga, e o detalhe cabe assim mesmo."""
    d, n = guardada(g), de_mesa()
    todas = [*n.e.pilares, *(v for p in n.e.pavimentos for v in p.vigas)]
    feitas = repetir(n, d, *todas)
    assert len(feitas) == 12                                                                # 6 pilares × 2 pisos
    assert len(n.e.chapas_metalicas) == 2 * 16                                              # 2 vigas × 2 pisos × 4 pontas
    xs = sorted({round(meio(c)[0], 3) for c in n.e.chapas_metalicas if c.espessura == 16.0})
    assert xs == [0.131, 5.869, 6.131, 11.869]
    assert {round(meio(c)[2], 3) for c in n.e.chapas_metalicas if c.espessura == 16.0} == {Z, 6.845}


@pytest.mark.parametrize("graus", [30.0, 90.0, 200.0])
def test_num_edificio_girado(g, graus):
    n, a = de_mesa(), math.radians(graus)

    def gira(x, y):
        return x * math.cos(a) - y * math.sin(a) + 3.0, x * math.sin(a) + y * math.cos(a) - 7.0
    for p in n.e.pilares:
        p.x, p.y = gira(p.x, p.y)
        p.angulo += a
    for v in (v for q in n.e.pavimentos for v in q.vigas):
        v.pontos = [gira(*p) for p in v.pontos]
    [x] = repetir(n, guardada(g), n.e.pilares[0], n.e.pavimentos[1].vigas[0])
    for chave, c in (("C1", g.topo), ("C2", g.console)):
        q = meio(c)
        assert meio(criada(n, x, chave)) == pytest.approx((*gira(*q[:2]), q[2]), abs=1e-5)


def test_espelhada_quando_a_barra_vem_do_outro_lado():
    """A chapa de nó de uma cantoneira, que não gira sobre si mesma: na diagonal simétrica, o único jeito é o espelho. A frente da chapa passa a ser o outro lado."""
    def diagonal(e, x, para):
        # cantoneira com o eixo no plano do pilar e as abas espelhadas
        b = bm.BarraMetalica(f"D{len(e.barras_metalicas) + 1}", inicio=(x, 0.0, 1.0), fim=(x + 3.0 * para, 0.0, 4.0), perfil='L 3" × 1/4"', funcao="Contraventamento",
                             angulo=0.0 if para > 0 else math.pi / 2)
        e.barras_metalicas.append(b)
        return b
    g = de_mesa()
    b = diagonal(g.e, 0.0, 1)
    from estructo.geometria.pecas_de_aco import prismas
    [q] = prismas(g.e, {b.id})
    n = de_mesa()
    c = diagonal(n.e, 12.0, -1)
    [w] = prismas(n.e, {c.id})
    abas = [{(round(abs(v[0] - x0), 4), round(v[1], 4), round(v[2], 4)) for v in p.faces[0]} for p, x0 in ((q, 0.0), (w, 12.0))]
    if abas[0] != abas[1]:                                                                  # o giro que espelha a cantoneira, achado pela seção
        for k in range(1, 4):
            c.angulo = k * math.pi / 2
            [w] = prismas(n.e, {c.id})
            if abas[0] == {(round(abs(v[0] - 12.0), 4), round(v[1], 4), round(v[2], 4)) for v in w.faces[0]}:
                break
        else:
            pytest.fail("a cantoneira espelhada não existe")
    y = max(v[1] for v in q.faces[0])                                                       # a face de fora da aba no plano do pórtico
    chapa = ps.ChapaMetalica("C1", origem=(0.123, y, 1.1), u=(1.0, 0.0, 0.0), v=(0.0, 0.0, 1.0), contorno=ret(0.0, 0.3, 0.0, 0.4), espessura=8.0, posicao=ps.ATRAS)
    g.e.chapas_metalicas.append(chapa)
    assert chapa.normal == (0.0, -1.0, 0.0)                                                 # atrás dela é +y, fora da barra
    g.e.soldas_metalicas.append(ps.SoldaMetalica("S1", principal=chapa.id, secundarias=[b.id, g.e.pilares[0].id]))
    [x] = repetir(n, lb.da_montada(g.e, [chapa.id]), n.e.pilares[2], c)
    nova = criada(n, x, "C1")
    assert meio(nova) == pytest.approx((12.0 - 0.273, y + 0.004, 1.3), abs=1e-5)
    assert nova.posicao == ps.FRENTE and nova.normal == pytest.approx((0.0, 1.0, 0.0))


@pytest.mark.parametrize("tipo, origem, destino", [(lgm.TOPO, ("v1", "p1"), ("v2", "p6")), (lgm.SIMPLES, ("v1", "p1"), ("v2", "p4")), (lgm.SIMPLES, ("v3", "v1"), ("v3", "v2")),
                                                   (lgm.BASE, ("p1",), ("p5",))])
def test_a_da_macro_guardada_como_pecas_soltas_cai_onde_a_macro_a_poria(tipo, origem, destino):
    """Com o corte da ponta da viga: a chapa, os parafusos e a ponta do perfil da obra nova têm de coincidir com os da macro no mesmo nó."""
    def pecas(g, quais):
        por = {"v1": g.v1, "v2": g.v2, "v3": g.v3, **{f"p{k + 1}": p for k, p in enumerate(g.e.pilares)}}
        return [por[q] for q in quais]
    g = galpao()
    [x] = fazer(g, tipo, *pecas(g, origem))
    d = lb.da_montada(g.e, list(x.criadas.values()))
    a, b = galpao(), galpao()
    [y], [z] = fazer(a, tipo, *pecas(a, destino)), repetir(b, d, *pecas(b, destino))
    assert len(y.criadas) == len(z.criadas) and len(y.cortes) == len(z.cortes)

    def nuvem(g):
        # do outro lado da viga a chapa simples pode sair espelhada: a macro e o giro não escolhem a mesma face da alma
        eixo = pecas(g, destino)[0].pontos[0][0 if destino[0] == "v3" else 1] if tipo == lgm.SIMPLES else None
        k = 0 if destino[0] == "v3" else 1
        pontos = [c.ponto(*q, z) for c in g.e.chapas_metalicas for q in c.contorno for z in c.faixa] + [p for s in g.e.parafusos_metalicos for p in s.lugares]
        return sorted(tuple(round(abs(v - eixo) if eixo is not None and i == k else v, 4) for i, v in enumerate(p)) for p in pontos)
    assert np.array(nuvem(b)) == pytest.approx(np.array(nuvem(a)), abs=2e-4)
    assert caixa(b, pecas(b, destino)[0]) == pytest.approx(caixa(a, pecas(a, destino)[0]), abs=1e-5)


# --- o que é comum a duas ligações, e o lado em que cada uma fica (revisão de 26/12/2026) ------------------------------
def com_enrijecedores(g):
    """Mais um par de chapas entre as mesas do pilar, na altura da mesa de cima da viga: serve às vigas dos dois lados."""
    p1 = g.e.pilares[0]
    for nome, y0, y1 in (("E1", 0.006, 0.12), ("E2", -0.12, -0.006)):
        c = ps.ChapaMetalica(nome, origem=(0.0, 0.0, Z + 0.15), u=(1.0, 0.0, 0.0), v=(0.0, 1.0, 0.0), contorno=ret(-0.11, 0.11, y0, y1), espessura=9.5, posicao=ps.CENTRADA)
        g.e.chapas_metalicas.append(c)
        g.e.soldas_metalicas.append(ps.SoldaMetalica("S" + nome, principal=p1.id, secundarias=[c.id]))
    return guardada(g, *g.e.chapas_metalicas)


def lugares_das_chapas(e):
    return sorted(tuple(round(float(v), 3) + 0.0 for v in meio(c)) for c in e.chapas_metalicas)


# no P2 (x = 6): duas chapas de topo, dois consoles e um par de enrijecedores; as contas são as do P1, com o lado de lá em meia volta
NO_P2 = sorted([(6.131, 0.0, 3.845), (5.869, 0.0, 3.845), (6.179, 0.043, 3.841), (5.821, -0.043, 3.841), (6.0, 0.063, 3.995), (6.0, -0.063, 3.995)])


def test_o_enrijecedor_do_pilar_e_um_so_para_as_duas_vigas(g):
    d, n = com_enrijecedores(g), de_mesa()
    repetir(n, d, n.e.pilares[1], n.e.pavimentos[1].vigas[0])                               # a viga contínua: uma ligação, dois lados
    assert lugares_das_chapas(n.e) == NO_P2
    assert sum(n.e.pilares[1].id == s.principal for s in n.e.soldas_metalicas) == 2


def duas_vigas():
    """A viga do mezanino partida no P2: (obra, P2, VA de 0 a 6 m, VB de 6 a 12 m)."""
    n = de_mesa()
    pav, p2 = n.e.pavimentos[1], n.e.pilares[1]
    va, vb = (copy.deepcopy(pav.vigas[0]) for _ in range(2))
    va.id, va.nome, va.pontos = "va", "VA", [(0.0, 0.0), (6.0, 0.0)]
    vb.id, vb.nome, vb.pontos = "vb", "VB", [(6.0, 0.0), (12.0, 0.0)]
    pav.vigas[0:1] = [va, vb]
    return n, p2, va, vb


def soldas_por_chapa(e):
    """{lugar da chapa: os perfis soldados nela, em ordem}: a solda repetida apareceria duas vezes."""
    lugar = {c.id: tuple(round(float(v), 3) + 0.0 for v in meio(c)) for c in e.chapas_metalicas}
    saida = {}
    for s in e.soldas_metalicas:
        assert all(i in lugar or i in ps.pecas(e) for i in s.ids)
        for i in s.secundarias:
            for a, b in ((s.principal, i), (i, s.principal)):
                if a in lugar and b not in lugar:
                    saida.setdefault(lugar[a], []).append(b)
    return {k: sorted(v) for k, v in saida.items()}


@pytest.mark.parametrize("juntas", [False, True])
def test_cada_viga_se_solda_na_chapa_comum_e_o_pilar_uma_vez_so(g, juntas):
    com_enrijecedores(g)
    g.e.soldas_metalicas.append(ps.SoldaMetalica("SV", principal=g.e.pavimentos[1].vigas[0].id, secundarias=[c.id for c in g.e.chapas_metalicas[2:]]))
    d, (n, p2, va, vb) = guardada(g, *g.e.chapas_metalicas), duas_vigas()
    for vez in ([va, vb],) if juntas else ([va], [vb]):
        repetir(n, d, p2, *vez)
    soldas = soldas_por_chapa(n.e)
    assert soldas[6.0, 0.063, 3.995] == soldas[6.0, -0.063, 3.995] == sorted(["va", "vb", p2.id])
    assert not lgm.mexidas(n.e, {x.id for x in n.e.ligacoes_metalicas})
    assert not gl.candidatas(n.e, lgm.MONTADA, [p2.id, va.id, vb.id], lb.na_macro(d, {}))


@pytest.mark.parametrize("como", ["copiar", "espelhar", "mover"])
@pytest.mark.parametrize("comum_manda", [False, True])
def test_o_pilar_com_uma_so_das_vigas_leva_a_ligacao_inteira(g, como, comum_manda):
    """A 20 m, a ligação da VB, que usava os enrijecedores da VA e está soldada neles, passa a ter os seus."""
    com_enrijecedores(g)
    a, b = (g.topo.id, g.e.chapas_metalicas[2].id)[::-1 if comum_manda else 1]
    g.e.soldas_metalicas.append(ps.SoldaMetalica("SX", principal=a, secundarias=[b]))
    d, (n, p2, va, vb) = guardada(g, *g.e.chapas_metalicas), duas_vigas()
    repetir(n, d, p2, va)
    repetir(n, d, p2, vb)
    ids = [p2.id, vb.id]
    ids += lgm.inteiras(n.e, ids)
    dif = {"copiar": lambda: cm.copiar(n.e, ids, 0.0, 20.0), "mover": lambda: cm.mover(n.e, ids, 0.0, 20.0),
           "espelhar": lambda: cm.espelhar(n.e, ids, (0.0, 10.0), (5.0, 10.0))}[como]()
    n.h.executar(lgm.ajustar_ligacoes(n.e, dif))
    s = -1.0 if como == "espelhar" else 1.0
    la = sorted((x, round(20.0 + s * y, 3), z) for x, y, z in NO_P2 if x >= 6.0)
    assert sorted(q for q in lugares_das_chapas(n.e) if q[1] > 10.0) == la
    if como != "mover":
        assert [q for q in lugares_das_chapas(n.e) if q[1] < 10.0] == NO_P2
    ha = {o.id for campo in ps.CAMPOS for o in getattr(n.e, campo)} | set(ps.pecas(n.e))
    assert all(ha.issuperset(q.ids) for q in n.e.soldas_metalicas) and all(ha.issuperset(x.criadas.values()) for x in n.e.ligacoes_metalicas)
    longe = {c.id for c in n.e.chapas_metalicas if meio(c)[1] > 10.0}
    assert not any(0 < len(longe.intersection(q.ids)) < len({c.id for c in n.e.chapas_metalicas}.intersection(q.ids)) for q in n.e.soldas_metalicas)
    n.h.desfazer()
    assert lugares_das_chapas(n.e) == NO_P2


@pytest.mark.parametrize("como", ["mover", "copiar"])
def test_a_ligacao_so_de_chapas_comuns_passa_a_ter_as_suas(como):
    """Um diafragma de 700 × 700 × 12,5 passante num pilar, soldado nele e nas vigas de cima: a da segunda viga só tem a solda. Movida sem a primeira, cria a chapa."""
    def no(*lados):
        n = de_mesa()
        pilar = bm.BarraMetalica("PT", inicio=(30.0, 0.0, 0.0), fim=(30.0, 0.0, 6.0), perfil=HP, funcao="Pilar")
        vigas = [bm.BarraMetalica(f"V{k}", inicio=(30.0 + 0.25 * x, 0.0, 3.0), fim=(30.0 + 4.0 * x, 0.0, 3.0), perfil=W310, funcao="Terça") for k, x in enumerate(lados)]
        n.e.barras_metalicas = [pilar, *vigas]
        return n, pilar, vigas
    from estructo.geometria.pecas_de_aco import prismas
    o, pilar, [v] = no(1)
    z = max(p[2] for q in prismas(o.e, {v.id}) for p in q.faces[0])
    c = ps.ChapaMetalica("D1", origem=(30.0, 0.0, z), u=(1.0, 0.0, 0.0), v=(0.0, 1.0, 0.0), contorno=ret(-0.35, 0.35, -0.35, 0.35), espessura=12.5, posicao=ps.FRENTE)
    o.e.chapas_metalicas.append(c)
    o.e.soldas_metalicas += [ps.SoldaMetalica("S1", principal=pilar.id, secundarias=[c.id]), ps.SoldaMetalica("S2", principal=v.id, secundarias=[c.id])]
    n, pilar, (v0, v1) = no(1, -1)
    d = lb.da_montada(o.e, [c.id])
    [x] = repetir(n, d, pilar, v0)
    [y] = repetir(n, d, pilar, v1)
    assert (set(x.criadas), set(y.criadas), y.comuns) == ({"C1", "S1", "S2"}, {"S2"}, [x.criadas["C1"]])
    ids = [pilar.id, v1.id]
    n.h.executar(lgm.ajustar_ligacoes(n.e, getattr(cm, como)(n.e, ids + list(lgm.inteiras(n.e, ids)), 0.0, 20.0)))
    y = n.e.ligacoes_metalicas[-1]
    assert set(y.criadas) == {"C1", "S1", "S2"} and not y.comuns and not y.problema
    assert sorted(round(float(meio(q)[1]), 3) for q in n.e.chapas_metalicas) == ([20.0] if como == "mover" else [0.0, 20.0])


def test_o_ajuste_a_mao_fica_quando_nada_saiu_do_lugar(g):
    """A chapa engrossada no painel não se desfaz por mexer nela, numa chapa alheia, nem por mover ou copiar o nó inteiro."""
    d, (n, p2, va, vb) = com_enrijecedores(g), duas_vigas()
    solta = ps.ChapaMetalica("CX", origem=(50.0, 0.0, 0.0))
    n.e.chapas_metalicas.append(solta)
    [x] = repetir(n, d, p2, va)
    [y] = repetir(n, d, p2, vb)
    assert not x.comuns and sorted(y.comuns) == sorted((x.criadas["C3"], x.criadas["C4"]))

    def faz(dif):
        n.h.executar(lgm.ajustar_ligacoes(n.e, dif))

    def espessuras():
        return sorted(c.espessura for c in n.e.chapas_metalicas if c.espessura > 20.0)
    faz(cm.alterar(n.e, y.criadas["C1"], espessura=25.0))
    faz(cm.alterar(n.e, x.criadas["C2"], espessura=22.4))
    assert espessuras() == [22.4, 25.0]
    faz(cm.alterar(n.e, solta.id, espessura=12.5))
    faz(cm.apagar(n.e, [solta.id]))
    assert espessuras() == [22.4, 25.0]
    ids = [p2.id, va.id, vb.id]
    ids += lgm.inteiras(n.e, ids)
    faz(cm.mover(n.e, ids, 0.0, 20.0))
    faz(cm.copiar(n.e, ids, 0.0, 20.0))
    assert espessuras() == [22.4, 22.4, 25.0, 25.0] and len(n.e.chapas_metalicas) == 12
    novas = n.e.ligacoes_metalicas[-2:]
    assert sorted(novas[1].comuns) == sorted((novas[0].criadas["C3"], novas[0].criadas["C4"]))


def test_duas_vigas_no_mesmo_pilar_dividem_os_enrijecedores(g):
    d, (n, p2, va, vb) = com_enrijecedores(g), duas_vigas()
    [x] = repetir(n, d, p2, va)
    [y] = repetir(n, d, p2, vb)
    assert (len(x.criadas), len(y.criadas)) == (4 + 1 + 4, 2 + 1 + 2) and lugares_das_chapas(n.e) == NO_P2
    n.h.executar(lgm.ajustar_ligacoes(n.e, cm.alterar(n.e, "va", dfs=0.05)))                # refeitas juntas: a VA baixa, com o par dela, e a VB põe o seu
    assert len(n.e.chapas_metalicas) == 8
    n.h.desfazer()
    assert lugares_das_chapas(n.e) == NO_P2
    n.h.executar(lgm.ajustar_ligacoes(n.e, cm.apagar(n.e, [x.id, *x.criadas.values()])))    # sem a dona, a outra passa a ter os enrijecedores
    assert len(n.e.ligacoes_metalicas) == 1 and lugares_das_chapas(n.e) == [q for q in NO_P2 if q[0] >= 6.0]


def test_a_solda_pega_a_chapa_que_a_outra_ligacao_ja_pos(g):
    """A mesma chapa de topo com o console noutra obra em que a chapa de topo já existe, solta: só o console se cria, soldado nela."""
    d, n = guardada(g), de_mesa()
    ja = copy.deepcopy(g.topo)
    n.e.chapas_metalicas.append(ja)
    [x] = repetir(n, d, n.e.pilares[0], n.e.pavimentos[1].vigas[0])
    assert set(x.criadas) == {"C2", "PF1", "S1", "S2"} and len(n.e.chapas_metalicas) == 2
    assert (criada(n, x, "S2").principal, criada(n, x, "S2").secundarias) == (ja.id, [x.criadas["C2"]])


@pytest.mark.parametrize("a, b, x, y", [((0.0, 10.0), (5.0, 10.0), 0.179, 19.9571), ((20.0, -5.0), (20.0, 5.0), 39.821, 0.0429)])
def test_a_espelhada_com_o_edificio_continua_do_lado_em_que_esta(g, a, b, x, y):
    """Espelhado, o console fica do outro lado da alma; a viga baixa 50 mm e só o z muda. Sem espelho também caberia, mas não é o que está lá."""
    n = de_mesa()
    v = n.e.pavimentos[1].vigas[0]
    repetir(n, guardada(g), n.e.pilares[0], v)
    ids = [*(p.id for p in n.e.pilares[:3]), v.id]
    n.h.executar(cm.espelhar(n.e, ids + list(lgm.inteiras(n.e, ids)), a, b))
    nova = n.e.ligacoes_metalicas[-1]
    n.h.executar(lgm.ajustar_ligacoes(n.e, cm.alterar(n.e, nova.pecas[1], dfs=0.05)))
    nova = n.e.ligacoes_metalicas[-1]
    assert not nova.problema and meio(criada(n, nova, "C2")) == pytest.approx((x, y, Z - 0.004 - 0.05), abs=1e-5)


def topo_que_sobe(g):
    """Chapa de topo que passa 100 mm do topo da viga, com parafusos até 220 mm acima do eixo dela."""
    v = g.e.pavimentos[1].vigas[0]
    c = ps.ChapaMetalica("C1", origem=(0.123, 0.0, Z), u=(0.0, 1.0, 0.0), v=(0.0, 0.0, 1.0), contorno=ret(-0.1, 0.1, -0.17, 0.27), espessura=16.0, posicao=ps.FRENTE)
    g.e.chapas_metalicas.append(c)
    g.e.parafusos_metalicos.append(ps.ParafusosMetalicos("PF1", lugares=[(0.123, y, Z + z) for y in (-0.05, 0.05) for z in (-0.1, 0.1, 0.22)], direcao=(-1.0, 0.0, 0.0)))
    g.e.soldas_metalicas.append(ps.SoldaMetalica("S1", principal=v.id, secundarias=[c.id]))
    return lb.da_montada(g.e, [c.id])


def test_so_de_cabeca_para_baixo_avisa_e_nunca_entra_junto_das_de_pe():
    """Na cobertura o pilar acaba no topo da viga: de pé, os parafusos de cima ficariam no ar. Com o mezanino escolhido também, a cobertura fica de fora."""
    d, n = topo_que_sobe(de_mesa()), de_mesa()
    feitas = repetir(n, d, *n.e.pilares, *(v for p in n.e.pavimentos for v in p.vigas))
    assert len(feitas) == 6 and {round(meio(c)[2], 3) for c in n.e.chapas_metalicas} == {Z + 0.05}
    [x] = gl.candidatas(n.e, lgm.MONTADA, [n.e.pilares[0].id, n.e.pavimentos[2].vigas[0].id], lb.na_macro(d, {}))
    feito = gl.gerar(n.e, x)
    assert any("cabeça para baixo" in a for a in feito.avisos) and meio(feito.chapas["C1"])[2] == pytest.approx(6.845 - 0.05, abs=1e-6)


def test_o_pilar_que_muda_de_perfil_atras_dos_parafusos_e_recusado():
    """Lance de cima mais leve a partir do piso (4,00 m), com os parafusos de cima a 4,065 m; para baixo, um segundo jogo não deixa a chapa virar."""
    g = de_mesa()
    topo_que_sobe(g)
    g.e.chapas_metalicas[0].contorno = ret(-0.1, 0.1, -0.35, 0.27)
    g.e.parafusos_metalicos[0].lugares += [(0.123, y, Z - 0.3) for y in (-0.05, 0.05)]
    d, n = lb.da_montada(g.e, [g.e.chapas_metalicas[0].id]), de_mesa()
    n.e.pilares[0].lances[1].perfil = "HP 200 × 53,0"
    assert _recusa(n, d, n.e.pilares[0], n.e.pavimentos[1].vigas[0]) == "o perfil muda dentro da ligação"
    g.e.pilares[0].lances[1].perfil = "HP 200 × 53,0"
    with pytest.raises(LigacaoInvalida, match="P1 muda de perfil"):
        lb.da_montada(g.e, [g.e.chapas_metalicas[0].id])


def cruzadas(calco: float, de_cima: str = W310):
    """Duas barras em cruz, a de cima com o eixo a meia altura de cada uma mais o calço (m)."""
    n = de_mesa()
    a = bm.BarraMetalica("B1", inicio=(20.0, 0.0, 2.0), fim=(26.0, 0.0, 2.0), perfil=W310, funcao="Terça")
    b = bm.BarraMetalica("B2", inicio=(23.0, -3.0, 3.0), fim=(23.0, 3.0, 3.0), perfil=de_cima, funcao="Terça")
    n.e.barras_metalicas = [a, b]
    from estructo.geometria.pecas_de_aco import prismas
    face = max(v[2] for q in prismas(n.e, {a.id}) for v in q.faces[0])
    z = 3.0 - min(v[2] for q in prismas(n.e, {b.id}) for v in q.faces[0]) + face + calco
    b.inicio, b.fim = (23.0, -3.0, z), (23.0, 3.0, z)
    return n, a, b, face


def test_dois_perfis_iguais_em_cruz_dao_um_calco_so():
    n, a, b, face = cruzadas(0.0127)
    c = ps.ChapaMetalica("C1", origem=(23.0, 0.0, face), u=(1.0, 0.0, 0.0), v=(0.0, 1.0, 0.0), contorno=ret(-0.08, 0.08, -0.08, 0.08), espessura=12.7, posicao=ps.FRENTE)
    n.e.chapas_metalicas.append(c)
    n.e.parafusos_metalicos.append(ps.ParafusosMetalicos("PF1", lugares=[(23.0 + x, y, face) for x in (-0.05, 0.05) for y in (-0.05, 0.05)], direcao=(0.0, 0.0, -1.0)))
    d = lb.da_montada(n.e, [c.id])
    m, a, b, _face = cruzadas(0.0127)
    [x] = repetir(m, d, a, b)
    assert [meio(q) for q in m.e.chapas_metalicas] == [pytest.approx((23.0, 0.0, face + 0.00635), abs=1e-6)] and len(m.e.parafusos_metalicos[0].lugares) == 4


def test_so_parafusos_no_proprio_no_ja_esta_la():
    n, a, b, face = cruzadas(0.0, "W 200 × 15,0")
    n.e.parafusos_metalicos.append(ps.ParafusosMetalicos("PF1", lugares=[(23.0 + x, y, face) for x in (-0.03, 0.03) for y in (-0.05, 0.05)], direcao=(0.0, 0.0, -1.0)))
    d = lb.da_montada(n.e, [n.e.parafusos_metalicos[0].id])
    assert _recusa(n, d, a, b) == "estas peças já têm esta ligação, montada à mão"
    m, a, b, _face = cruzadas(0.0, "W 200 × 15,0")
    [x] = repetir(m, d, a, b)
    assert furos_de(m.e.parafusos_metalicos[0]) == furos_de(n.e.parafusos_metalicos[0])


@pytest.mark.parametrize("ponta, cabe", [(-0.62, "continua além"), (-0.59, ""), (0.34, ""), (0.36, "acaba antes")])
def test_ate_quanto_a_ponta_se_corta_e_se_estica(ponta, cabe):
    """`ponta`: m da face da chapa, a 139 mm do eixo do pilar, até onde a barra foi lançada. Cabendo, ela acaba na chapa."""
    def cena(x):
        m = de_mesa()
        b = bm.BarraMetalica("B1", inicio=(0.139 + x, 0.0, 2.0), fim=(4.0, 0.0, 2.0), perfil=W310, funcao="Terça")
        m.e.barras_metalicas = [b]
        return m, b
    m, b = cena(0.0)
    c = ps.ChapaMetalica("C1", origem=(0.123, 0.0, 2.0), u=(0.0, 1.0, 0.0), v=(0.0, 0.0, 1.0), contorno=ret(-0.1, 0.1, -0.17, 0.17), espessura=16.0, posicao=ps.FRENTE)
    m.e.chapas_metalicas.append(c)
    m.e.soldas_metalicas.append(ps.SoldaMetalica("S1", principal=b.id, secundarias=[c.id]))
    m.e.parafusos_metalicos.append(ps.ParafusosMetalicos("PF1", lugares=[(0.123, y, 2.0 + z) for y in (-0.05, 0.05) for z in (-0.1, 0.1)], direcao=(-1.0, 0.0, 0.0)))
    d = lb.da_montada(m.e, [c.id])
    n, b = cena(ponta)
    if cabe:
        assert cabe in _recusa(n, d, n.e.pilares[0], b)
    else:
        repetir(n, d, n.e.pilares[0], b)
        assert caixa(n, b)[0] == pytest.approx(0.139, abs=1e-5)


# --- numa peça só -----------------------------------------------------------------------------------------------------
def test_no_meio_da_peca_a_posicao_se_escolhe():
    g = de_mesa()
    v = g.e.pavimentos[1].vigas[0]
    olhal = ps.ChapaMetalica("C1", origem=(2.0, 0.0, 4.0), u=(1.0, 0.0, 0.0), v=(0.0, 0.0, 1.0), contorno=ret(-0.05, 0.05, 0.0, 0.1), espessura=12.5, furos=[(0.0, 0.05, 32.0)])
    g.e.chapas_metalicas.append(olhal)
    g.e.soldas_metalicas.append(ps.SoldaMetalica("S1", principal=v.id, secundarias=[olhal.id]))
    d = lb.da_montada(g.e, [olhal.id])
    assert d.parametros["modelo"]["lugar"] == "meio" and d.perfis == [W310]
    n = de_mesa()
    [x] = repetir(n, d, n.e.pavimentos[1].vigas[0], posicao=1500.0)                         # a viga começa na mesa do pilar, a 123 mm
    assert meio(criada(n, x, "C1")) == pytest.approx((1.623, 0.0, 4.05), abs=1e-6)
    [y] = repetir(n, d, n.e.pavimentos[1].vigas[1])                                         # sem posição, no meio do vão de 6 m
    assert meio(criada(n, y, "C1"))[0] == pytest.approx(3.0, abs=1e-6)
    [z] = repetir(n, d, n.e.pavimentos[1].vigas[0], posicao=3000.0)                         # outra na mesma viga, noutro lugar
    assert z.nome == "LM3" and not gl.candidatas(n.e, lgm.MONTADA, [x.pecas[0]], {**z.parametros})


def test_na_ponta_da_viga_uma_ligacao_em_cada_ponta():
    g = de_mesa()
    v = g.e.pavimentos[1].vigas[0]
    c = ps.ChapaMetalica("C1", origem=(0.15, 0.0, 4.0), u=(1.0, 0.0, 0.0), v=(0.0, 0.0, 1.0), contorno=ret(0.0, 0.1, 0.0, 0.1), espessura=8.0)
    g.e.chapas_metalicas.append(c)
    g.e.soldas_metalicas.append(ps.SoldaMetalica("S1", principal=v.id, secundarias=[c.id]))
    d, n = lb.da_montada(g.e, [c.id]), de_mesa()
    assert d.parametros["modelo"]["lugar"] == "ponta"
    feitas = repetir(n, d, n.e.pavimentos[1].vigas[0])
    assert [x.parametros["ponta"] for x in feitas] == [lgm.NO_INICIO, lgm.NO_FIM]
    assert [round(meio(criada(n, x, "C1"))[0], 4) for x in feitas] == [0.2, 11.8]
    assert {round(meio(criada(n, x, "C1"))[2], 4) for x in feitas} == {4.05}               # em cima nas duas


# --- o que não cabe ---------------------------------------------------------------------------------------------------
def _recusa(n, d, *pecas):
    [x] = gl.candidatas(n.e, lgm.MONTADA, [p.id for p in pecas], lb.na_macro(d, {}))
    with pytest.raises(lgm.LigacaoInvalida) as erro:
        gl.gerar(n.e, x)
    return str(erro.value)


def test_o_que_nao_confere_e_recusado_com_o_motivo(g):
    d = guardada(g)
    n = de_mesa()
    p, v = n.e.pilares[0], n.e.pavimentos[1].vigas[0]
    assert _recusa(n, d, p) == f"falta escolher {W310}"
    v.excentricidade = 0.002
    v.pontos = [(0.0, 0.002), (12.0, 0.002)]                                                # 2 mm fora do eixo do pilar
    assert "não se encontram" in _recusa(n, d, p, v)
    v.pontos, v.excentricidade = [(0.0, 0.0), (6.0, 0.0), (12.0, 0.0)], 0.0
    p.angulo = 0.0                                                                          # a alma para a viga, e não a mesa
    assert "não se encontram" in _recusa(n, d, p, v)
    p.angulo = math.pi / 2
    v.perfil = "W 310 × 44,5"
    assert _recusa(n, d, p, v) == f"falta escolher {W310}"


def test_a_viga_mais_baixa_que_o_pilar_muda_a_altura_mas_nao_o_detalhe(g):
    """O nó é o encontro dos eixos: a viga rebaixada 300 mm leva a ligação com ela, desde que o pilar siga atrás dos parafusos."""
    n = de_mesa()
    v = n.e.pavimentos[1].vigas[0]
    v.dfs = 0.30
    [x] = repetir(n, guardada(g), n.e.pilares[0], v)
    assert meio(criada(n, x, "C1"))[2] == pytest.approx(Z - 0.30, abs=1e-6)


def test_modelo_estragado_e_recusa(g):
    d = guardada(g)
    n = de_mesa()
    ids = [n.e.pilares[0].id, n.e.pavimentos[1].vigas[0].id]
    for estraga in (lambda m: m.pop("pecas"), lambda m: m["pecas"][0].update(o="x"), lambda m: m["chapas"]["C1"].pop("u"), lambda m: m["chapas"]["C1"].update(espessura=0.0),
                    lambda m: m["parafusos"]["PF1"].update(diametro="5 mm"), lambda m: m.update(lugar=[]), lambda m: m["parafusos"]["PF1"].update(classe=3),
                    lambda m: m["chapas"]["C1"].update(espessura=math.inf), lambda m: m["pecas"][0].update(perfil=["x"]), lambda m: m["soldas"]["S1"].update(principal="C7")):
        m = copy.deepcopy(d.parametros["modelo"])
        estraga(m)
        with pytest.raises(lgm.LigacaoInvalida):
            gl.gerar(n.e, lgm.LigacaoMetalica("LM1", lgm.MONTADA, ids, {"modelo": m}))
        e = copy.deepcopy(d)
        e.parametros = {"modelo": m}
        assert bi.descrever(e)
        assert isinstance(lb.montadas(n.e, bl.Biblioteca([e, d]), ids), list)
    with pytest.raises(lgm.LigacaoInvalida):
        lgm.conferir(lgm.MONTADA, {"modelo": "x"})


def test_nao_entra_por_cima_da_que_ja_esta_la(g):
    d = guardada(g)
    p, v = g.e.pilares[0], g.e.pavimentos[1].vigas[0]
    assert _recusa(g, d, p, v) == "estas peças já têm esta ligação, montada à mão"
    [x] = repetir(g, d, g.e.pilares[1], v)
    assert not gl.candidatas(g.e, lgm.MONTADA, x.pecas, lb.na_macro(d, {}))


def test_peca_quebrada_ou_dupla_cantoneira_nao_se_guarda(g):
    from estructo.modelo import perfis_metalicos as pm
    dupla = next(n for n, p in pm.catalogo().items() if p.forma == "2L")
    b = bm.BarraMetalica("D1", inicio=(0.0, 0.0, 1.0), fim=(3.0, 0.0, 4.0), perfil=dupla, funcao="Contraventamento")
    c = ps.ChapaMetalica("C9", origem=(1.0, 0.0, 2.0), u=(1.0, 0.0, 0.0), v=(0.0, 0.0, 1.0))
    g.e.barras_metalicas.append(b)
    g.e.chapas_metalicas.append(c)
    g.e.soldas_metalicas.append(ps.SoldaMetalica("S9", principal=b.id, secundarias=[c.id]))
    with pytest.raises(LigacaoInvalida, match="D1 é dupla cantoneira"):
        guardada(g, c)
    v = g.e.pavimentos[1].vigas[0]
    v.pontos = [(0.0, 0.0), (6.0, 1.0), (12.0, 0.0)]
    with pytest.raises(LigacaoInvalida, match="V1"):
        guardada(g)


# --- depois de criada -------------------------------------------------------------------------------------------------
def test_segue_as_pecas_e_diz_quando_deixa_de_caber(g):
    n = de_mesa()
    p, v = n.e.pilares[0], n.e.pavimentos[1].vigas[0]
    [x] = repetir(n, guardada(g), p, v)
    n.h.executar(lgm.ajustar_ligacoes(n.e, cm.alterar(n.e, v.id, dfs=0.10)))
    [x] = n.e.ligacoes_metalicas
    assert not x.problema and meio(criada(n, x, "C1"))[2] == pytest.approx(Z - 0.10, abs=1e-6)
    n.h.executar(lgm.ajustar_ligacoes(n.e, cm.alterar(n.e, v.id, perfil="W 310 × 44,5")))
    [x] = n.e.ligacoes_metalicas
    assert W310 in x.problema and not n.e.chapas_metalicas
    n.h.desfazer()
    assert not n.e.ligacoes_metalicas[0].problema and len(n.e.chapas_metalicas) == 2


def test_arquivo_do_projeto_e_copia_com_vinculo(g, tmp_path):
    n = de_mesa()
    v = n.e.pavimentos[1].vigas[0]
    [x] = repetir(n, guardada(g), n.e.pilares[0], v)
    n.h.executar(lgi.copiar(n.e, x, [n.e.pilares[2].id, v.id], seguir=True))
    assert [y.mestre for y in n.e.ligacoes_metalicas] == ["", x.id] and len(n.e.chapas_metalicas) == 4
    assert lgi.sem_calculo(n.e)[v.id, n.e.pilares[0].id].startswith("LM1 no 3D, sem cálculo próprio")
    assert not lgm.mexidas(n.e, {y.id for y in n.e.ligacoes_metalicas})
    ap.salvar(n.projeto, tmp_path / "a.estr")
    lido = ap.abrir(tmp_path / "a.estr").edificios[0]
    assert lido.ligacoes_metalicas == n.e.ligacoes_metalicas and not lgm.mexidas(lido, {x.id})


def test_a_montada_volta_para_a_biblioteca_como_veio(g):
    d, n = guardada(g), de_mesa()
    [x] = repetir(n, d, n.e.pilares[2], n.e.pavimentos[1].vigas[0])
    d2 = lb.da_macro(n.e, x)
    assert (d2.tipo, d2.perfis, d2.parametros["modelo"]) == (d.tipo, d.perfis, d.parametros["modelo"])
    assert lb.macro_escolhida(n.e, [x.criadas["C1"]]) == x and lb.macro_escolhida(g.e, [g.topo.id]) is None


# --- as telas ---------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("em_3d", [False, True])
def test_guardar_e_usar_pela_vista_de_trabalho(abrir, em_3d):  # noqa: F811
    g = de_mesa()
    montar(g.e)
    g = com_vista(abrir(g))
    v = g.vista
    if em_3d:
        v.abrir_3d()
    v.acoes["guardar_montada"].trigger()
    assert "Escolha uma chapa" in v.statusBar().currentMessage() and not g.bib.ler().detalhes
    v._peca_clicada(g.e.chapas_metalicas[0].id, False)
    v.acoes["guardar_montada"].trigger()
    [d] = g.bib.ler().detalhes
    assert d.tipo == lgm.MONTADA and "guardado na biblioteca" in v.statusBar().currentMessage()

    n = com_vista(abrir(de_mesa()))
    v, faixa = n.vista, n.painel.biblioteca
    if em_3d:
        v.abrir_3d()
    v.acoes[lgm.MONTADA].trigger()
    assert nomes(faixa)[1:] == [d.nome]
    v._peca_clicada(n.e.pilares[0].id, False)
    assert n.painel.resumo.text() == f"Falta escolher {W310}."
    v._peca_clicada(n.e.pavimentos[1].vigas[0].id, False)
    assert "2 chapas, 4 parafusos e 2 soldas" in n.painel.resumo.text() and v.aplicar_ligacao()
    [x] = n.e.ligacoes_metalicas
    assert v.ligacao.id == x.id and not n.painel.campos["posicao"].isVisible() and len(n.e.chapas_metalicas) == 2
    n.painel.biblioteca.botao.click()                                                       # guardada de novo, com o mesmo nome: troca
    assert len(n.bib.ler().detalhes) == 1


def test_a_janela_e_o_dialogo_dizem_o_que_ha_no_modelo(abrir, g):  # noqa: F811
    from estructo_ui.janelas.biblioteca_ligacoes import DialogoDetalhe
    d, n = guardada(g), com_vista(abrir(de_mesa()))
    dialogo = DialogoDetalhe(bl.Biblioteca(), d)
    assert not any(c.isEnabled() for c in dialogo.so) and dialogo.resultado().perfis == [HP, W310]
    n.bib.mudar(lambda b: bl.guardar(b, d))
    jan = n.bib.abrir()
    assert '4 ×' in jan.texto.text() and "ASTM A490" in jan.texto.text() and "340 × 200 × 16 mm" in jan.texto.text()
    jan.usar_bt.click()
    assert n.vista.tipo_da_ligacao == lgm.MONTADA and n.painel.biblioteca.lista.currentText() == d.nome
    jan.close()


def test_sem_modelo_a_ferramenta_diz_o_que_fazer(abrir):  # noqa: F811
    n = com_vista(abrir(de_mesa()))
    n.vista.usar(lgm.MONTADA)
    n.vista._peca_clicada(n.e.pilares[0].id, False)
    assert "Guardar ligação" in n.painel.resumo.text() and not n.painel.botao_aplicar.isEnabled()


# --- a cantoneira de ligação, que é um pedaço de perfil (MET.28d) --------------------------------------------------------
def test_a_cantoneira_guardada_continua_cantoneira():
    """O oráculo é a própria macro da MET.28d no outro nó: V1 no P1 e V2 no P4 têm a mesma alma de pilar e a mesma viga."""
    a, b, c = galpao(), galpao(), galpao()
    [x] = fazer(a, lgm.CANTONEIRAS, a.v1, a.p1)
    d = lb.da_montada(a.e, list(x.criadas.values()))
    [y] = fazer(b, lgm.CANTONEIRAS, b.v2, b.e.pilares[3])
    [z] = repetir(c, d, c.e.pilares[3], c.v2)
    esperadas = sorted((q.perfil, q.espessura, *np.round(caixa_da(q), 4)) for q in b.e.chapas_metalicas if q.id in y.criadas.values())
    assert esperadas and esperadas[0][0].startswith("L ")
    assert sorted((q.perfil, q.espessura, *np.round(caixa_da(q), 4)) for q in c.e.chapas_metalicas if q.id in z.criadas.values()) == esperadas
    textos = [t for grupo, _n, t in bi._da_montada(d.parametros["modelo"]) if grupo == "Chapas"]  # noqa: SLF001
    assert textos == [f"{esperadas[0][0]}, 230 mm, {b.e.chapas_metalicas[0].aco}"]


def test_a_chapa_trabalhada_volta_dobrada_chanfrada_e_com_o_oblongo():
    """AS.7. Uma aba dobrada a 90° para a frente, com o furo oblongo e o chanfro na frente. No mesmo nó sai igual; no espelho, com a frente trocada, os cantos
    dobrados caem no simétrico dos cantos do modelo, que é a conta de cada ponto à mão: x no plano da chapa, z para o outro lado."""
    from estructo.geometria import ligacao_montada as lgmt
    g = de_mesa()
    topo, _console, _pf = montar(g.e)
    topo.contorno = ret(-0.1, 0.3, -0.17, 0.17)
    topo.dobras, topo.bordas = [(0.15, -0.17, 0.15, 0.17, 90.0, 12.0)], [(3, 30.0, 2.0, ps.CHANFRO_NA_FRENTE)]
    topo.oblongos = [(0.0, 0.0, 14.0, 30.0, 0.0)]
    m = guardada(g, topo).parametros["modelo"]
    m = json.loads(json.dumps(m))
    o = np.array([1.0, 2.0, 3.0])
    igual = lgmt._pecas(m, lgmt.Lugar(np.eye(3), o, []))[0]["C1"]  # noqa: SLF001
    virada = lgmt._pecas(m, lgmt.Lugar(np.diag([1.0, -1.0, 1.0]), o, []))[0]["C1"]  # noqa: SLF001
    assert (igual.dobras, igual.bordas, igual.oblongos, igual.posicao) == (topo.dobras, topo.bordas, topo.oblongos, topo.posicao)
    assert virada.dobras[0][4] == -90.0 and virada.bordas[0][3] == ps.CHANFRO_ATRAS and virada.posicao == ps.ATRAS
    for x, y in topo.contorno:
        a, b = (np.array(c.ponto(x, y, z)) - o for c, z in ((igual, sum(igual.faixa) / 2), (virada, sum(virada.faixa) / 2)))
        assert b == pytest.approx(a * (1.0, -1.0, 1.0), abs=1e-9)
    assert not list(ps._erros_da_chapa(virada))  # noqa: SLF001


def test_a_chapa_com_a_borda_em_bisel_volta_com_o_bisel():
    """MET.25m. O lado 3 a 20°. No espelho em y, cada canto das duas faces cai no simétrico do canto do modelo, com a frente trocada pela de trás."""
    from estructo.geometria import ligacao_montada as lgmt
    g = de_mesa()
    topo, _console, _pf = montar(g.e)
    topo.biseis = [(3, 20.0)]
    m = json.loads(json.dumps(guardada(g, topo).parametros["modelo"]))
    o = np.array([1.0, 2.0, 3.0])
    igual, virada = (lgmt._pecas(m, lgmt.Lugar(np.diag([1.0, y, 1.0]), o, []))[0]["C1"] for y in (1.0, -1.0))  # noqa: SLF001
    assert igual.biseis == [(3, 20.0)] and virada.biseis == [(3, -20.0)]
    for x, y in ((0, 1), (1, 0)):                            # a face de trás de uma é a da frente da outra
        for p, q in zip(igual.nas_faces[x], virada.nas_faces[y]):
            a, b = np.array(igual.ponto(*p, igual.faixa[x])) - o, np.array(virada.ponto(*q, virada.faixa[y])) - o
            assert b == pytest.approx(a * (1.0, -1.0, 1.0), abs=1e-9)


def test_os_furos_sem_parafuso_escareados_e_oblongos_voltam_com_a_ligacao(g):
    """AS.7b a AS.7d. O grupo só de furos, de 30 mm, abre só na chapa de topo, com o oblongo de 45 nela; o outro grupo tem o oblongo na mesa do pilar.
    No outro nó cada um fala das peças de lá. A boca do escareado fica na frente da chapa e, no espelho, atrás."""
    from estructo.geometria import ligacao_montada as lgmt
    p1 = g.e.pilares[0]
    g.topo.furos, g.topo.escareados = [(0.0, 0.0, 14.0)], [(0.0, 0.0, 28.0, 90.0, ps.CHANFRO_NA_FRENTE)]
    g.pf.oblongos = [(p1.id, 40.0, True)]
    g.e.parafusos_metalicos.append(ps.ParafusosMetalicos("PF2", lugares=[(0.123, 0.0, Z + 0.05)], direcao=(-1.0, 0.0, 0.0), diametro='7/8"', tipo=ps.FURO, furo=30.0,
                                                        pecas=[g.topo.id], oblongos=[(g.topo.id, 45.0, False)]))
    d = guardada(g)
    d.parametros["modelo"] = m = json.loads(json.dumps(d.parametros["modelo"]))
    n = de_mesa()
    pilar = n.e.pilares[0]
    [x] = repetir(n, d, pilar, n.e.pavimentos[1].vigas[0])
    topo, so_furo, pf = criada(n, x, "C1"), next(q for q in n.e.parafusos_metalicos if q.so_furo), next(q for q in n.e.parafusos_metalicos if not q.so_furo)
    assert (so_furo.furo, so_furo.pecas, so_furo.oblongos) == (30.0, [topo.id], [(topo.id, 45.0, False)])
    assert (pf.furo, pf.pecas, pf.oblongos) == (0.0, [], [(pilar.id, 40.0, True)])
    assert topo.escareados == g.topo.escareados
    virada = lgmt._pecas(m, lgmt.Lugar(np.diag([1.0, -1.0, 1.0]), np.zeros(3), []))[0]["C1"]  # noqa: SLF001
    assert virada.escareados[0][4] == ps.CHANFRO_ATRAS
    textos = [t for grupo, _n, t in bi._da_montada(m) if grupo == "Parafusos"]  # noqa: SLF001
    assert textos == ['7/8" ASTM A490', "Furo de 30 mm, sem parafuso"]


def caixa_da(c):
    p = np.array([c.ponto(x, y, z) for x, y in c.contorno for z in c.faixa])
    return [*p.min(0), *p.max(0)]


# --- o nó de treliça calculado (MET.29h, D-3549) -------------------------------------------------------------------------
def test_do_no_de_trelica_se_guarda_o_detalhe_e_nao_o_calculo():
    from test_no_de_trelica_no_3d_met29h import aprovada, com_pilar, leitura, nos

    from estructo.aplicacoes import importar_ligacoes as il
    from estructo.aplicacoes import ligacoes_do_projeto as lj
    t = com_pilar()
    x = aprovada(t, lj.nova(leitura(t), [q for q in nos(t) if 0.1 < q.ponto[2] < 5.9]))
    t.h.executar(il.importar(t.e).diferenca)
    x = next(y for y in t.e.ligacoes_projeto if y.id == x.id)
    with pytest.raises(LigacaoInvalida, match="pela ligação do 3D"):
        lb.da_ligacao(t.e, x)
    d = lb.da_macro(t.e, t.e.ligacoes_metalicas[0])
    assert d.tipo == lgm.NO and d.entrada == {} and (d.parametros["recuos"], d.parametros["cantos"]) == ("", "")


def test_com_valor_por_barra_a_ordem_das_barras_conta():
    d = bl.DetalheGuardado("", lgm.NO, "", [W310, "A", "B"], parametros={"quantidades": "2; 3"})
    assert bl.serve(d, bl.Encontro("", (W310, "A", "B"))) and not bl.serve(d, bl.Encontro("", (W310, "B", "A")))
    d.parametros = {"quantidades": ""}
    assert bl.serve(d, bl.Encontro("", (W310, "B", "A")))


# --- a chapa de reforço da alma (MET.25j) --------------------------------------------------------------------------------
def test_a_chapa_de_reforco_da_alma_tambem_se_guarda_e_volta():
    from test_macro_reforco_da_alma_met25j import _fazer
    from test_reforco_da_alma_met25g import _no
    t, _b, pilar = _no()
    [x] = _fazer(t, lgm.REFORCO, pilar, espessura=16.0, alem_cima=200.0)
    d = lb.da_macro(t.e, x)
    outro, _b, pilar = _no()
    [nova] = gl.candidatas(outro.e, lgm.REFORCO, [pilar.id])
    assert [q.tipo for q in lb.para_a_macro(outro.e, bl.Biblioteca(detalhes=[d]), nova)] == [lgm.REFORCO]
    v = lb.na_macro(d, nova.parametros)
    assert (v["espessura"], v["alem_cima"], v["alem_baixo"]) == (16.0, 200.0, 150.0)
