"""L.10n4 (28/11/2026, D-503): laje lisa nervurada com capitel maciço sobre o pilar sem viga. Oráculos à mão, sem o
código do Estructo:

1. Momento da faixa (como o TQS nas faixas sobre a região maciça): três alinhamentos de barras em x, larguras
   tributárias 0,6 m; o A (y = 0,1) com M = −12 em u = 0 e 0 em u = 1; o B (y = 0,7) com −6, −3 e 0 em u = 0; 0,5; 1;
   o C (y = 0,4) só de u = 0,6 a 1 (o pilar no meio), −6 e 0; um quarto fora da faixa. M em kN·m (−My):
   - u = 0: (−12 − 6)/1,2 → m− = 15; u = 0,5: (−6 − 3)/1,2 → 7,5;
   - u = 0,6: A = −4,8, B = −2,4 (interpolado), C = −6 → 13,2/1,8 = 7,3333; u = 1: 0;
   - combinação 1,4·G: tudo × 1,4 (envoltória).
2. Zona de m−: perfil (4,0; −5) (4,4; 10) (5,2; 30) (6,8; 30) (7,6; 10) (8,0; −2), região de 5,2 a 6,8:
   momento nulo à esquerda em 4,4 − 0,4·10/15 = 4,1333 e à direita em 7,6 + 0,4·10/12 = 7,9333.
3. Nervura na face da região (compressão embaixo): bw = 9 cm, h = 30 cm, d = 26 cm, C30, CA-50; m− na face = 30
   kN·m/m, intereixo 61 cm → Md = 18,3 kN·m (17.2.2, λ = 0,8, αc = 0,85):
   - μ = 18,3/(0,85·21 428,6·0,09·0,26²) = 0,16514; x = (0,26/0,8)·(1 − √(1 − 2μ)) = 0,059030 m (x/d = 0,227);
   - z = 0,26 − 0,4·0,059030 = 0,236388 m; As = 18,3/(0,236388·434 783) = 1,7806 cm² por nervura → 2,9190 cm²/m;
   - negativo com As,calc 2,0 e mínima 2,5 cm²/m: passa a 2,919; ø5 → 6,7 cm e ø6,3 → 0,3117/2,919 = 10,7 → c/10
     (As,ef = 3,117 cm²/m);
   - ℓb (9.4.2.4): fbd = 3,2587 MPa; ℓb = (6,3/4)·434,78/3,2587 = 210,1 mm; ℓb,nec = 210,1·2,919/3,117 = 196,8 mm
     (9.4.2.5); al = d = 0,26 m (18.3.2.3.1);
   - barra de 4,1333 − 0,26 − 0,1968 = 3,6765 a 7,9333 + 0,26 + 0,1968 = 8,3901 m.
4. Punção no capitel (CalcPunc, 19.5.2.1): pilar interno 20 × 20 cm, C′ a 2d: u = 2·(20 + 20) + 4·π·d; sem momento
   (planta simétrica), τSd = FSd/(u·d) (kN/cm² × 10 = MPa).
"""
from __future__ import annotations

import math
from types import SimpleNamespace

import pytest

from estructo.analitico import combinacoes as cm
from estructo.fundacoes.blocos import cargas as cb
from estructo.lajes import dimensionamento as dm
from estructo.lajes import esforcos as es
from estructo.lajes import memoria as mem
from estructo.lajes import nervurada as nv
from estructo.lajes import processamento as lpr
from estructo.modelo import Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el
from estructo.modelo import enchimentos as en
from estructo.modelo.comandos_modelador import _vazios_fora
from estructo.puncao import do_modelo as pdm
from tests.test_fatia_laje_nervurada import FORMA, _pilar, _retangulo


PAR = dm.ParametrosLaje(30.0, 0.025)


