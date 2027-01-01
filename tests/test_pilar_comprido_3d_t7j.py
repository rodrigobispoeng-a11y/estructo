"""T.7j: o pilar comprido importado do TQS abre em 3D com as barras e os grampos do desenho do TQS.

Desenho sintético (nenhum arquivo do TQS no repositório), no formato de docs/inventario/TQS-DWG-FERROS.md. Caso: P1 40 × 80,
c = 2,5, um lance de 300, 12 ø20 com 3 barras na face de 40 e 5 na de 80, estribo e grampos ø6,3 c/20. À mão:
- eixo das barras a 2,5 + 0,63 + 1,0 = 4,13 cm da face: x = −15,87; 0; 15,87 e y = −35,87; −17,935; 0; 17,935; 35,87;
- estribo de 35 × 75 (40 − 5 e 80 − 5). Camadas: 15 no lance (300/20) e 2 na fundação (40/20);
- o TQS põe um grampo de 35 em cada barra intermediária da face de 80 (3) e liga a barra do meio de cada face de 40 às
  vizinhas dos cantos com 4 inclinados: √(15,87² + 17,935²) = 23,95 entre os eixos; por fora das barras e dos estribos,
  23,95 + 2,0 + 2 · 0,63 = 27,2 cm. São 7 por camada: 17 · 3 = 51 de 35 e 17 · 4 = 68 de 27,2.
Contando os grampos sem ler onde estão, 7 por camada davam o arranjo errado e o 3D não abria."""
from __future__ import annotations

import dataclasses
import math
import struct

import pytest
from test_tqs_armadura_pilares import _f
from test_tqs_dwg_ferros import _dwg, _ferro

from estructo.aplicacoes import pilar_detalhe as pdt
from estructo.colisao import colocacao as co
from estructo.pilares import armacao as ar
from estructo.tqs import armadura_pilares as tp
from estructo.tqs.dwg_ferros import ler_dwg_tqs

XS, YS = (-15.87, 0.0, 15.87), (-35.87, -17.935, 0.0, 17.935, 35.87)
BARRAS = [(x, y) for y in (YS[0], YS[-1]) for x in XS] + [(x, y) for x in (XS[0], XS[-1]) for y in YS[1:-1]]
INCLINADOS = [((0, 1), (1, 0)), ((1, 0), (2, 1)), ((0, 3), (1, 4)), ((1, 4), (2, 3))]
NA_SECAO = [["d", 0, 1, 1, 0], ["d", 0, 3, 1, 4], ["d", 1, 0, 2, 1], ["d", 1, 4, 2, 3], ["y", 1], ["y", 2], ["y", 3]]


def _insercao(x, y, bloco=7):
    return struct.pack("<BBHHHH2d", 14, 0, 26, 224, 0, bloco, x, y)


def _poligonal(n, qtd, pontos, linhas):
    b = bytearray(_ferro(n, 4, qtd, 1, 6.3, linhas=linhas))
    q = len(b) + 16
    b += struct.pack("<3ii", 220, -1, -1, len(pontos))
    for x, y in pontos:
        b += struct.pack("<ii", q + 44, 36) + struct.pack("<2d", x, y) + b"\0" * 20
        q += 44
    return bytes(b + b"\0" * 32)


