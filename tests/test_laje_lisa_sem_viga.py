"""L.10n5 (28/11/2026, D-504): laje lisa nervurada sem viga de contorno, pilares de borda e de canto. Oráculos à mão,
sem o código do Estructo:

1. Painel com borda livre: o lado sem viga vira apoio «livre» (b = 0, cobrimento da laje); sem a opção (maciça), erro.
2. Apoio G11 com a laje rente à face do pilar: a barra da borda corre SOBRE a face (não entra no pilar). A mola é a da
   D-186 com a corda medida ao longo da face: pilar 20 × 20 rente, d = mín(corda 0,20; 1,5·h = 0,45) = 0,20 m. Barra
   em y (t = (0, ±1)): RX,RX = k_n + k_z·(d/2)², com k_n = 4·(b·d³/12)·Σ/g_rot e k_z = b·d/L/g_z; no topo do pilar
   (só o lance de baixo) Σ = 1/L, então RX,RX / UZ,UZ = (d²/3)·(g_z/g_rot) + d²/4; com g_rot = g_z (padrão 4 e 4):
   7·d²/12 = 7·0,04/12 = 0,023333 m².
3. Capitel equivalente (hipótese da D-504): faixa (−0,1; −0,1) a (12,1; 0,8), lado menor s = 0,9; pilares com
   centroide em x = 0, 6 e 12 (y = 0): quadrados de meio lado 0,9 dentro da faixa → P1 (−0,1; −0,1; 0,9; 0,8),
   P2 (5,1; −0,1; 6,9; 0,8), P3 (11,1; −0,1; 12,1; 0,8). Vãos fora deles (VRd1): x de 0,9 a 5,1 e de 6,9 a 11,1.
   Dois pilares a 1,0 m (x = 0 e 1): o meio entre eles, 0,5, separa os dois.
4. Nervura na face só onde a face dá para as cubetas: perfil da D-503 (m− = 30 kN·m/m nas faces 5,2 e 6,8), intereixo
   0,61: com as duas faces dentro da faixa maciça, Md = 0; com a face 6,8 nas cubetas, Md = 30 × 0,61 = 18,3 kN·m.
"""
from __future__ import annotations

import math
from types import SimpleNamespace

import pytest

from estructo import criterios as cr
from estructo.analitico import grelha as gr
from estructo.lajes import dimensionamento as dm
from estructo.lajes import memoria as mem
from estructo.lajes import nervurada as nv
from estructo.lajes import painel as pn
from estructo.lajes import processamento as lpr
from estructo.modelo import Criterio, Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el
from estructo.modelo import enchimentos as en
from estructo.modelo.comandos_modelador import _vazios_fora
from estructo.puncao import do_modelo as pdm
from tests.test_fatia_laje_nervurada import FORMA, _pilar, _retangulo
from tests.test_laje_lisa_nervurada import PAR, PERFIL

pytestmark = pytest.mark.usefixtures("celulas_antes_d2414_modulo", "padroes_antes_da_d2240_modulo")   # D-2240: oráculos com os padrões de antes


def sem_viga(faixa=0.8, cap=1.2, carga=3.0, lx=6.0, ly=5.0, h=0.30, borda=0.10):
    """3 × 3 pilares 20 × 20 (P1 a P9) a lx × ly, laje nervurada rente às faces de fora dos pilares (borda livre, sem
    viga nenhuma), faixa maciça de largura `faixa` nas quatro bordas (0: sem faixa, capitel recortado em cada pilar) e
    capitel (2·cap)² sobre o P5."""
    ed = Edificio("Lisa", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                     Pavimento("Cobertura", 3.0, 3.0, "Cobertura")])
    proj = Projeto(edificios=[ed])
    fund, cob = ed.pavimentos
    k = 1
    for j in range(3):
        for i in range(3):
            _pilar(ed, f"P{k}", i * lx, j * ly, fund, fund)
            k += 1
    X, Y = 2 * lx, 2 * ly
    cont = _retangulo(-borda, -borda, X + borda, Y + borda)
    vaz = en.distribuir(cont, FORMA, 0.0, en.CriteriosDistribuicao(), vigas=[])
    laje = el.Laje("L1", tipo="Nervurada", contorno=cont, espessura=h, nervura=el.NervuraLaje(FORMA, 0.05, 0.0, 0.0, vaz))
    laje.cargas.append(el.CargaAplicada(valor=carga, descricao="revestimento"))
    if faixa > 0:
        caps = [_retangulo(-borda, -borda, X + borda, faixa), _retangulo(-borda, Y - faixa, X + borda, Y + borda),
                _retangulo(-borda, faixa, faixa, Y - faixa), _retangulo(X - faixa, faixa, X + borda, Y - faixa)]
    else:
        caps = [_retangulo(max(-borda, i * lx - cap), max(-borda, j * ly - cap), min(X + borda, i * lx + cap),
                           min(Y + borda, j * ly + cap)) for j in range(3) for i in range(3) if (i, j) != (1, 1)]
    caps.append(_retangulo(lx - cap, ly - cap, lx + cap, ly + cap))
    for c in caps:
        laje.nervura.vazios, _ = _vazios_fora(laje, c)
    laje.nervura.capiteis = caps
    cob.lajes.append(laje)
    return proj, ed, cob


