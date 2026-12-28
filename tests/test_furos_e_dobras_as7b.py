"""AS.7b: furo escareado, furo livre, grupo circular de parafusos e seções da chapa com dobras em mais de uma direção.

Oráculos: contas de geometria à mão. O furo de 21 mm com a boca de 37 mm e o cone de 82° tem (37 − 21) / 2 ÷ tan 41° = 8 ÷ 0,869287 = 9,2029 mm de fundo,
e o cone tira π · 9,2029 · ((18,5² + 18,5 · 10,5 + 10,5²) / 3 − 10,5²) = 3.045,4 mm³ além do furo. A cabeça de 3/4" pela ASME B18.3 tem 1,4375" = 36,51 mm.
"""
from __future__ import annotations

import math
from dataclasses import replace

import pytest
from test_ajuste_de_pecas_met34 import achar, chapa
from test_macros_de_ligacao_met28 import g  # noqa: F401
from test_recorte_no_encontro_met34 import fechada
from test_trabalho_em_chapas_as7 import ARCO, O, X, Y, deitada, refazer, ret

from estructo.aco import cnc_dstv as nc
from estructo.aco import cnc_pecas as cp
from estructo.aco import conjuntos_soldados as cs
from estructo.aco import fabricacao as fb
from estructo.aco import numeracao as nm
from estructo.aplicacoes import lancar_pecas as lp
from estructo.aplicacoes import metalica_cena as mc
from estructo.geometria import pecas_de_aco as pa
from estructo.modelo import comandos as cm
from estructo.modelo import pecas_soldadas as ps
from estructo.modelo import trabalho_em_chapas as tc
from estructo.modelo import vistas_trabalho as vt
from estructo.modelo.arquivo_provisorio import de_dicionario, para_dicionario

Z = (0.0, 0.0, 1.0)
FUNDO, DO_CONE = 9.2029, 3045.4                      # mm e mm³, da conta acima
FURO = (0.1, 0.1, 21.0)


def grossa(g, **mais):  # noqa: F811
    return deitada(g, esp=12.5, furos=[FURO], **mais)


# --- o furo escareado ---------------------------------------------------------------------------------------------------
def test_a_boca_do_parafuso_e_a_do_catalogo():
    # ASME B18.3, ø de canto vivo: 1/2" 0,938", 3/4" 1,438", 1" 1,938", 1 1/2" 2,938"; ao meio milímetro de cima
    assert [tc.boca_do_parafuso(d) for d in (12.7, 19.05, 25.4, 38.1)] == [24.0, 37.0, 49.5, 75.0]
    assert ps.fundo_do_escareado(21.0, 37.0, 82.0) == pytest.approx(FUNDO, abs=1e-3)


def test_o_cone_no_solido_no_peso_e_na_marca(g):  # noqa: F811
    c = grossa(g)
    antes, marca = cs.chapa_exata(g.e, c), nm.assinatura(nm.da_chapa(cs.chapa_exata(g.e, c)))
    [s0] = pa.solidos_da_chapa(g.e, c)
    refazer(g, tc.escarear(g.e, [c.id]))
    c = achar(g, c.id)
    assert c.escareados == [(0.1, 0.1, 37.0, 82.0, ps.CHANFRO_NA_FRENTE)] and c.furos == [FURO]
    [s] = pa.solidos_da_chapa(g.e, c)
    assert fechada(s)
    lados = 8 * math.sin(math.pi / 8) / math.pi          # o furo da tela tem 16 lados
    assert 1e9 * (s0.volume_exato - s.volume_exato) == pytest.approx(DO_CONE * lados - math.pi * 10.5 ** 2 * 12.5 * (1 - lados), abs=1.0)
    exata = cs.chapa_exata(g.e, c)
    assert antes.peso - exata.peso == pytest.approx(DO_CONE * 7850e-9, abs=1e-5)
    assert nm.assinatura(nm.da_chapa(exata)) != marca == nm.assinatura(nm.da_chapa(antes))
    # a mesma chapa virada, com a boca do outro lado, é a mesma peça; e a boca fica para quem olha
    d = chapa(g, "C2", (30.0, 0.0, 10.0), X, (0.0, -1.0, 0.0), [(x, -y) for x, y in reversed(ret(0.3, 0.2))], 12.5)
    d.furos, d.escareados = [(0.1, -0.1, 21.0)], [(0.1, -0.1, 37.0, 82.0, ps.CHANFRO_ATRAS)]
    assert cs.chapa_exata(g.e, d) == exata and exata.escareados[0][4] == ps.CHANFRO_NA_FRENTE
    # e volta ao que era
    refazer(g, tc.escarear(g.e, [c.id], tirar=True))
    assert cs.chapa_exata(g.e, achar(g, c.id)) == antes