def _desenho(deitada=False, barras=BARRAS):
    """O desenho com o croqui de cada ferro longe da seção e a seção em volta de (300, 200); deitada: a face de 80 na horizontal."""
    def t(p):
        return (p[1], p[0]) if deitada else p
    cx, cy = 300.0, 200.0
    ferros = [_poligonal(3, 17, [t(p) for p in ((-17.5, 37.5), (-17.5, -37.5), (17.5, -37.5), (17.5, 37.5))],
                         [(50.0, 50.0), (cx, cy)]),
              _poligonal(4, 51, [t((-17.5, 0.0)), t((17.5, 0.0))],
                         [(80.0, 50.0)] + [(cx + t((0.0, y))[0], cy + t((0.0, y))[1]) for y in YS[1:-1]])]
    for (ia, ja), (ib, jb) in INCLINADOS:
        a, b = (XS[ia], YS[ja]), (XS[ib], YS[jb])
        alem = (27.21 / math.dist(a, b) - 1.0) / 2.0                 # a ponta passa a barra e o estribo
        p, q = ((u[0] + alem * (u[0] - v[0]), u[1] + alem * (u[1] - v[1])) for u, v in ((a, b), (b, a)))
        ferros.append(_poligonal(5, 17, [t(p), t(q)], [(90.0, 50.0), (cx, cy)]))
    return ler_dwg_tqs(_dwg(ferros, extras=b"".join(_insercao(cx + t(p)[0], cy + t(p)[1]) for p in barras)))


def _dados(secao=True, inclinado=27.2):
    lida = {"secao": tp.dados_do_pilar(_desenho())["ferros"][0]["secao"]} if secao else {}
    return {"arquivo": "x.DWG", "avisos": [], "cobrimento": 2.5, "niveis": [[0, 0.0], [1, 300.0]], "escala": 1.0,
            "faixas": [[-40.0, 0.0, 20.0], [0.0, 300.0, 20.0]],
            "ferros": [_f(1, 0, 12, 20.0, 0.0, 297.0), _f(2, 0, 12, 20.0, -40.0, 130.0),
                       _f(3, 4, 17, 6.3, 150.0, poligono=[(0, 75), (0, 0), (35, 0), (35, 75)], **lida),
                       _f(4, 4, 51, 6.3, 160.0, poligono=[(0, 0), (35, 0)]),
                       _f(5, 4, 68, 6.3, 170.0, poligono=[(0, 0), (inclinado * 15.87 / 23.949, inclinado * 17.935 / 23.949)])]}


def _importado(dados, b=0.40, h=0.80):
    la = ar.LanceArmacao("Tipo", 0.0, 3.0, b, h, 4, 12.5, 6.3, 0.15, arranjo=(2, 2))
    arm = ar.armar_pilar([la], fck=30.0, cobrimento=0.025, prolongamento_topo=0.0, embutimento_arranque=0.40, aco_estribo="CA-50")
    lances, arm, _avisos = tp.armacao_importada([la], arm, dados, ["Fundação", "Tipo"])
    return lances, arm


def _3d(lances, arm):
    return co.barras_pilar({"nome": "P1", "lances": lances, "armacao": arm, "arranjos": [la.arranjo for la in lances],
                            "cobrimento": 0.025, "aco": "CA-50", "aco_estribo": "CA-50"})


def test_barras_e_grampos_lidos_da_secao_do_desenho():
    des = _desenho()
    assert len(des.simbolos) == 12 and des.simbolos[0] == pytest.approx((284.13, 164.13, 224))
    assert tp.dados_do_pilar(des)["ferros"][0]["secao"] == {"lados": [35.0, 75.0], "arranjo": [3, 5], "grampos": NA_SECAO}
    # com a barra do meio fora das quatro faces a seção não é lida (L, U e outras)
    fora = tp.dados_do_pilar(_desenho(barras=[*BARRAS, (0.0, 0.0)]))["ferros"][0]
    assert "secao" not in fora