@pytest.fixture(scope="module")
def processada(padroes_antes_da_d2240_modulo):
    proj, ed, cob = sem_viga()
    lp = lpr.processar_pavimento(proj, ed, cob.id).lajes[cob.lajes[0].id]
    return proj, ed, cob, lp


@pytest.fixture(scope="module")
def pelo_medio(padroes_antes_da_d2240_modulo, capitel_pelo_medio):
    """A mesma laje com o negativo do capitel pelo momento médio (antes da D-4330), para os oráculos dele."""
    proj, ed, cob = sem_viga()
    capitel_pelo_medio(proj, ed)
    return proj, ed, cob, lpr.processar_pavimento(proj, ed, cob.id).lajes[cob.lajes[0].id]


# --- 1: painel com borda livre --------------------------------------------------------------------------------------
def test_painel_com_borda_livre():
    from estructo.modelo import pavimento_tipo as pt
    _proj, ed, cob = sem_viga()
    lida = pt.ler(cob.lajes[0], cob.id, 1)
    with pytest.raises(pn.ErroPainel, match="L.7c"):
        pn.painel(ed, cob, lida, lambda v: 0.025)
    p = pn.painel(ed, cob, lida, lambda v: 0.025, cobrimento_borda=0.025)
    assert all(a.livre and a.b == 0.0 and a.cobrimento == 0.025 for a in p.apoios.values())
    # a barra da região que chega na borda livre para a um cobrimento dela, sem «encostar» (tem o negativo próprio)
    a, b, encosta = nv.extensao_na_regiao(p, (-0.1, -0.1, 12.1, 0.8), "x", 0.025)
    assert (a, b, encosta) == (pytest.approx(-0.075), pytest.approx(12.075), False)


# --- 2: apoio G11 com a barra rente à face --------------------------------------------------------------------------
@pytest.mark.usefixtures("malha_da_nervurada_antes_d2995")
def test_g11_com_a_barra_da_borda_sobre_a_face_do_pilar():
    proj, ed, cob = sem_viga()
    s = gr.gerar(proj, ed, cob.id)
    assert not [d for d in s.diagnosticos if d.codigo == "K3-G11-SEM-REGRA"]
    p1 = next(p for p in ed.pilares if p.nome == "P1")
    rot = cr.POR_CHAVE["grelha_g11_divisor_rotacao"].padrao
    gz = cr.POR_CHAVE["grelha_g11_divisor_z"].padrao
    d = 0.20
    oraculo = d * d / 3.0 * gz / rot + d * d / 4.0
    achou = False
    for v in s.vinculos:
        if v.origem[0].elemento_id != p1.id:
            continue
        no = next(n for n in s.nos if n.id == v.no)
        if (round(no.x, 3), round(no.y, 3)) != (-0.1, 0.1):          # na quina, a barra da borda (x = −0,1) em y
            continue
        k = {(a, b): kk for a, b, kk in v.mola_regra.coeficientes}
        assert k[("RX", "RX")] / k[("UZ", "UZ")] == pytest.approx(oraculo, rel=1e-9)
        assert oraculo == pytest.approx(7 * 0.04 / 12) if rot == gz else True
        achou = True
    assert achou


# --- 3: capitel equivalente e vãos da faixa -------------------------------------------------------------------------
def _quadrado(cx, cy, a=0.1):
    return [(cx - a, cy - a), (cx + a, cy - a), (cx + a, cy + a), (cx - a, cy + a)]