def test_o_que_nao_cabe_e_recusado(g):  # noqa: F811
    c = deitada(g, esp=8.0, furos=[FURO, (0.127, 0.1, 21.0), (0.2, 0.1, 30.0)])
    for o_que, k in (("9,3 mm e C1 tem 8 mm", {"perto": {c.id: [(0.1, 0.1)]}}), ("furo vizinho", {"boca": 34.0, "perto": {c.id: [(0.1, 0.1)]}}),
                     ("não é de um parafuso", {"perto": {c.id: [(0.2, 0.1)]}}), ("passar do furo", {"boca": 21.0}), ("30° a 150°", {"angulo": 20.0})):
        with pytest.raises(cm.ComandoRecusado, match=o_que):
            tc.escarear(g.e, [c.id], **k)
    with pytest.raises(cm.ComandoRecusado, match="cortando a borda"):
        tc.escarear(g.e, [deitada(g, "C3", esp=20.0, furos=[(0.015, 0.1, 21.0)]).id])


def test_dividir_juntar_e_mover_levam_a_boca(g):  # noqa: F811
    c = grossa(g)
    g.h.executar(tc.escarear(g.e, [c.id]))
    g.h.executar(tc.dividir(g.e, [c.id], lambda q: ((0.2, 0.0), (0.2, 0.2))))
    a, b = g.e.chapas_metalicas[-2:]
    assert len(achar(g, c.id).escareados) == 1 and sorted(len(x.escareados) for x in (a, b)) == [0, 1]
    with pytest.raises(cm.ComandoRecusado, match="passa por um furo"):            # pela boca, já fora do furo
        tc.dividir(g.e, [c.id], lambda q: ((0.115, 0.0), (0.115, 0.2)))
    outra = next(x for x in (a, b) if x.id != c.id)
    g.h.executar(tc.juntar(g.e, [outra.id, c.id]))
    [boca] = achar(g, outra.id).escareados
    assert boca[:2] == pytest.approx((0.1, 0.1)) and boca[2:] == (37.0, 82.0, ps.CHANFRO_NA_FRENTE)


def test_o_projeto_guarda_e_abre(g):  # noqa: F811
    c = grossa(g)
    g.h.executar(tc.escarear(g.e, [c.id]))
    lido = de_dicionario(para_dicionario(g.projeto)).edificios[0].chapas_metalicas[-1]
    assert lido.escareados == achar(g, c.id).escareados


