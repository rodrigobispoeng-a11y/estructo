"""AS.7d: furos, parafusos e chumbadores com a mesma distribuição (a partir de um ponto, em um retângulo ou polar).

Contas à mão. W 310 × 38,7: alma de 5,8 mm. Parafuso de 3/4": haste de 19,05 mm, furo de 21 mm, 2,7 · 19,05 = 51,4 mm entre centros."""
from __future__ import annotations

import math
from dataclasses import replace

import pytest
from test_ajuste_de_pecas_met34 import achar, chapa
from test_macros_de_ligacao_met28 import g  # noqa: F401
from test_recorte_no_encontro_met34 import W310, barra
from test_trabalho_em_chapas_as7 import O, X, Y, deitada, refazer, ret, textos_da_folha

from estructo.aco import conjuntos_soldados as cs
from estructo.aplicacao import catalogo as cat
from estructo.aplicacoes import lancar_pecas as lp
from estructo.geometria import pecas_de_aco as pa
from estructo.modelo import comandos as cm
from estructo.modelo import nos_metalicos as nos
from estructo.modelo import pecas_soldadas as ps
from estructo.modelo import vistas_trabalho as vt
from estructo.modelo.arquivo_provisorio import de_dicionario, para_dicionario

Z = (0.0, 0.0, 1.0)
CIMA = vt.VistaTrabalho("Cima", O, X, Y)
V = lp.ValoresDosParafusos()


def mm(lugares):
    return [tuple(round(1000 * c, 1) + 0.0 for c in q) for q in lugares]


def lancar(g, vista, pontos, v):  # noqa: F811
    """O grupo lançado, depois de desfazer e refazer, e o texto do aviso."""
    feito = lp.parafusos(g.e, vista, pontos, v)
    refazer(g, feito.diferenca)
    return achar(g, feito.ids[0]), feito.texto


# --- as distribuições ---------------------------------------------------------------------------------------------------
def test_a_partir_de_um_ponto():
    v = replace(V, linhas=2, colunas=3, passo_v=0.08, passo_h=0.06, borda_v=0.05, borda_h=0.03)
    assert mm(lp.grade((0.1, 0.2), v)) == [(40, 160), (100, 160), (160, 160), (40, 240), (100, 240), (160, 240)]
    # do canto: a 30 e a 50 dele, crescendo para o lado escolhido
    assert mm(lp.grade((0.1, 0.2), replace(v, arranjo=lp.CANTO))) == [(130, 250), (190, 250), (250, 250), (130, 330), (190, 330), (250, 330)]
    assert mm(lp.grade((0.1, 0.2), replace(v, arranjo=lp.CANTO, sentido=lp.ESQUERDA_ABAIXO)))[::5] == [(70, 150), (-50, 70)]
    assert mm(lp.grade((0.1, 0.2), replace(v, arranjo=lp.CANTO, sentido=lp.DIREITA_ABAIXO, linhas=1, colunas=1))) == [(130, 150)]


def test_em_um_retangulo():
    v = replace(V, arranjo=lp.NO_RETANGULO, linhas=2, colunas=3, borda_v=0.04, borda_h=0.04)
    espera = [(40, 40), (150, 40), (260, 40), (40, 160), (150, 160), (260, 160)]          # (300 − 80) / 2 = 110 e 200 − 80 = 120
    assert mm(lp.grade([(0.0, 0.0), (0.3, 0.2)], v)) == mm(lp.grade([(0.3, 0.0), (0.0, 0.2)], v)) == espera
    # pela distância entre eles, no meio: (300 − 2 · 70) / 2 = 80 e (200 − 90) / 2 = 55
    assert mm(lp.grade([(0.0, 0.2), (0.3, 0.0)], replace(v, medida=lp.PELO_PASSO, passo_h=0.07, passo_v=0.09))) == [
        (80, 55), (150, 55), (220, 55), (80, 145), (150, 145), (220, 145)]
    assert mm(lp.grade([(0.0, 0.0), (0.3, 0.2)], replace(v, linhas=1, colunas=1))) == [(150, 100)]
    with pytest.raises(cm.ComandoRecusado, match="3 não cabem em 300 mm"):
        lp.grade([(0.0, 0.0), (0.3, 0.2)], replace(v, borda_h=0.15))