def test_capiteis_equivalentes_e_vaos():
    caixa = (-0.1, -0.1, 12.1, 0.8)
    eqs = nv.capiteis_equivalentes(caixa, [("P1", _quadrado(0, 0)), ("P2", _quadrado(6, 0)), ("P3", _quadrado(12, 0))])
    assert eqs["P1"] == pytest.approx((-0.1, -0.1, 0.9, 0.8))
    assert eqs["P2"] == pytest.approx((5.1, -0.1, 6.9, 0.8))
    assert eqs["P3"] == pytest.approx((11.1, -0.1, 12.1, 0.8))
    vaos = nv._vaos_entre(caixa, list(eqs.values()))
    assert [(round(v[0], 6), round(v[2], 6)) for v in vaos] == [(0.9, 5.1), (6.9, 11.1)]
    perto = nv.capiteis_equivalentes(caixa, [("A", _quadrado(0, 0)), ("B", _quadrado(1, 0))])
    assert perto["A"][2] == pytest.approx(0.5) and perto["B"][0] == pytest.approx(0.5)


# --- 4: nervura na face só onde há cubetas --------------------------------------------------------------------------
def test_nervura_na_face_so_na_face_das_cubetas():
    sec = SimpleNamespace(bw_inferior=0.09, intereixo=0.61)
    for faces, md in (((False, False), 0.0), ((False, True), 18.3), ((True, False), 18.3)):
        n = dm.Camada(nv.PAPEL_MACICO_NEG, "x", dm.SUPERIOR, md=30.0, d=0.26, as_calc=2.0, as_min=2.5, s_max=0.20,
                      bitola=6.3, espacamento=0.12)
        r = nv.DirecaoMacico("x", 0.0, "", 30.0, 0.0, 0.26, 0.0, 0.0, 0.0, negativo=n, sobre_pilar="P2")
        nv.negativo_sobre_pilar(r, PERFIL, 5.2, 6.8, sec, 0.30, PAR, faces=faces)
        assert r.md_nervura_face == pytest.approx(md)
        assert r.negativo_de == pytest.approx((3.6765, 8.3901) if md else r.negativo_de, abs=5e-4)


# --- processamento da laje lisa sem viga -------------------------------------------------------------------------
def test_faixa_da_borda_com_um_negativo_por_pilar(pelo_medio):
    _proj, _ed, _cob, lp = pelo_medio
    assert lp.erro is None and lp.nervurada is not None
    assert all(a.livre for a in lp.painel.apoios.values())
    faixa = next(r for r in lp.nervurada.regioes if r.pilares == ("P1", "P2", "P3"))
    rx = faixa.direcoes["x"]
    assert rx.negativo is None and not rx.sobre_pilar                    # o VRd1 vale fora dos pilares
    por = {n.pilar: n for n in rx.negativos_pilar}
    assert set(por) == {"P1", "P2", "P3"}
    p2 = por["P2"]
    assert p2.caixa == pytest.approx((5.1, -0.1, 6.9, 0.8))
    # o pilar interno da borda tem o maior negativo; a barra cobre o capitel equivalente e fica dentro da laje
    assert p2.m_neg > max(por["P1"].m_neg, por["P3"].m_neg)
    assert p2.de[0] < 5.1 and p2.de[1] > 6.9 and -0.1 < p2.de[0] and p2.de[1] < 12.1
    assert p2.faixa == pytest.approx((-0.1, 0.8))
    # o P4 sozinho na faixa da esquerda: capitel equivalente (meio lado 0,9 na faixa de 0,9) e negativo só junto dele
    esq = next(r for r in lp.nervurada.regioes if r.pilares == ("P4",))
    p4 = esq.direcoes["y"].negativos_pilar[0]
    assert p4.caixa == pytest.approx((-0.1, 4.1, 0.8, 5.9))
    assert 0.8 < p4.de[0] < 4.1 and 5.9 < p4.de[1] < 9.2
    # as barras: um negativo por pilar na armação
    negs = [p for p in lp.armacao.posicoes if p.papel == nv.PAPEL_MACICO_NEG]
    assert len(negs) >= 3 + 3 + 1 + 1 + 1


