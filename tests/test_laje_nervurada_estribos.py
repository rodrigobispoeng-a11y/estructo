"""Fatia 7 de lajes (28/11/2026, D-501): estribos nas nervuras da laje nervurada onde V > VRd1. Oráculos à mão, sem o
código do Estructo:

1. Estribo da nervura (NBR 6118:2023, 19.4.2 → 17.4.2.2, modelo I, α = 90°), nervura bw = 9 cm, h = 26 cm, d = 22,5 cm,
   C30, VSd = 25 kN, 1 ramo de ø 5.0 CA-60, c = 2,5 cm:
   - fcd = 30/1,4 = 21,43 MPa; αv2 = 1 − 30/250 = 0,88; VRd2 = 0,27·0,88·21 428,6·0,09·0,225 = 103,1 kN;
   - fctm = 0,3·30^(2/3) = 2,8966 MPa; fctd = 0,7·2,8966/1,4 = 1,4483 MPa; Vc = Vc0 = 0,6·1448,3·0,09·0,225 = 17,60 kN;
   - fywd ≤ 250 + (435 − 250)·(0,26 − 0,15)/0,20 = 351,75 MPa (19.4.2) < 600/1,15 = 521,7 → 351,75 MPa;
   - Asw/s = (25 − 17,60)/(0,9·0,225·351 750) = 1,039 cm²/m; mínima 0,2·2,8966/600·9 cm·100 = 0,869 cm²/m (17.4.1.1.1);
   - s ≤ 0,196/1,039 = 18,9 cm e s ≤ 0,6·d = 13,5 cm (18.3.3.2, VSd ≤ 0,67·VRd2) → s = 13 cm (cm inteiro para baixo);
   - perna h − 2c = 21 cm; aberto como nos desenhos do TQS (D-2547): gancho 5, base bw − 2c = 4, perna 21 e aba 15 → C = 45 cm;
     com ganchos de 135° (a opção do critério): máx(5φ; 5 cm) + 2,5φ = 6,25 cm (9.4.6.1) → C = 21 + 2·6,25 = 33,5 → 34 cm.
2. Região: da face até onde V volta a VRd1, interpolado entre as estações (perfil sintético, conta à mão no teste).
3. Quantidade: o 1º a s/2 da face; n = teto((L − s/2)/s) + 1.
"""
from __future__ import annotations

import math

import pytest

from estructo.lajes import dimensionamento as dm
from estructo.lajes import nervurada as nv
from tests.test_fatia_laje_nervurada import caso

pytestmark = pytest.mark.usefixtures("vigas_sem_mesa_na_nervurada",      # D-1056: oráculos sem a mesa da capa
                                     "nervurada_linhas_no_intereixo")    # D-1079: linhas no intereixo

SEC = nv.SecaoNervura("x", 0.09, 0.09, 0.26, 0.05, 0.61, 0.61, 0.0)


@pytest.mark.norma("NBR 6118", "19.4.2", fronteira=True)
def test_fywd_da_laje_interpolado():
    assert nv.fywd_laje(0.12) == pytest.approx(250.0)
    assert nv.fywd_laje(0.15) == pytest.approx(250.0)
    assert nv.fywd_laje(0.25) == pytest.approx(342.5)
    assert nv.fywd_laje(0.35) == pytest.approx(435.0)
    assert nv.fywd_laje(0.50) == pytest.approx(435.0)


@pytest.mark.norma("NBR 6118", "17.4.2.2")
def test_estribo_da_nervura_oraculo_manual():
    e = nv.dimensionar_estribos(25.0, SEC, 0.225, 30.0, 0.025, 1, bitolas=(5.0,), s_min=0.07, vrd1=14.0,
                                inicio=0.10, fim=0.78)
    fcd = 30e3 / 1.4
    assert e.vrd2 == pytest.approx(0.27 * 0.88 * fcd * 0.09 * 0.225, rel=1e-3)
    fctm = 0.3 * 30 ** (2 / 3)
    vc = 0.6 * 0.7 * fctm / 1.4 * 1e3 * 0.09 * 0.225
    assert e.vc == pytest.approx(vc, rel=1e-3)
    assert e.fywd == pytest.approx(351.75)
    asw = (25.0 - vc) / (0.9 * 0.225 * 351.75e3) * 1e4
    assert e.asw_calc == pytest.approx(asw, rel=1e-3)
    assert asw == pytest.approx(1.039, abs=2e-3)
    assert e.asw_min == pytest.approx(0.2 * fctm / 600.0 * 9.0 * 100.0, rel=1e-3)
    assert e.s == pytest.approx(0.13)
    assert e.s_max == pytest.approx(0.135)
    assert (e.altura_cm, e.largura_cm, e.lados_cm, e.comprimento_cm) == (21, 0, [5, 4, 21, 15], 45)
    e.forma = nv.FORMA_GANCHOS
    assert e.comprimento_cm == 34
    assert e.ok and not e.avisos
    # 3: L = 0,68 m; o 1º a 6,5 cm: teto((0,68 − 0,065)/0,13) + 1 = 5 + 1 = 6
    assert e.quantidade == math.ceil((0.68 - 0.065) / 0.13) + 1 == 6