# --- 1: momento da faixa -----------------------------------------------------------------------------------------
def test_momento_da_faixa_medio_na_largura(monkeypatch):
    estacoes = {"A": [(0.0, -12.0), (1.0, 0.0)], "B": [(0.0, -6.0), (0.5, -3.0), (1.0, 0.0)],
                "C": [(0.6, -6.0), (1.0, 0.0)], "D": [(0.0, -100.0), (1.0, -100.0)]}
    alinh = {"A": 0.1, "B": 0.7, "C": 0.4, "D": 2.0}
    barras = [SimpleNamespace(id=k, tipo="grelha_laje", origem=[SimpleNamespace(elemento_id="L")],
                              largura_tributaria=0.6) for k in estacoes]
    snap = SimpleNamespace(barras=barras)
    combs = [SimpleNamespace(nome="1", finalidade=cb.ELU, parcelas=(("G", 1.0),)),
             SimpleNamespace(nome="2", finalidade=cb.ELU, parcelas=(("G", 1.4),))]
    proc = SimpleNamespace(snapshot=snap, combinacoes=combs, resultados={"G": None})
    monkeypatch.setattr(es, "_direcao", lambda b: "x")
    monkeypatch.setattr(es, "_alinhamento", lambda s, b, d, p: alinh[b.id])
    monkeypatch.setattr(cm, "estacoes", lambda s, bid: [(bid, i) for i in range(len(estacoes[bid]))])
    monkeypatch.setattr(cm, "ponto_da_estacao", lambda s, e: (estacoes[e[0]][e[1]][0], alinh[e[0]], 0.0))
    # esforços da estação: índice 4 = My (M = −My)
    monkeypatch.setattr(cm, "esforco_nas_combinacoes", lambda s, r, combs, grupos, comp: [
        [sum(f for _c, f in c.parcelas) * -estacoes[b][i][1] for b, ests in grupos for _b, i in ests] for c in combs if comp == 4])
    perfil = nv.perfil_momento_faixa(proc, SimpleNamespace(laje_id="L"), 0.0, 0.8, "x")
    assert [u for u, _m, _p in perfil] == pytest.approx([0.0, 0.5, 0.6, 1.0])
    assert [m for _u, m, _p in perfil] == pytest.approx([1.4 * 15.0, 1.4 * 7.5, 1.4 * 7.3333333, 0.0])
    # m+ médio: a maior das combinações (aqui a menos negativa, a de 1,0·G)
    assert [p for _u, _m, p in perfil] == pytest.approx([-15.0, -7.5, -7.3333333, 0.0])


# --- 2 e 3: zona de m−, nervura na face e extensão do negativo -------------------------------------------------------
PERFIL = [(4.0, -5.0, 0.0), (4.4, 10.0, 0.0), (5.2, 30.0, 0.0), (6.8, 30.0, 0.0), (7.6, 10.0, 0.0), (8.0, -2.0, 0.0)]


def test_zona_negativa_pelo_momento_nulo():
    assert nv.zona_negativa(PERFIL, 5.2, 6.8) == pytest.approx((4.133333, 7.933333), abs=1e-5)
    assert nv.m_neg_em(PERFIL, 6.0) == pytest.approx(30.0)
    assert nv.m_neg_em(PERFIL, 7.8) == pytest.approx(4.0)
    assert nv.zona_negativa([], 5.2, 6.8) == (5.2, 6.8)


@pytest.mark.norma("NBR 6118", "17.2.2", fronteira=True)
def test_nervura_na_face_e_extensao_do_negativo():
    n = dm.Camada(nv.PAPEL_MACICO_NEG, "x", dm.SUPERIOR, md=30.0, d=0.26, as_calc=2.0, as_min=2.5, s_max=0.20,
                  bitola=6.3, espacamento=0.12)
    r = nv.DirecaoMacico("x", 0.0, "", 30.0, 0.0, 0.26, 0.0, 0.0, 0.0, negativo=n, sobre_pilar="P5")
    sec = SimpleNamespace(bw_inferior=0.09, intereixo=0.61)
    nv.negativo_sobre_pilar(r, PERFIL, 5.2, 6.8, sec, 0.30, PAR)
    assert r.md_nervura_face == pytest.approx(18.3)
    assert r.as_nervura_face == pytest.approx(2.9190, abs=2e-4)
    assert n.as_calc == pytest.approx(2.9190, abs=2e-4)
    assert (n.bitola, n.espacamento) == (6.3, 0.10)
    assert r.negativo_de == pytest.approx((3.6765, 8.3901), abs=5e-4)
    assert not r.avisos
    # sobre o pilar o cortante é da punção: o VRd1 não reprova
    r.v, r.vrd1 = 300.0, 100.0
    assert r.ok


def test_nervura_na_face_que_nao_cabe_avisa():
    n = dm.Camada(nv.PAPEL_MACICO_NEG, "x", dm.SUPERIOR, md=30.0, d=0.26, as_calc=2.0, as_min=2.5, s_max=0.20,
                  bitola=6.3, espacamento=0.12)
    r = nv.DirecaoMacico("x", 0.0, "", 300.0, 0.0, 0.26, 0.0, 2.613, 0.0, negativo=n, sobre_pilar="P5")
    perfil = [(u, 10 * m, p) for u, m, p in PERFIL]
    nv.negativo_sobre_pilar(r, perfil, 5.2, 6.8, SimpleNamespace(bw_inferior=0.09, intereixo=0.61), 0.30, PAR)
    assert any("compressão embaixo" in a for a in r.avisos)