def test_memoria_da_faixa_com_pilares(pelo_medio):
    _proj, _ed, _cob, lp = pelo_medio
    faixa = next(r for r in lp.nervurada.regioes if r.pilares == ("P1", "P2", "P3"))
    texto = "\n".join(mem._regiao_txt(faixa, mem._Fmt(), PAR).linhas)
    assert "D-504" in texto and "sobre o P2: capitel equivalente" in texto and "VRd1 só fora" in texto


def test_puncao_nos_pilares_de_borda_e_canto(processada):
    from estructo.vigas import processamento as vp
    proj, ed, cob, _lp = processada
    proc = vp.resolver_grelha(proj, ed, cob.id)
    pos = {}
    for p in ed.pilares:
        r = pdm.puncao_do_pilar(proj, ed, cob.id, p, proc)
        pos[p.nome] = (r.posicao, r.entrada.pilar.livres)
    assert pos["P1"][1] == frozenset({"inferior", "esquerda"})
    assert pos["P2"][1] == frozenset({"inferior"})
    assert pos["P9"][1] == frozenset({"superior", "direita"})
    assert pos["P5"][1] == frozenset()


@pytest.mark.usefixtures("nervuras_sem_faixas_antes_d2641", "malha_da_nervurada_antes_d2995")
def test_sem_faixa_na_borda_o_erro_sugere_a_faixa():
    proj, ed, cob = sem_viga(faixa=0.0, cap=0.8)
    lp = lpr.processar_pavimento(proj, ed, cob.id).lajes[cob.lajes[0].id]
    assert lp.erro is not None and "faixa maciça na borda livre" in lp.erro


# --- 9: dobra para baixo e para dentro na borda livre (pedido de 28/11/2026, D-504 item 9) ---------------------------
def test_negativo_na_borda_livre_dobra_para_baixo_e_volta_para_dentro(processada):
    """Oráculo manual: h = 30 cm e cobrimento 2,5 cm → perna = 30 − 2·2,5 = 25 cm. Retorno pela NBR 6118, figura 20.1:
    ≥ 2h = 60 cm e ≥ ℓb. ℓb (9.4.2.4) com C30, CA-50, boa aderência: fctd = 0,7·0,3·30^(2/3)/1,4 = 1,448 MPa,
    fbd = 2,25·1,448 = 3,259 MPa, fyd = 434,8 MPa → ℓb = ø/4·434,8/3,259 = 33,4·ø: ø8 = 26,7 cm, ø10 = 33,4 cm,
    ø12,5 = 41,7 cm, todos < 60 → retorno = 60 cm. Só o ferro de cima, só na ponta que chega à borda livre; C = reta +
    25 + 60 por ponta dobrada."""
    from estructo.concreto import ancoragem as anc
    assert anc.lb(30.0, 12.5) / 10 == pytest.approx(41.7, abs=0.1)
    _proj, _ed, _cob, lp = processada
    negs = [p for p in lp.armacao.posicoes if p.papel == nv.PAPEL_MACICO_NEG]
    na_borda = [p for p in negs if any(p.retornos)]
    assert na_borda, "nenhum negativo de borda livre ganhou o retorno"
    for p in negs:
        for perna, volta in zip((p.trechos[0], p.trechos[-1]), p.retornos):
            assert (perna, volta) in ((0, 0), (25, 60))
        assert p.comprimento_cm == sum(p.trechos) + sum(p.retornos)
    # o negativo do capitel central (P5) fica longe das bordas: reto, sem retorno
    assert any(not any(p.retornos) and p.trechos[0] == p.trechos[-1] == 0 for p in negs)
    # o ferro de baixo nunca ganha retorno
    assert all(p.retornos == (0, 0) for p in lp.armacao.posicoes if p.face != dm.SUPERIOR)


def test_retorno_segue_o_criterio():
    proj, ed, cob = sem_viga()
    proj.criterios.append(Criterio("lajes_borda_livre_retorno", 3.0, "edifício", ed.id))
    lp = lpr.processar_pavimento(proj, ed, cob.id).lajes[cob.lajes[0].id]
    voltas = {v for p in lp.armacao.posicoes for v in p.retornos if v}
    assert voltas == {90}                                                 # 3,0·h = 90 cm > ℓb