def test_o_parafuso_da_boca_tem_a_cabeca_embutida(g):  # noqa: F811
    a = deitada(g, "C1", esp=12.5)
    b = deitada(g, "C2", esp=12.5, origem=(O[0], O[1], O[2] - 0.0125))
    p = ps.ParafusosMetalicos("PF1", lugares=[(O[0] + 0.1, O[1] + 0.1, O[2] + 0.00625)], direcao=(0.0, 0.0, -1.0), diametro='3/4"')
    g.h.executar(cm.criar(g.e, p))
    [reto] = pa.solidos_dos_parafusos(g.e, p)
    alto = O[2] + 0.00625
    assert reto.z1 > alto + 0.01
    g.h.executar(tc.escarear(g.e, [a.id]))
    assert achar(g, a.id).escareados[0][4] == ps.CHANFRO_NA_FRENTE            # do lado da cabeça
    p = achar(g, p.id)
    [presa] = pa.pegas(g.e, p)
    boca, cone = pa.cabeca_escareada(g.e, p, presa)
    assert boca == 37.0 and cone == pytest.approx((37.0 - 19.05) / 2 / 0.869287, abs=1e-3)
    [s] = pa.solidos_dos_parafusos(g.e, p)
    assert s.z1 == pytest.approx(alto) and fechada(s)
    f = fb.fabricacao(g.e, ())
    assert [(k[0], k[2]) for k in f.parafusos if "escareada" in k[2]] == [('3/4"', "ASTM A325, cabeça escareada")]
    [q] = [x for x in mc.montar(g.e, f, fb.regras(g.e, ())).parafusos if x.do_modelo and x.cone]
    assert q.cone == (37.0, 10.32)
    corpos = mc.corpos_do_parafuso(q, 25.0)
    assert max(c.caixa[1][2] for c in corpos) == pytest.approx(1000 * alto)
    # a boca na chapa de baixo não muda a cabeça
    g.h.executar(tc.escarear(g.e, [a.id], tirar=True))
    g.h.executar(tc.escarear(g.e, [b.id], face=ps.CHANFRO_NA_FRENTE))
    assert pa.cabeca_escareada(g.e, p, presa) is None


def test_o_arquivo_nc_traz_a_boca_antes_do_furo(g):  # noqa: F811
    """Como no exemplo da descrição do DSTV: a boca com «s», a profundidade e o ângulo, e depois o furo que atravessa."""
    c = grossa(g)
    g.h.executar(tc.escarear(g.e, [c.id]))
    exata = cs.chapa_exata(g.e, achar(g, c.id))
    p, avisos = cp.da_chapa("CH1", exata)
    linhas = nc.escrever(p).splitlines()
    k = linhas.index("BO")
    assert [linhas[k + i].split() for i in (1, 2)] == [["v", "100.00s", "100.00s", "37.00", "9.20", "0.00", "0.00", "82.00"], ["v", "100.00s", "100.00", "21.00"]]
    assert avisos == [] and nc.ler(nc.escrever(p)).furos == p.furos
    _p, avisos = cp.da_chapa("CH1", replace(exata, escareados=((*exata.escareados[0][:4], ps.CHANFRO_ATRAS),)))
    assert avisos == ["furo escareado pela face de trás, que vai no arquivo como furo reto"]


# --- o furo livre -------------------------------------------------------------------------------------------------------
def test_furar_e_tirar_o_furo(g):  # noqa: F811
    c = deitada(g)
    refazer(g, tc.furar(g.e, c.id, [(0.05, 0.05), (0.25, 0.15)], 30.0))
    assert achar(g, c.id).furos == [(0.05, 0.05, 30.0), (0.25, 0.15, 30.0)]
    for ponto, motivo in (((0.07, 0.05), "já há um furo"), ((0.01, 0.1), "cortando a borda"), ((0.5, 0.1), "fora da chapa")):
        with pytest.raises(cm.ComandoRecusado, match=motivo):
            tc.furar(g.e, c.id, [ponto], 30.0)
    refazer(g, tc.tirar_furos(g.e, [c.id], {c.id: [(0.24, 0.16)]}))
    assert achar(g, c.id).furos == [(0.05, 0.05, 30.0)]
    p = ps.ParafusosMetalicos("PF1", lugares=[(O[0] + 0.2, O[1] + 0.1, O[2])], direcao=Z, diametro='3/4"')
    g.h.executar(cm.criar(g.e, p))
    with pytest.raises(cm.ComandoRecusado, match="é de um parafuso"):
        tc.tirar_furos(g.e, [c.id], {c.id: [(0.2, 0.1)]})
    g.h.executar(tc.tirar_furos(g.e, [c.id]))                # todos: sai o livre, e o do parafuso fica
    assert achar(g, c.id).furos == [] and len(pa.furos_da_chapa(g.e, achar(g, c.id))) == 1


