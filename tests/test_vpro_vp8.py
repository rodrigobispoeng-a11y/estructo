"""VP.8 (06/12/2026): na calculadora protendida, a passiva e os cabos num detalhe só, no editor de armaduras com a aba
«Protensão» (pedido do Eng. Rodrigo: «quero ver a armadura passiva junto com a elevação dos cabos; quero ver os botões
de edição das elevações, de ajuste de traçado, como no FNSvigas»).

Oráculos por construção (sem número de livro): o x da face externa do 1º apoio é o mesmo na passiva e nos cabos; a
«Elevação do cabo» leva o grip pedido ao z pedido quando o raio mínimo permite (e não passa do cobrimento); o
«Trecho reto do cabo» deixa todos os grips do trecho na mesma altura; os ajustes do detalhe não mudam o cálculo."""
from __future__ import annotations

import pytest

from estructo.protensao import editor as pe
from estructo.protensao import vpro


def _viga():
    return vpro.viga_avulsa("V1", 1000.0, 30.0, 30.0, 30.0, 50.0, 25.0, 140.0, 60.0)


def test_documento_tem_passiva_e_cabos_com_a_aba_protensao():
    v = _viga()
    res = vpro.calcular(v)
    doc = vpro.documento_viga(res)
    info = pe.info_do_documento(doc)
    assert info is not None and "erro" not in info
    assert info["cabo"] == "C1" and info["cordoalhas"] == v.cabos[0].n
    ids = set(info["objetos_cabos"])
    passiva = [o for o in doc.objetos if o.id not in ids]
    cabos = [o for o in doc.objetos if o.id in ids]
    assert any(o.ferro is not None for o in passiva) and cabos
    # a elevação dos cabos fica abaixo da passiva, com a face externa do 1º apoio no mesmo x (s_inicio da viga)
    assert info["origem_cabos"][0] == pytest.approx(v.s_inicio)
    y_cabos = max(y for o in cabos for y in _ys(o))
    y_passiva = min(y for o in passiva for y in _ys(o))
    assert y_cabos < y_passiva
    # a ponta do cabo (x do cálculo) é o eixo do 1º apoio
    assert info["ponta"] == pytest.approx(v.eixos[0])


def _ys(o):
    for campo in ("linha", "polilinha", "texto", "anotacao", "ferro", "circulo", "arco", "hachura", "cota"):
        g = getattr(o, campo, None)
        if g is None:
            continue
        pts = getattr(g, "pontos", None) or ([g.posicao] if hasattr(g, "posicao") else None) \
            or ([g.centro] if hasattr(g, "centro") else None) or ([g.p1, g.p2] if hasattr(g, "p1") else None)
        if pts:
            return [p[1] for p in pts]
    return []


def test_elevacao_do_cabo_move_o_grip_e_recalcula():
    v = _viga()
    res = vpro.calcular(v)
    info = pe.info_do_documento(vpro.documento_viga(res))
    g = vpro.grips(v)[3]                       # 4/12 do vão
    alvo = v.cabos[0].z(g) + 3.0               # pouco: o raio mínimo permite
    x = info["ponta"] + (g - v.eixos[0])
    acao = pe.acao("Elevação do cabo", [pe.para_m(info, x, 0), pe.para_m(info, x, alvo)], info)
    assert acao["tipo"] == "cabo"
    cabos, aj = vpro.aplicar_acao(v, {}, "C1", acao)
    assert cabos[0].z(g) == pytest.approx(alvo, abs=0.2) and aj == {}
    assert vpro.raio_minimo(cabos[0]) >= vpro.R_MIN_PADRAO - 1e-6
    # nunca além da viga: pedido abaixo do cobrimento para no cobrimento
    acao = pe.acao("Elevação do cabo", [pe.para_m(info, x, 0), pe.para_m(info, x, 1.0)], info)
    cabos, _ = vpro.aplicar_acao(v, {}, "C1", acao, r_min=1.0)
    assert min(p.z for p in cabos[0].elevacao) >= vpro.Z_MIN - 1e-9


def test_trecho_reto_deixa_os_grips_na_mesma_altura():
    v = _viga()
    res = vpro.calcular(v)
    info = pe.info_do_documento(vpro.documento_viga(res))
    g = vpro.grips(v)
    xa, xb = info["ponta"] + g[4] - v.eixos[0], info["ponta"] + g[6] - v.eixos[0]
    acao = pe.acao("Trecho reto do cabo", [pe.para_m(info, xa, 10), pe.para_m(info, xb, 10),
                                           pe.para_m(info, xb, 8.0)], info)
    cabos, _ = vpro.aplicar_acao(v, {}, "C1", acao)
    zs = [cabos[0].z(x) for x in (g[4], g[5], g[6])]
    assert max(zs) - min(zs) < 1e-6


def test_ajustes_do_detalhe_nao_mudam_o_calculo():
    v = _viga()
    res = vpro.calcular(v)
    cabos, aj = vpro.aplicar_acao(v, {}, "C1", {"tipo": "secoes_eixos"})
    assert [c.elevacao for c in cabos] == [c.elevacao for c in v.cabos]
    assert aj["C1"]["secoes"]
    doc = vpro.documento_viga(res, ajustes=aj)
    assert pe.info_do_documento(doc)["ajustes"]["secoes"] == aj["C1"]["secoes"]
    _c, aj2 = vpro.aplicar_acao(v, aj, "C1", {"tipo": "restaurar_detalhe"})
    assert "C1" not in aj2


def test_editor_da_calculadora_aplica_a_aba_protensao(qtbot):
    from estructo_ui.janelas import calculadora_vpro as cv
    jan = cv.JanelaCalculadoraVPro(_viga())
    qtbot.addWidget(jan)
    ed = jan.detalhar_passiva()
    assert ed is not None and jan.detalhar_cabos is not None
    assert "Protensão" in ed.ribbon.nomes_das_abas()
    assert ed.ribbon.nomes_das_abas()[ed.ribbon.currentIndex()] == "Protensão"
    info = pe.info_do_documento(ed.vista.doc)
    g = vpro.grips(jan.viga)[3]
    alvo = jan.viga.cabos[0].z(g) + 3.0
    x = info["ponta"] + g - jan.viga.eixos[0]
    assert ed.protensao_em("Elevação do cabo", [pe.para_m(info, x, 0), pe.para_m(info, x, alvo)])
    ed.aplicar_no_modelo()
    assert jan.viga.cabos[0].z(g) == pytest.approx(alvo, abs=0.2)       # a calculadora recalculou com o cabo novo
    assert jan.res is not None
    # Ctrl+Z volta o traçado
    assert ed.desfazer_acao()
    assert jan.viga.cabos[0].z(g) == pytest.approx(alvo - 3.0, abs=0.2)
    # «Gerar seções nos eixos» muda só o detalhe
    ed.pedir_protensao({"tipo": "secoes_eixos"})
    ed.aplicar_no_modelo()
    assert jan.ajustes_cabos["C1"]["secoes"]
    ed.close()


def test_apoios_da_avulsa_sao_pilares_na_elevacao():
    """Eng. Rodrigo (06/12/2026): «na elevação da armadura passiva, os pilares não foram adequadamente
    representados». O tipo do apoio da viga avulsa é o `PILAR` das vigas («pilar»), então a elevação desenha o pilar
    descendo 40 cm com a quebra e o nome abaixo, como nas vigas do modelo."""
    from estructo.vigas import entrada as en
    ent = vpro.entrada_avulsa(_viga())
    assert [a.tipo for a in ent.apoios] == [en.PILAR, en.PILAR]