def test_polar():
    v = replace(V, arranjo=lp.CIRCULAR, quantidade=4, circulo=0.2)
    assert mm(lp.grade((0.0, 0.0), v)) == [(100, 0), (0, 100), (-100, 0), (0, -100)]
    # em 90°, de ponta a ponta: 0, 30, 60 e 90°
    assert mm(lp.grade((0.0, 0.0), replace(v, abertura=90.0))) == [(100, 0), (86.6, 50), (50, 86.6), (0, 100)]
    # raio pelo segundo ponto: 3, 4, 5, e o primeiro fica nele
    w = replace(v, circulo=None)
    assert w.pontos == 2 and v.pontos == 1 and mm(lp.grade([(0.1, 0.1), (0.13, 0.14)], w)) == [(130, 140), (60, 130), (70, 60), (140, 70)]


# --- furos --------------------------------------------------------------------------------------------------------------
def empilhadas(g):  # noqa: F811
    """A viga W 310 no eixo Y e uma chapa de 9,5 encostada na alma dela, do lado de quem olha."""
    b = barra(g, "L1", (20.0, 0.0, 10.0), (23.0, 0.0, 10.0), W310)
    c = chapa(g, "C1", (21.0, -0.0029, 9.9), X, Z, ret(0.2, 0.2), 9.5, ps.FRENTE)
    return b, c, vt.VistaTrabalho("Lado", (21.0, 0.0, 9.9), X, Z)


def test_furos_no_perfil_e_na_chapa(g):  # noqa: F811
    b, c, lado = empilhadas(g)
    assert lado.normal == pytest.approx(c.normal)
    v = replace(V, objeto=lp.FUROS, furo=18.0, passo_v=0.1, passo_h=0.1)
    p, texto = lancar(g, lado, [(0.1, 0.1)], v)
    assert p.so_furo and p.nome == "FU1" and p.furo == 18.0 and p.pecas == [] and texto == "4 furos de 18 mm em C1, L1."
    assert sorted((round(x, 3), round(y, 3), d) for x, y, d in pa.furos_da_chapa(g.e, c)) == [(0.05, 0.05, 18.0), (0.05, 0.15, 18.0), (0.15, 0.05, 18.0), (0.15, 0.15, 18.0)]
    assert len(pa.furos_dos_grupos(g.e, b.id)) == 4
    # aço da chapa: 200 · 200 · 9,5 menos quatro furos de 18, a 7.850 kg/m³
    assert cs.chapa_exata(g.e, c).peso == pytest.approx((0.04 - 4 * math.pi * 0.009 ** 2) * 0.0095 * 7850, rel=1e-3)
    [s] = pa.solidos_dos_parafusos(g.e, p)
    assert s.tipo == pa.TIPO_FUROS and s.volume_exato == 0.0
    volta = de_dicionario(para_dicionario(g.projeto)).edificios[0].parafusos_metalicos[-1]
    assert (volta.tipo, volta.furo, volta.lugares) == (p.tipo, p.furo, p.lugares)


def test_fura_so_a_peca_da_frente(g):  # noqa: F811
    b, c, lado = empilhadas(g)
    p, texto = lancar(g, lado, [(0.1, 0.1)], replace(V, objeto=lp.FUROS, furo=30.0, linhas=1, colunas=1, pecas=lp.SO_A_DA_FRENTE))
    assert p.pecas == [c.id] and texto == "1 furo de 30 mm em C1."
    assert len(pa.furos_da_chapa(g.e, c)) == 1 and pa.furos_dos_grupos(g.e, b.id) == []
    # a cópia da chapa leva o furo dela
    g.h.executar(nos.copiar(g.e, [c.id], (0.4, 0.0, 0.0), 1))
    copia, novo = g.e.chapas_metalicas[-1], g.e.parafusos_metalicos[-1]
    assert copia.id != c.id and novo.id != p.id and novo.pecas == [copia.id] and len(pa.furos_da_chapa(g.e, copia)) == 1


def test_o_furo_nao_conta_como_parafuso(g):  # noqa: F811
    from estructo.aco import fabricacao as fb
    from estructo.aplicacoes import exportar_cnc as ec

    def contar():
        return fb.fabricacao(g.e, g.projeto.criterios).parafusos
    b, c, lado = empilhadas(g)
    antes = contar()
    p, _t = lancar(g, lado, [(0.1, 0.1)], replace(V, objeto=lp.FUROS, furo=18.0))
    assert contar() == antes
    marcas = {i: m.peca for m in fb.fabricacao(g.e, g.projeto.criterios).marcas for i in m.elementos}
    assert [f.d for f in marcas[b.id].furos] == [18.0] * 4              # a viga na ficha; e a chapa no arquivo da máquina
    # um furo na alma ou na mesa do pilar, a 2 m do pé, vai no arquivo dele
    lancar(g, vt.VistaTrabalho("", (g.p1.x, g.p1.y, 2.0), X, Z), [(0.0, 0.0)], replace(V, objeto=lp.FUROS, furo=40.0, linhas=1, colunas=1))
    linhas = [x for x in ec.linhas(g.e, g.projeto.criterios) if x.peca is not None]
    assert [x.chapa for x in linhas if [f.d for f in x.peca.furos] == [18.0] * 4] == [True]
    assert [x.chapa for x in linhas if 40.0 in {f.d for f in x.peca.furos}] == [False]
    g.h.executar(cm.apagar(g.e, [p.id]))
    assert pa.furos_da_chapa(g.e, c) == []