# --- o grupo circular ---------------------------------------------------------------------------------------------------
def test_grupo_circular(g):  # noqa: F811
    deitada(g, contorno=ret(0.4, 0.4))
    vista = vt.VistaTrabalho("Cima", (O[0], O[1], O[2]), X, Y)
    v = lp.ValoresDosParafusos(arranjo=lp.CIRCULAR, quantidade=6, circulo=0.3, inicio=30.0)
    feito = lp.parafusos(g.e, vista, (0.2, 0.2), v)
    g.h.executar(feito.diferenca)
    p = achar(g, feito.ids[0])
    # raio 150 a 30°: 129,9 e 75; o segundo a 90°
    assert [tuple(round(1000 * (a - b)) for a, b in zip(q, (O[0] + 0.2, O[1] + 0.2, O[2]))) for q in p.lugares[:3]] == [(130, 75, 0), (0, 150, 0), (-130, 75, 0)]
    assert "6 parafusos" in feito.texto
    with pytest.raises(cm.ComandoRecusado, match="a 50 mm um do outro, menos que 2,7 diâmetros \\(51 mm\\)"):
        lp.parafusos(g.e, vista, (0.2, 0.2), replace(v, circulo=0.1))


# --- dobras em mais de uma direção --------------------------------------------------------------------------------------
def abas(c, largura, altura):
    """O número de hoje de cada lado do retângulo do meio: de baixo, da direita, de cima e da esquerda."""
    n, meios = len(c.contorno), ((largura / 2, 0.0), (largura, altura / 2), (largura / 2, altura), (0.0, altura / 2))
    return [min(range(n), key=lambda i: math.dist([(a + b) / 2 for a, b in zip(c.contorno[i], c.contorno[(i + 1) % n])], m)) for m in meios]


def bandeja(g, laterais=(1, 3), frontais=(0, 2)):  # noqa: F811
    """Chapa de 300 × 200 × 8 com abas de 100 e de 60 mm, por fora, a 90° e raio 12."""
    c = deitada(g)
    for k in (*laterais, *frontais):
        g.h.executar(tc.criar_aba(g.e, c.id, abas(achar(g, c.id), 0.3, 0.2)[k], 0.1 if k in laterais else 0.06, 90.0, 12.0, recuo=0.03))
    return achar(g, c.id)


def medidas(secao):
    xs, ys = zip(*secao)
    return round(max(xs) - min(xs), 1), round(max(ys) - min(ys), 1)


def test_bandeja_tem_uma_secao_em_cada_direcao(g):  # noqa: F811
    c = bandeja(g)
    exata = cs.chapa_exata(g.e, c)
    assert exata.dobra == () and len(exata.secoes) == 2
    # a chapa cresce com 20 mm de cada lado, do raio e da espessura: 300 + 40 por 100 e 200 + 40 por 60
    assert sorted(medidas(s) for _l, s in exata.secoes) == [(240.0, 60.0), (340.0, 100.0)]
    # o corte vai de ponta a ponta da chapa aberta: 300 + 2 × (arco + 80) e 200 + 2 × (arco + 40)
    assert sorted(round(math.dist(q[:2], q[2:])) for q, _s in exata.secoes) == [round(200 + 2 * (1000 * ARCO + 40)), round(300 + 2 * (1000 * ARCO + 80))]


def test_a_secao_tem_a_area_da_faixa(g):  # noqa: F811
    """A área da seção é a do comprimento aberto vezes a espessura, a menos das facetas do arco."""
    for (x1, y1, x2, y2), s in cs.chapa_exata(g.e, bandeja(g)).secoes:
        assert abs(ps._area(s)) == pytest.approx(8.0 * math.dist((x1, y1), (x2, y2)), rel=0.005)  # noqa: SLF001


