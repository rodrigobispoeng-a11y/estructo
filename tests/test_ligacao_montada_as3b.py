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
                    lambda m: m["parafusos"]["PF1"].update(diametro="5 mm"), lambda m: m["soldas"]["S1"].update(principal="C7")):
        m = copy.deepcopy(d.parametros["modelo"])
        estraga(m)
        with pytest.raises(lgm.LigacaoInvalida):
            gl.gerar(n.e, lgm.LigacaoMetalica("LM1", lgm.MONTADA, ids, {"modelo": m}))
        e = copy.deepcopy(d)
        e.parametros = {"modelo": m}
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