def test_o_que_recusa(g):  # noqa: F811
    deitada(g, contorno=ret(0.4, 0.4))
    meio = [(0.2, 0.2)]
    furos = replace(V, objeto=lp.FUROS, furo=30.0)
    with pytest.raises(cm.ComandoRecusado, match="a 30 mm um do outro e se sobrepõem"):
        lp.parafusos(g.e, CIMA, meio, replace(furos, passo_h=0.03))
    lp.parafusos(g.e, CIMA, meio, replace(furos, passo_h=0.035))                        # furos sem parafuso não têm a regra dos 2,7 diâmetros
    with pytest.raises(cm.ComandoRecusado, match="não há peça de aço nesse lugar para furar"):
        lp.parafusos(g.e, CIMA, [(5.0, 5.0)], furos)
    assert "a 45 mm um do outro, menos que 2,7 diâmetros (51 mm)" in lp.parafusos(g.e, CIMA, meio, replace(V, passo_h=0.045)).texto
    with pytest.raises(cm.ComandoRecusado, match="aumente o retângulo"):
        lp.parafusos(g.e, CIMA, [(0.1, 0.1), (0.22, 0.3)], replace(V, arranjo=lp.NO_RETANGULO))       # 120 − 2 · 40 = 40 mm


# --- parafusos e chumbadores --------------------------------------------------------------------------------------------
def test_parafusos_em_retangulo_com_furo_maior(g):  # noqa: F811
    c = deitada(g, contorno=ret(0.4, 0.4))
    v = replace(V, arranjo=lp.NO_RETANGULO, furo=24.0)
    p, texto = lancar(g, CIMA, [(0.0, 0.0), (0.4, 0.4)], v)
    assert p.nome == "PF1" and not p.so_furo and texto.startswith('4 parafusos 3/4" em C1') and p.direcao == (0.0, 0.0, -1.0)
    assert sorted((round(x, 3), round(y, 3), d) for x, y, d in pa.furos_da_chapa(g.e, c)) == [(0.04, 0.04, 24.0), (0.04, 0.36, 24.0), (0.36, 0.04, 24.0), (0.36, 0.36, 24.0)]
    outro, _t = lancar(g, CIMA, [(0.2, 0.2)], replace(V, linhas=1, colunas=1, inverter=True))
    assert outro.direcao == (0.0, 0.0, 1.0) and outro.nome == "PF2"


def test_chumbadores_da_chapa_de_base(g):  # noqa: F811
    deitada(g, contorno=ret(0.4, 0.4), esp=25.0, posicao=ps.FRENTE)          # a chapa vai de z = 10,000 a 10,025
    v = replace(V, objeto=lp.CHUMBADORES, arranjo=lp.CIRCULAR, circulo=0.3, quantidade=4, classe="ASTM A36", diametro='1"', embutimento=400.0, graute=30.0, tipo=ps.PARABOLT)
    p, texto = lancar(g, CIMA, [(0.2, 0.2)], v)
    assert p.chumbador and p.nome == "CB1" and texto == '4 chumbadores 1" em C1.'
    zs = [q[2] for s in pa.solidos_dos_parafusos(g.e, p) for q in s.vertices]
    assert min(zs) == pytest.approx(10.0 - 0.030 - 0.400, abs=1e-6)          # o fundo: graute e embutimento abaixo da chapa