# --- 4: laje lisa nervurada no processamento e na punção ------------------------------------------------------------
def lisa(cap=0.8, carga=3.0, lx=6.0, ly=5.0, h=0.30):
    """2 × 2 vãos (lx × ly), vigas 20 × 60 no contorno, P5 no meio sem viga, capitel (2·cap)² em volta do P5."""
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
    for nome, pts in (("V1", [(0, 0), (X, 0)]), ("V2", [(0, Y), (X, Y)]), ("V3", [(0, 0), (0, Y)]),
                      ("V4", [(X, 0), (X, Y)])):
        cob.vigas.append(el.Viga(nome, b=0.20, h=0.60, pontos=pts))
    vigas = [_retangulo(-0.1, -0.1, X + 0.1, 0.1), _retangulo(-0.1, Y - 0.1, X + 0.1, Y + 0.1),
             _retangulo(-0.1, -0.1, 0.1, Y + 0.1), _retangulo(X - 0.1, -0.1, X + 0.1, Y + 0.1)]
    cont = _retangulo(0.0, 0.0, X, Y)
    vaz = en.distribuir(cont, FORMA, 0.0, en.CriteriosDistribuicao(), vigas=vigas)
    laje = el.Laje("L1", tipo="Nervurada", contorno=cont, espessura=h, nervura=el.NervuraLaje(FORMA, 0.05, 0.0, 0.0, vaz))
    laje.cargas.append(el.CargaAplicada(valor=carga, descricao="revestimento"))
    c = _retangulo(lx - cap, ly - cap, lx + cap, ly + cap)
    laje.nervura.vazios, _ = _vazios_fora(laje, c)
    laje.nervura.capiteis = [c]
    cob.lajes.append(laje)
    return proj, ed, cob


@pytest.fixture(scope="module")
def processada(capitel_pelo_medio):
    proj, ed, cob = lisa()
    capitel_pelo_medio(proj, ed)
    lp = lpr.processar_pavimento(proj, ed, cob.id).lajes[cob.lajes[0].id]
    return proj, ed, cob, lp


def test_capitel_sobre_o_pilar_no_processamento(processada):
    _proj, _ed, _cob, lp = processada
    assert lp.erro is None
    reg = lp.nervurada.regioes[0]
    assert reg.pilares == ("P5",)
    x0, y0, x1, y1 = reg.caixa
    for d, r in reg.direcoes.items():
        u0, u1 = (x0, x1) if d == "x" else (y0, y1)
        assert r.sobre_pilar == "P5" and r.negativo is not None
        # o negativo passa do capitel dos dois lados e fica dentro das vigas
        a, b = r.negativo_de
        assert a < u0 - 0.5 and b > u1 + 0.5
        assert a > -0.1 and b < (12.1 if d == "x" else 10.1)
        # sobre o pilar o VRd1 não vira aviso (a punção verifica)
        assert not any("VRd1" in av for av in r.avisos)
        # K.3d5c (D-1072, aprovado pelo Eng. Rodrigo em 30/11/2026): com o pilar no centroide, como o TQS, o m− do
        # capitel deste caso é a faixa do pilar inteira (q·l2·l1²/8 ≈ 11,2 · 5 · 6²/8 = 252 kN·m em 1,60 m ≈ 157
        # kN·m/m); se a armadura não cabe com barras de laje, a camada avisa
        exigida = max(r.negativo.as_necessaria, r.as_nervura_face)
        assert r.negativo.as_efetiva >= exigida - 1e-9 or any("não cabe" in a for a in r.negativo.avisos)
    # a barra desenhada é a da extensão
    pos = [p for p in lp.armacao.posicoes if p.papel == nv.PAPEL_MACICO_NEG]
    assert {p.direcao for p in pos} == {"x", "y"}
    for p in pos:
        a, b = reg.direcoes[p.direcao].negativo_de
        assert p.trechos[1] == pytest.approx(round((b - a) * 100), abs=1)