def test_paralelas_continuam_com_a_secao_de_antes(g):  # noqa: F811
    exata = cs.chapa_exata(g.e, bandeja(g, frontais=()))
    assert exata.secoes == () and medidas(exata.dobra) == (340.0, 100.0)


def test_espelhada_tem_as_mesmas_secoes(g):  # noqa: F811
    c = bandeja(g, frontais=(0,))
    a = cs.chapa_exata(g.e, c)
    b = replace(c, u=(-1.0, 0.0, 0.0), v=Y, contorno=[(-x, y) for x, y in c.contorno],
                dobras=[(-x2, y2, -x1, y1, -h, r) for x1, y1, x2, y2, h, r in c.dobras])
    b = cs.chapa_exata(g.e, b)
    assert a == b and a.secoes == b.secoes and len(a.secoes) == 2


# --- a prancha ----------------------------------------------------------------------------------------------------------
def textos_da_ficha(e, ident):
    from estructo.aplicacoes import metalica_conjuntos as mj
    from estructo.aplicacoes import metalica_desenho as md
    f = fb.fabricacao(e)
    nome = mj.nome_da_chapa(f.chapas[f.formas_do_modelo[ident]])
    [doc] = md.documentos(e, (), md.Escolha(desenhos=frozenset([nome])))[0]
    return [o.anotacao.texto for o in doc.objetos if o.anotacao is not None and o.anotacao.texto]


def test_a_ficha_da_bandeja_e_a_da_chapa_escareada(g):  # noqa: F811
    c = bandeja(g)
    t = " | ".join(textos_da_ficha(g.e, c.id))
    assert "SEÇÃO A-A (1:5)" in t and "SEÇÃO B-B (1:5)" in t and "SEÇÃO DA DOBRA" not in t
    d = deitada(g, "C9", esp=12.5, furos=[FURO, (0.2, 0.1, 21.0), (0.15, 0.05, 40.0)])
    g.h.executar(tc.escarear(g.e, [d.id], perto={d.id: [(0.1, 0.1), (0.2, 0.1)]}))
    t = textos_da_ficha(g.e, d.id)
    assert any("2 esc. ø37 × 82°" in x for x in t) and sum("ø40" in x for x in t) == 1        # um diâmetro, uma chamada


def test_a_ficha_do_flange_tem_o_circulo_e_nao_as_coordenadas(g):  # noqa: F811
    def volta(raio, n, centro=0.2, inicio=0.0):
        return [(centro + raio * math.cos(2 * math.pi * k / n + inicio), centro + raio * math.sin(2 * math.pi * k / n + inicio)) for k in range(n)]
    furos = [(x, y, 21.0) for x, y in volta(0.15, 8, inicio=math.radians(10.0))]
    disco = deitada(g, "C1", contorno=volta(0.2, 48), furos=furos)
    t = " | ".join(textos_da_ficha(g.e, disco.id))
    assert "8 furos no círculo ø300" in t and "a cada 45°" in t and "DISCO ø400" in t and "Ch ø400 × 8" in t and "o 1º" not in t
    # na chapa quadrada o ângulo do primeiro furo importa: 10° (ou o mesmo, com a chapa girada de 90°, 80° − 45° = 35°)
    quadrada = deitada(g, "C2", contorno=ret(0.4, 0.4), furos=furos)
    t = " | ".join(textos_da_ficha(g.e, quadrada.id))
    assert "o 1º a 10°" in t or "o 1º a 35°" in t
    # a grade de 2 × 3 não é círculo
    grade = deitada(g, "C3", contorno=ret(0.4, 0.4), furos=[(0.1 + 0.07 * i, 0.1 + 0.07 * k, 21.0) for i in range(3) for k in range(2)])
    assert "círculo" not in " | ".join(textos_da_ficha(g.e, grade.id))