def test_o_tipo_muda_nos_mesmos_lugares(g):  # noqa: F811
    c = deitada(g, contorno=ret(0.4, 0.4))
    p, _t = lancar(g, CIMA, [(0.2, 0.2)], replace(V, objeto=lp.FUROS, furo=26.0))
    mudar = lp.mudar_o_tipo(p, ps.PARAFUSO)
    assert mudar == {"tipo": ps.PARAFUSO, "furo": 26.0, "diametro": '7/8"'}          # o de 1" pede 27
    refazer(g, cm.alterar(g.e, p.id, **mudar))
    p = achar(g, p.id)
    assert p.largura_do_furo == 26.0 and {d for *_q, d in pa.furos_da_chapa(g.e, c)} == {26.0}
    refazer(g, cm.alterar(g.e, p.id, **lp.mudar_o_tipo(p, ps.GANCHO)))
    p = achar(g, p.id)
    assert p.chumbador and p.embutimento == 300.0 and p.classe == "ASTM A36"
    assert lp.mudar_o_tipo(p, ps.FURO) == {"tipo": ps.FURO, "furo": 26.0}
    assert lp.mudar_o_tipo(replace(p, tipo=ps.FURO, furo=21.0), ps.PARAFUSO)["furo"] == 0.0          # o padrão do 3/4"
    with pytest.raises(cm.ComandoRecusado, match="nenhum parafuso da série passa em um furo de 8 mm"):
        lp.mudar_o_tipo(replace(p, tipo=ps.FURO, furo=8.0), ps.PARAFUSO)


def test_conferir_modelo_aponta_o_furo_que_ficou_fora(g):  # noqa: F811
    from estructo.aco import conferencia_modelo as cf
    c = deitada(g, contorno=ret(0.4, 0.4))
    p, _t = lancar(g, CIMA, [(0.2, 0.2)], replace(V, objeto=lp.FUROS, furo=21.0))

    def notas():
        return [n for n in cf.conferir(g.e) if p.id in n.pecas]
    assert notas() == []
    c.origem = (O[0] + 3.0, O[1], O[2])                      # a chapa saiu de baixo dos furos
    assert {n.texto for n in notas()} == {"o furo não atravessa peça nenhuma"}


def da_ficha(g, ident):  # noqa: F811
    from estructo.aco import fabricacao as fb
    from estructo.aplicacoes import metalica_desenho as md
    marca = next(m.marca for m in fb.fabricacao(g.e, g.projeto.criterios).marcas if ident in m.elementos)
    docs, _avisos = md.documentos(g.e, (), md.Escolha(desenhos=frozenset({marca})))
    return [t for d in docs for t in textos_da_folha(d)]


def test_a_ficha_do_perfil_cota_os_furos_nas_duas_direcoes(g):  # noqa: F811
    """W 310 × 38,7, de 310 mm: furos a ±50 do eixo ficam a 105 mm das mesas; na mesa de 165, a ±45 do eixo, a 37,5 das bordas."""
    b = barra(g, "L1", (20.0, 0.0, 10.0), (23.0, 0.0, 10.0), W310)
    lancar(g, vt.VistaTrabalho("Lado", (20.5, 0.0, 10.0), X, Z), [(0.0, 0.0)], replace(V, objeto=lp.FUROS, furo=18.0, passo_v=0.1, passo_h=0.2))
    textos = da_ficha(g, b.id)
    assert "4ø18" in textos and textos.count("105") == 2 and "100" in textos
    assert "165" not in textos                                # sem furo na mesa, só a vista da alma
    lancar(g, vt.VistaTrabalho("Cima", (22.0, 0.0, 10.155), X, Y), [(0.0, 0.0)], replace(V, objeto=lp.FUROS, furo=14.0, linhas=2, colunas=1, passo_v=0.09))
    textos = da_ficha(g, b.id)
    assert "4ø18" in textos and "2ø14" in textos and "90" in textos


# --- o comando do catálogo ----------------------------------------------------------------------------------------------
def test_pelo_comando(g):  # noqa: F811
    c = deitada(g, contorno=ret(0.4, 0.4))
    criar = cat.CATALOGO["criar_furos_e_parafusos"].funcao
    refazer(g, criar(g.e, "Furos", list(O), [1, 0, 0], [0, 1, 0], [[0.0, 0.0], [0.4, 0.4]], "Em um retângulo", furo=18.0, borda_x=0.1, borda_y=0.05))
    assert sorted((round(x, 3), round(y, 3)) for x, y, _d in pa.furos_da_chapa(g.e, c)) == [(0.1, 0.05), (0.1, 0.35), (0.3, 0.05), (0.3, 0.35)]
    for k, motivo in (({"objeto": "Pinos"}, "objeto desconhecido"), ({"distribuicao": "Polar"}, "pede 2 pontos"), ({"linhas": 0}, "fora do intervalo"),
                      ({"diametro": "M20"}, "diâmetro desconhecido")):
        with pytest.raises(cm.ComandoRecusado, match=motivo):
            criar(g.e, **{"objeto": "Parafusos", "origem": O, "eixo_x": X, "eixo_y": Y, "pontos": [[0.2, 0.2]], **k})