def test_secao_deitada_no_desenho_vai_para_os_lados_do_pilar():
    lida = tp.dados_do_pilar(_desenho(deitada=True))["ferros"][0]["secao"]
    assert lida["lados"] == [75.0, 35.0] and lida["arranjo"] == [5, 3]
    em_pe = ar.LanceArmacao("Tipo", 0.0, 3.0, 0.40, 0.80, 12, 20.0, 6.3, 0.20)
    r = tp._secao_do_lance(em_pe, 12, lida, 7, {35.0, 27.2})
    assert r["arranjo"] == (3, 5) and {tuple(sorted(g[1:])) for g in r["grampos_lidos"] if g[0] == "d"} == \
        {tuple(sorted(g[1:])) for g in NA_SECAO if g[0] == "d"}
    salvo = dataclasses.replace(em_pe, grampos_lidos=[list(g) for g in r["grampos_lidos"]])            # como volta do arquivo
    assert hash(salvo) == hash(dataclasses.replace(em_pe, grampos_lidos=r["grampos_lidos"]))
    assert sorted(g for g in r["grampos_lidos"] if g[0] != "d") == [("y", 1), ("y", 2), ("y", 3)]


def test_3d_com_os_grampos_retos_e_inclinados_do_tqs():
    lances, arm = _importado(_dados())
    assert lances[0].arranjo == (3, 5) and lances[0].grampos_lidos
    medidas = {p.numero: (p.medidas_cm, p.quantidade) for p in arm.posicoes if p.tipo == "grampo"}
    assert medidas == {4: ((35.0,), 51), 5: ((27.2,), 68)}
    barras, _h, _c = _3d(lances, arm)
    por_n = {n: [b for b in barras if b.marca == n] for n in range(1, 6)}
    assert {n: len(v) for n, v in por_n.items()} == {1: 12, 2: 12, 3: 17, 4: 51, 5: 68}
    # cada inclinado encosta nas duas barras que prende, (20 + 6,3)/2 = 13,15 mm do eixo delas, e em nenhuma outra
    z_meio = [b for b in por_n[5] if 1.5 < b.pontos[0][2] < 1.7]
    assert len(z_meio) == 4
    presas = set()
    for b in z_meio:
        (xa, ya, _), (xb, yb, _) = b.pontos
        comp = math.hypot(xb - xa, yb - ya)
        dist = {(i, j): abs((xb - xa) * (y / 100 - ya) - (yb - ya) * (x / 100 - xa)) / comp
                for i, x in enumerate(XS) for j, y in enumerate(YS) if (x, y) in BARRAS}
        perto = sorted(dist, key=dist.get)[:2]
        # as de canto assentam na dobra do estribo; as presas pelos inclinados não são de canto
        assert [dist[k] for k in perto] == pytest.approx([0.01315] * 2, abs=1e-4)
        presas.add(tuple(sorted(perto)))
        assert max(abs(xa), abs(xb)) <= 0.40 / 2 - 0.025 and max(abs(ya), abs(yb)) <= 0.80 / 2 - 0.025
    assert presas == {tuple(sorted(p)) for p in INCLINADOS}


def test_3d_sem_choque_entre_os_grampos_os_estribos_e_as_barras():
    from estructo.colisao import hospedeiro as hp
    from estructo.colisao import ocorrencias as oc
    barras, hosp, contatos = _3d(*_importado(_dados()))
    # acima da emenda com o arranque (90 cm): só estribos, grampos e barras do lance
    lance = [b for b in barras if b.marca in (1, 3, 4, 5) and min(p[2] for p in b.pontos) > 1.0 or b.marca == 1]
    choques = [o for o in oc.verificar(lance, hp.prismas(hosp), contatos) if o.classe == "C1"]
    assert choques == []