# --- 10: as 2 barras ao longo da borda livre nos cantos do U (NBR 6118, figura 20.1; D-504 item 10) --------------------
def test_barras_da_borda_livre_nos_cantos_do_u(processada):
    """Oráculo: cada negativo com retorno numa ponta ganha uma posição de 2 barras retas (os cantos de cima e de baixo
    do U), na direção da borda, com a bitola do U, e comprimento = a largura da faixa do U menos o que passa do
    cobrimento da laje (a barra não sai da laje: |e0|, |e1| dentro de f0 + c e f1 − c)."""
    _proj, _ed, _cob, lp = processada
    negs = [p for p in lp.armacao.posicoes if p.papel == nv.PAPEL_MACICO_NEG and any(p.retornos)]
    bordas = [p for p in lp.armacao.posicoes if p.papel == nv.PAPEL_BORDA_LIVRE]
    assert len(bordas) == sum(1 for p in negs for f in p.faixas for r in p.retornos if r)
    for b in bordas:
        assert b.quantidade == 2 and b.face == dm.SUPERIOR and b.trechos[0] == b.trechos[2] == 0
        assert b.bitola in {p.bitola for p in negs}
        (xa, ya), (xb, yb) = b.faixas[0].eixo
        f0, f1 = lp.painel.faces(b.direcao)
        u0, u1 = (xa, xb) if b.direcao == "x" else (ya, yb)
        assert f0 + 0.025 - 1e-9 <= u0 < u1 <= f1 - 0.025 + 1e-9
        assert b.trechos[1] == math.ceil(round((u1 - u0) * 100, 6))


def test_detalhe_tipico_da_borda_livre_na_planta_negativa(processada):
    """As barras da borda só na relação (a planta não as desenha) e o detalhe «BORDA LIVRE» abaixo da planta, com a
    descrição «2 N.. ø 8 C=..» de cada posição e o U que elas acompanham."""
    from estructo.aplicacoes import laje_desenho as ld
    _proj, ed, cob, lp = processada
    doc = ld.documento(ed, cob, [lp], dm.SUPERIOR)
    textos = [o.anotacao.texto for o in doc.objetos if o.anotacao is not None]
    assert ld.TITULO_BORDA_LIVRE in textos
    bordas = [o.ferro for o in doc.objetos if o.ferro is not None and o.ferro.so_relacao]
    assert bordas and all(f.quantidade == 2 for f in bordas)
    assert all(any(t.startswith(f"2 N{f.marca} ø") for t in textos) for f in bordas)
    assert any(t.endswith("(U)") for t in textos)


def test_planta_negativa_sem_texto_sobre_texto_nem_sobre_linha(processada):
    """Regra do Eng. Rodrigo (textos afastados das linhas de ferro e de cota; revisão de 29/11/2026): na planta da
    negativa da laje lisa sem viga nenhum texto cai sobre outro (nem os do próprio ferro: a chamada e a largura «(L)»
    da faixa, os dois «60» dos retornos no canto) nem sobre a linha de outro ferro (a barra que cruza o U no meio da
    borda livre)."""
    from estructo.aplicacoes import laje_desenho as ld
    from estructo.desenho import ferro_desenho as fd
    _proj, ed, cob, lp = processada
    doc = ld.documento(ed, cob, [lp], dm.SUPERIOR)
    mm = ld.E / 1000.0
    caixas, linhas = [], []
    for o in doc.objetos:
        if o.anotacao is not None and o.anotacao.tipo == "Texto":
            q = ld._caixa_texto(o.anotacao, mm, False)
            caixas.append((None, o.anotacao.texto, min(c[0] for c in q), min(c[1] for c in q), max(c[0] for c in q),
                           max(c[1] for c in q)))
        if o.ferro is None or o.ferro.so_relacao:
            continue
        r = fd.representacao(o.ferro, ld.E, formato=fd.FORMATO_LAJE)
        for t in r.textos:
            q = ld._caixa_texto(t, mm, True)
            caixas.append((o.ferro, t.texto, min(c[0] for c in q), min(c[1] for c in q), max(c[0] for c in q),
                           max(c[1] for c in q)))
        linhas += [(o.ferro, s) for pr in r.eixo if pr.tipo in ("Linha", "Polilinha")
                   for s in zip(pr.pontos, pr.pontos[1:])]
    for i, a in enumerate(caixas):
        for b in caixas[i + 1:]:
            assert not (a[2] < b[4] and b[2] < a[4] and a[3] < b[5] and b[3] < a[5]), (a[1], b[1])
        for g, s in linhas:
            if g is not a[0]:
                assert not ld._seg_no_retangulo(s[0], s[1], a[2:]), (a[1], g.marca)