def test_estribo_de_dois_ramos_e_bielas():
    e = nv.dimensionar_estribos(25.0, SEC, 0.225, 30.0, 0.025, 2, bitolas=(5.0,))
    # 2 ramos: 4 × 21 (bw − 2c = 9 − 5 = 4 cm); aberto (D-2547): 15 + 21 + 4 + 21 + 15 = 76; fechado: 2·(4 + 21) + 2·6,25 = 62,5 → 63
    assert (e.largura_cm, e.altura_cm, e.lados_cm, e.comprimento_cm) == (4, 21, [15, 21, 4, 21, 15], 76)
    e.forma = nv.FORMA_GANCHOS
    assert e.comprimento_cm == 63
    assert e.s == pytest.approx(0.13)          # o smáx governa
    # VSd acima de VRd2: aviso das bielas
    forte = nv.dimensionar_estribos(120.0, SEC, 0.225, 30.0, 0.025, 1, bitolas=(5.0, 6.3))
    assert not forte.ok and any("VRd2" in a for a in forte.avisos)


def test_bitola_maior_quando_s_fica_abaixo_do_minimo():
    # VSd = 60 kN: ø 5 de 1 ramo pede s ≈ 0,196/((60 − 17,6)/71,23·10) = 3,3 cm < 7 → ø 6.3 (CA-50, fywd 351,75):
    # 0,312/5,95 = 5,2 cm, ainda abaixo: aviso, fica a última bitola
    e = nv.dimensionar_estribos(60.0, SEC, 0.225, 30.0, 0.025, 1, bitolas=(5.0, 6.3), s_min=0.07)
    assert e.phi == 6.3 and e.s < 0.07 and any("abaixo de 7 cm" in a for a in e.avisos)
    e2 = nv.dimensionar_estribos(30.0, SEC, 0.225, 30.0, 0.025, 1, bitolas=(5.0, 6.3), s_min=0.07)
    # ø 5: (30 − 17,60)/71,23 = 1,741 cm²/m → s = 0,196/1,741 = 11,3 → 11 cm ≥ 7: fica o ø 5
    assert e2.phi == 5.0 and e2.s == pytest.approx(0.11)


def test_ramos_automatico_como_o_tqs():
    assert nv.ramos_do_estribo(nv.Arranjo(1, 10.0))[0] == 1
    assert nv.ramos_do_estribo(nv.Arranjo(2, 8.0))[0] == 2
    assert nv.ramos_do_estribo(nv.Arranjo(2, 10.0, empilhadas=True))[0] == 1
    assert nv.ramos_do_estribo(nv.Arranjo(2, 8.0), nv.RAMOS_1)[0] == 1
    r, av = nv.ramos_do_estribo(nv.Arranjo(1, 10.0), nv.RAMOS_2)
    assert r == 1 and av


def test_regiao_ate_v_voltar_a_vrd1():
    # V (kN) ao longo da nervura, faces em 0,1 e 4,9 (meio 2,5); VRd1 = 15
    perfil = [(0.1, 20.0), (0.5, 18.0), (0.67, 21.0), (1.0, 16.0), (1.3, 10.0), (2.5, 0.0), (3.7, 10.0), (4.9, 14.0)]
    r = nv.regioes_com_estribo(perfil, 15.0, 0.1, 4.9)
    # lado a: o último ponto acima de 15 é (1,0; 16); cruza 15 em 1,0 + 0,3·(16 − 15)/(16 − 10) = 1,05; máx 21
    assert len(r) == 1
    lado, ini, fim, vmax = r[0]
    assert (lado, ini) == ("a", 0.1) and fim == pytest.approx(1.05) and vmax == 21.0
    # o lado b não passa de VRd1: sem estribo
    assert nv.regioes_com_estribo(perfil, 25.0, 0.1, 4.9) == []


def test_processamento_com_estribos_e_memoria():
    from estructo.lajes import memoria as me
    from estructo.lajes import processamento as lpr
    proj, ed, cob = caso(carga=12.0)
    lp = lpr.processar_pavimento(proj, ed, cob.id).lajes[cob.lajes[0].id]
    assert lp.ok, lp.erro
    nd = lp.nervurada
    com = [n for ns in nd.nervuras.values() for n in ns if n.v > n.vrd1 + 1e-9]
    assert com and all(n.estribos and n.ok for n in com)
    assert not any(n.estribos for ns in nd.nervuras.values() for n in ns if n.v <= n.vrd1 + 1e-9)
    assert nd.faixas_estribos
    for fe in nd.faixas_estribos:
        e = fe.estribo
        assert e.ok and e.quantidade >= 1 and e.s >= 0.07
        # a faixa cobre as regiões de todas as nervuras dela
        for c in fe.coords:
            n = next(n for n in nd.nervuras[fe.direcao] if n.coord == c)
            en = next(x for x in n.estribos if x.lado == fe.lado)
            assert abs(e.fim - e.inicio) >= abs(en.fim - en.inicio) - 1e-9
    texto = me.texto(me.memoria_laje(lp))
    assert "19.4.2" in texto and "VRd2" in texto and "1 ramo (gancho em U e aba)" in texto
    assert not any("ficam para a próxima fatia" in a for a in lp.avisos)