def test_arranque_separado_do_primeiro_lance_no_3d():
    """N2 entra 40 cm na fundação e sobe 90 (C = 130); N1 nasce no nível com C = 297. Antes o 3D recusava (D-317)."""
    barras, _h, contatos = _3d(*_importado(_dados()))
    arr, lance = ([b for b in barras if b.marca == n] for n in (2, 1))
    assert {(round(b.pontos[0][2], 3), round(b.pontos[-1][2], 2)) for b in arr} == {(-0.40, 0.90)}
    assert {(round(b.pontos[0][2], 3), round(b.pontos[-1][2], 2)) for b in lance} == {(0.0, 2.97)}
    # o arranque reto do TQS fica reto; com dobra no pé, a dobra é a dele
    assert all(b.pontos[0][:2] == pytest.approx(b.pontos[1][:2]) for b in arr)
    dados = _dados()
    dados["ferros"][1].update(reto=130.0, dobra_ini=25.0)
    assert _importado(dados)[1].gancho_arranque_cm == 25
    # na emenda as duas ficam lado a lado (engarrafadas), e não uma dentro da outra
    for a in arr:
        b = min(lance, key=lambda b: math.dist(a.pontos[0][:2], b.pontos[0][:2]))
        assert math.dist(a.pontos[-1][:2], b.pontos[0][:2]) >= 0.020 - 1e-6
        assert frozenset((a.id, b.id)) in contatos


def test_corte_em_planta_so_com_os_grampos_do_tqs():
    """A 18.2.4 pediria outro grampo, na barra do meio da face de 40; o desenho do TQS não o tem e o corte também não."""
    lances, arm = _importado(_dados())
    doc = pdt.documentos("P1", lances, arm, nivel_base="FUND", cobrimento=0.025, modelo=pdt.MODELO_LANCE, aco_estribo="CA-50")[0]
    assert {(v["nx"], v["ny"]) for v in doc.aplicacao["barras_secao"].values()} in ({(3, 5)}, {(5, 3)})
    # cada grampo reto são 3 linhas e 2 meias-voltas; cada inclinado, uma linha só: 3 · 5 + 4
    assert len([o for o in doc.objetos if o.conjunto == "N4|N5" and o.primitiva is not None]) == 19


def test_obra_importada_antes_sem_a_secao():
    """Sem a seção gravada: um grampo por barra intermediária da face comprida abre; com inclinados, pede nova importação."""
    dados = _dados(secao=False)
    dados["ferros"] = [f for f in dados["ferros"] if f["n"] != 5]
    dados["ferros"][0]["qtd"] = dados["ferros"][1]["qtd"] = 10                 # 2 × 5 barras, 3 grampos por camada
    lances, arm = _importado(dados)
    assert lances[0].arranjo == (2, 5) and lances[0].grampos_lidos == (("y", 1), ("y", 2), ("y", 3))
    assert len([b for b in _3d(lances, arm)[0] if b.marca == 4]) == 51
    with pytest.raises(ValueError, match="importe a obra do TQS de novo"):
        _3d(*_importado(_dados(secao=False)))


def test_grampo_inclinado_do_editor_no_3d():
    """O grampo inclinado pedido no editor (22/11/2026) também aparece no 3D; antes, o 3D do pilar não abria."""
    la = ar.LanceArmacao("Tipo", 0.0, 3.0, 0.40, 0.80, 12, 20.0, 6.3, 0.20, arranjo=(3, 5), grampos_extra=(("d", 0, 1, 1, 0),))
    arm = ar.armar_pilar([la], fck=30.0, cobrimento=0.025, prolongamento_topo=0.0, embutimento_arranque=0.40, aco_estribo="CA-50")
    g = next(p for p in arm.posicoes if p.tipo == "grampo" and p.medidas_cm == (28.0,))              # 27,2 ao cm de cima
    assert len([b for b in _3d([la], arm)[0] if b.marca == g.numero]) == g.quantidade > 0


def test_grampo_do_editor_no_pilar_importado_nao_fecha_o_3d():
    """O grampo do editor entra no corte; a tabela importada não muda, e o 3D mostra os grampos dela."""
    lances, arm = _importado(_dados())
    for extra in ({"grampos_extra": (("d", 0, 2, 1, 0),)}, {"grampos_extra": (("x", 1),)}, {"grampos_todas": True}):
        com = [dataclasses.replace(la, **extra) for la in lances]
        assert len([b for b in _3d(com, arm)[0] if b.marca in (4, 5)]) == 51 + 68
        assert ar.indices_de_grampos(com[0], set(), set())[1] == {1, 2, 3}
    assert ar.indices_de_grampos(com[0], set(), set())[0] == {1}                       # «todas»: a do meio da face de 40