def test_momento_medio_e_menor_que_o_pico(processada):
    """O momento da faixa médio na largura do capitel fica abaixo do pico por metro junto do pilar."""
    from estructo.vigas import processamento as vp
    proj, ed, cob, lp = processada
    proc = vp.resolver_grelha(proj, ed, cob.id)
    reg = lp.nervurada.regioes[0]
    for d, r in reg.direcoes.items():
        _mp, _c, pico, _v = nv.esforcos_na_regiao(proc, lp.painel, reg.caixa, d)
        assert 0.0 < r.m_neg < pico


def test_memoria_do_capitel_sobre_o_pilar(processada):
    _proj, _ed, _cob, lp = processada
    texto = mem.texto(mem.memoria_laje(lp))
    assert "verificado pela punção" in texto and "sobre o pilar (L.10n4" in texto


@pytest.mark.norma("NBR 6118", "19.5.2.1", fronteira=True)
@pytest.mark.usefixtures("plastifica_face_ao_eixo")      # D-377: oráculo da regra anterior
def test_puncao_no_capitel_c_linha_a_mao():
    proj, ed, cob = lisa(cap=1.2)
    res, avisos = pdm.processar_pavimento(proj, ed, cob.id)
    assert not avisos
    p5 = next(r for r in res if r.nome == "P5")
    assert p5.posicao == "interno" and p5.entrada.laje.h == pytest.approx(30.0)
    r = p5.resultado
    d = r.d
    assert r.c1.u == pytest.approx(2 * (20 + 20) + 4 * math.pi * d, rel=1e-6)
    f = max(e.f for e in p5.esforcos)
    assert r.c1.tau_sd == pytest.approx(f / (r.c1.u * d) * 10.0, rel=0.01)
    assert not p5.erros_capitel and p5.ok


@pytest.mark.usefixtures("plastifica_face_ao_eixo")      # D-377: oráculo da regra anterior
@pytest.mark.usefixtures("rho_da_puncao_pela_minima")      # L.10n7 (D-506): oráculo com a ρ mínima
def test_capitel_pequeno_para_o_c_linha_e_para_o_c_duas_linhas():
    proj, ed, cob = lisa(cap=0.5)
    res, avisos = pdm.processar_pavimento(proj, ed, cob.id)
    assert not [r for r in res if r.nome == "P5"]
    assert any("capitel não cobre o contorno C′" in a for a in avisos)
    proj, ed, cob = lisa(cap=0.8)
    res, _ = pdm.processar_pavimento(proj, ed, cob.id)
    p5 = next(r for r in res if r.nome == "P5")
    assert p5.resultado.precisa_armadura
    assert p5.erros_capitel and "sai do capitel" in p5.erros_capitel[0] and not p5.ok


def test_desenho_nome_da_laje_e_negativo_fora_do_nome_do_pilar():
    """Nas duas plantas, o nome da laje («L1», «h=30») não cai sobre o nome do pilar no capitel, e a barra do negativo
    do capitel não passa sobre o nome do pilar (regra do Eng. Rodrigo: texto nunca sobre texto nem sobre linha)."""
    from estructo.aplicacoes import laje_desenho as ld
    from estructo.desenho import ferro_desenho as fd
    proj, ed, _cob = lisa(cap=1.2)
    docs, _avisos = ld.documentos(proj, ed)
    mm = ld.E / 1000.0
    for doc in docs:
        if doc.aplicacao.get("face") not in (dm.INFERIOR, dm.SUPERIOR):
            continue
        textos = {}
        for o in doc.objetos:
            if o.anotacao is not None and o.anotacao.tipo == "Texto":
                q = ld._caixa_texto(o.anotacao, mm, False)
                textos.setdefault(o.nivel, []).append(
                    (o.anotacao.texto, (min(c[0] for c in q), min(c[1] for c in q), max(c[0] for c in q),
                                        max(c[1] for c in q))))
        nomes = textos.get(ld.N_NOME, [])
        pilar = [b for nivel, lst in textos.items() if nivel != ld.N_NOME for t, b in lst if t in ("P5", "20/20")]
        assert nomes and pilar
        for _t, a in nomes:
            for b in pilar:
                assert not (a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3])
        for o in doc.objetos:
            if o.ferro is None or o.ferro.vao_chamada != 0.0:
                continue
            r = fd.representacao(o.ferro, ld.E, formato=fd.FORMATO_LAJE)
            eixo = [s for pr in r.eixo if pr.tipo in ("Linha", "Polilinha") for s in zip(pr.pontos, pr.pontos[1:])]
            for b in pilar:
                assert not any(ld._seg_no_retangulo(s[0], s[1], b) for s in eixo)