def test_ganchos_de_135_no_desenho_e_na_memoria():
    """D-2547: com a outra forma escolhida, a memória da nervura e a faixa da planta dão o mesmo comprimento."""
    from estructo.lajes import processamento as lpr
    from estructo.modelo import Criterio
    proj, ed, cob = caso(carga=12.0)
    proj.criterios.append(Criterio("lajes_nervurada_estribo_forma", nv.FORMA_GANCHOS, "edifício", ed.id))
    nd = lpr.processar_pavimento(proj, ed, cob.id).lajes[cob.lajes[0].id].nervurada
    das_nervuras = [e for ns in nd.nervuras.values() for n in ns for e in n.estribos]
    assert das_nervuras and nd.faixas_estribos
    assert {e.forma for e in (*das_nervuras, *(f.estribo for f in nd.faixas_estribos))} == {nv.FORMA_GANCHOS}
    # 1 ramo ø 5.0: perna + 2 · 6,25 cm
    assert {e.comprimento_cm - e.altura_cm for e in das_nervuras if e.ramos == 1 and e.phi == 5.0} == {13}


def test_estribos_na_planta_de_cisalhamento_sem_sobreposicao():
    from estructo.aplicacoes import laje_desenho as ld
    from estructo.desenho import ferro_desenho as fd
    for carga in (12.0, 15.0):
        proj, ed, cob = caso(carga=carga)
        docs, _avisos = ld.documentos(proj, ed)
        pos = next(d for d in docs if d.aplicacao.get("face") == ld.CISALHAMENTO)      # D-2615
        neg = next(d for d in docs if d.aplicacao.get("face") == dm.SUPERIOR)
        est = [o.ferro for o in pos.objetos if o.ferro is not None and o.ferro.tipo == "estribo"]
        assert est and not any(o.ferro is not None and o.ferro.tipo == "estribo" for o in neg.objetos)
        textos = [fd.texto_chamada(f, formato=fd.FORMATO_LAJE) for f in est]
        assert all(f.grupos >= 1 and f.faixa is not None for f in est)
        assert all(" C/" in t and "NERV" not in t for t in textos)
        assert any(t.startswith(f"{f.grupos}x") for f, t in zip(est, textos) if f.grupos > 1) or \
            all(f.grupos == 1 for f in est)
        # o croqui de cada posição abaixo da planta, com o título
        titulos = [o.anotacao.texto for o in pos.objetos if o.anotacao is not None]
        assert ld.TITULO_ESTRIBOS in titulos
        # pedido de 28/11/2026: na planta, o hexágono com o número do desenho; abaixo, o croqui com o mesmo número e a
        # descrição completa do ferro
        for f in est:
            assert f.simbolo_detalhe >= 1
            rep = fd.representacao(f, ld.E, formato=fd.FORMATO_LAJE)
            assert [t.texto for t in rep.textos if t.texto[0] != "("] == [str(f.simbolo_detalhe)]
            assert any(p.tipo == "Polilinha" and len(p.pontos) == 6 for p in rep.faixa)
            assert fd.texto_chamada(f, formato=fd.FORMATO_LAJE) in titulos
            assert str(f.simbolo_detalhe) in titulos
        nums = {f.simbolo_detalhe for f in est}
        assert nums == set(range(1, len(nums) + 1))
        # sem sobreposição: a chamada dos estribos não cai sobre outro texto de ferro (regra do Eng. Rodrigo, lição 43)
        mm = ld.E / 1000.0
        caixas = []
        for o in pos.objetos:
            if o.ferro is None:
                continue
            for t in fd.representacao(o.ferro, ld.E, formato=fd.FORMATO_LAJE).textos:
                q = ld._caixa_texto(t, mm, True)
                caixas.append((o.ferro, t.texto, min(c[0] for c in q), min(c[1] for c in q), max(c[0] for c in q),
                               max(c[1] for c in q)))
        for f in est:
            proprias = [c for c in caixas if c[0] is f and c[1][0] != "("]
            outras = [c for c in caixas if c[0] is not f]
            for a in proprias:
                for b in outras:
                    assert not (a[2] < b[4] and b[2] < a[4] and a[3] < b[5] and b[3] < a[5]), (carga, a[1], b[1])


def test_criterios_dos_estribos():
    from estructo import criterios as cr
    for k in ("lajes_nervurada_estribo_ramos", "lajes_nervurada_estribo_bitolas", "lajes_nervurada_estribo_s_min"):
        assert k in cr.POR_CHAVE
    assert cr.POR_CHAVE["lajes_nervurada_estribo_ramos"].padrao == nv.RAMOS_AUTOMATICO
    assert tuple(cr.POR_CHAVE["lajes_nervurada_estribo_bitolas"].padrao) == nv.ESTRIBO_BITOLAS
    assert cr.POR_CHAVE["lajes_nervurada_estribo_s_min"].padrao == pytest.approx(nv.ESTRIBO_S_MIN)