def _por_numero(barras):
    return {n: sum(b.marca == n for b in barras) for n in {b.marca for b in barras}}


def test_arranque_separado_com_o_grupo_curto_da_fundacao_alta():
    """FR.2c2 (D-1162): fundação de 2,50 m, parte do arranque entra só 90 cm. Cada posição com todas as suas barras no 3D."""
    la = ar.LanceArmacao("Tipo", 0.0, 3.0, 0.40, 0.80, 12, 20.0, 6.3, 0.20, arranjo=(3, 5))
    arm = ar.armar_pilar([la], fck=30.0, cobrimento=0.025, prolongamento_topo=0.0, embutimento_arranque=2.50, arranque_curto_cm=90,
                         arranque_junto=False, aco_estribo="CA-50")
    curto = next(p for p in arm.posicoes if p.curto)
    barras = _3d([la], arm)[0]
    assert _por_numero(barras) == {p.numero: p.quantidade for p in arm.posicoes} and curto.quantidade > 0
    assert {round(b.pontos[0][2], 3) for b in barras if b.marca == curto.numero} == {-0.90}


def test_posicoes_da_mesma_bitola_com_comprimentos_diferentes():
    """Lance com 12 barras e o de cima com 10: 10 N1 de 400 e 2 N2 de 297. As 2 curtas são as do meio das faces de 40, que não
    têm par em cima (2 × 5 barras). 2 chumbadores N3 (100 abaixo e 90 acima do nível) ficam ao lado de barras de cima, no lado
    de dentro: (20 + 20)/2 = 20 mm entre eixos."""
    def la(nivel, base, n, arranjo):
        return ar.LanceArmacao(nivel, base, base + 3.0, 0.40, 0.80, n, 20.0, 6.3, 0.20, arranjo=arranjo, grampos_lidos=())
    lances = [la("T1", 0.0, 12, (3, 5)), la("T2", 3.0, 10, (2, 5))]
    P = ar.PosicaoPilar
    arm = ar.ArmacaoPilar((P(1, "longitudinal", 20.0, 400, 10, ["T1"], quantidades=[10]),
                           P(2, "longitudinal", 20.0, 297, 2, ["T1"], quantidades=[2]),
                           P(3, "chumbador", 20.0, 190, 2, ["T1"], (100, 90), quantidades=[2]),
                           P(4, "longitudinal", 20.0, 297, 10, ["T2"], quantidades=[10]),
                           P(5, "estribo", 6.3, 234, 30, ["T1", "T2"], (35.0, 75.0), 20, [15, 15])),
                          {}, (), (), None, 0, numeracao_fixa=True)
    barras, _h, contatos = co._barras_pilar_no_eixo({"nome": "P1", "lances": lances, "armacao": arm, "arranjos": [(3, 5), (2, 5)],
                                                     "cobrimento": 0.025, "aco": "CA-50", "aco_estribo": "CA-50"})
    assert _por_numero(barras) == {1: 10, 2: 2, 3: 2, 4: 10, 5: 30}
    curtas = [b for b in barras if b.marca == 2]
    assert all(abs(b.pontos[0][0]) < 1e-9 and b.pontos[-1][2] == pytest.approx(2.97) for b in curtas)
    for b in (b for b in barras if b.marca == 3):
        assert (b.pontos[0][2], b.pontos[-1][2]) == (pytest.approx(2.0), pytest.approx(3.9))
        de_cima = min((o for o in barras if o.marca == 4), key=lambda o: math.dist(o.pontos[0][:2], b.pontos[0][:2]))
        assert math.dist(de_cima.pontos[0][:2], b.pontos[0][:2]) == pytest.approx(0.020)
        assert frozenset((b.id, de_cima.id)) in contatos
