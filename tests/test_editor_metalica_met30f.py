"""MET.30f e MET.30g: a vista de cima e a de frente vinculadas, e o corte de seção em qualquer ponto da peça.

Oráculo à mão, da VM.1 do galpão de exemplo em 1:5: as duas vistas mostram os mesmos trechos da peça. Em 1:2 o contorno das duas cresce 2,5 vezes no
documento, a partir do mesmo começo; a distância entre as molduras é de papel e não muda. No corte, 50 mm da peça são 0,05 m do documento."""
from __future__ import annotations

import copy

import pytest
from test_editor_metalica_met30b import (  # noqa: F401
    M,
    Sessao,
    _refeito,
    _textos,
    folhas,
    galpao,
    pecas,
)
from test_editor_metalica_met30d import _criada, _lados, _refazer, editor  # noqa: F401

from estructo.aplicacoes import metalica_propriedades as mp
from estructo.desenho import comandos_documento as cd
from estructo.desenho import ferramentas_documento as fd
from estructo.desenho import projecao_metalica as pj


# --- as vistas vinculadas (MET.30f) --------------------------------------------------------------------------------------------
def test_quem_se_vincula(folhas):  # noqa: F811
    assert pj.vinculadas(folhas["VM.1"], "alma") == ["mesa 0", "alma"] == pj.vinculadas(folhas["VM.1"], "mesa 0")
    assert pj.vinculadas(folhas["VM.1"], "corte A") == ["corte A"]
    assert pj.vinculadas(folhas["PM.3"], "alma")[:2] == ["mesa 0", "alma"]


@pytest.mark.parametrize("peca,nome", [("VM.1", "alma"), ("VM.1", "mesa 0"), ("PM.3", "alma"), ("PM.3", "mesa 0")])
def test_a_escala_de_uma_e_a_das_outras(galpao, folhas, peca, nome):  # noqa: F811
    s, (p, e) = Sessao(folhas[peca]), galpao
    juntas, antes, k = pj.vinculadas(s.doc, nome), {v["nome"]: v for v in pj.projecoes(folhas[peca])}, s.doc.escala / 2.0
    em_pe, molduras = antes[nome]["eixo"] == "y", mp.molduras(s.doc)
    s.fazer(mp.alterar(s.doc, nome, escala=2, escala_escrita=False))
    for n in juntas:
        assert mp.ler(s.doc, n).escala == 2 and _lados(s.vista(n)) == pytest.approx([x * k for x in _lados(antes[n])], abs=1e-5)
    ao_longo = {tuple(round(s.vista(n)["caixa"][i], 5) for i in ((1, 3) if em_pe else (0, 2))) for n in juntas}
    assert len(ao_longo) == 1                                # começam e acabam no mesmo lugar
    depois = mp.molduras(s.doc)
    for a, b in zip(juntas, juntas[1:]):                     # a distância de papel entre as molduras
        i, j = (0, 2) if em_pe else (1, 3)
        assert abs(depois[b][i] - depois[a][j]) == pytest.approx(abs(molduras[b][i] - molduras[a][j]), abs=1e-5) if em_pe else \
            abs(depois[a][i] - depois[b][j]) == pytest.approx(abs(molduras[a][i] - molduras[b][j]), abs=1e-5)
    assert not any(mp._cruzam(depois[a], c) for a in juntas for n, c in depois.items() if n != a)
    assert _refeito(e, p.criterios, s.gravado())[0].igual and len(s.acoes) == 1


def test_o_que_se_desenhou_a_mao_continua_na_vista_dele(folhas):  # noqa: F811
    s = Sessao(folhas["VM.1"])
    ids = {}
    for n in ("mesa 0", "alma"):
        c = s.vista(n)["caixa"]
        ids[n] = s.usar("Cota horizontal", (c[0], c[1]), (c[2], c[1]), None, (c[0], c[1] - 0.05))[0].id
    s.fazer(mp.alterar(s.doc, "mesa 0", escala=2))
    for n, i in ids.items():
        c = s.vista(n)["caixa"]
        assert i in pj.da_vista(s.doc, n) and next(o for o in s.doc.objetos if o.id == i).anotacao.pontos[0][1] == pytest.approx(c[1], abs=1e-6)
    assert set(s.doc.aplicacao.get("textos_das_vistas") or {}).isdisjoint(ids.values())


def test_mover_ao_longo_da_peca_leva_as_duas(galpao, folhas):  # noqa: F811
    s, (p, e) = Sessao(folhas["VM.1"]), galpao
    antes = {n: s.vista(n)["caixa"] for n in ("mesa 0", "alma", "corte A")}
    c = antes["alma"]
    meio = ((c[0] + c[2]) / 2, (c[1] + c[3]) / 2)
    s.usar("Mover vista", meio, (meio[0] - 0.3, meio[1] - 0.2))
    assert s.vista("alma")["caixa"] == pytest.approx([c[0] - 0.3, c[1] - 0.2, c[2] - 0.3, c[3] - 0.2])
    m = antes["mesa 0"]
    assert s.vista("mesa 0")["caixa"] == pytest.approx([m[0] - 0.3, m[1], m[2] - 0.3, m[3]]) and s.vista("corte A")["caixa"] == antes["corte A"]
    assert len(s.acoes) == 1 and _refeito(e, p.criterios, s.gravado())[0].igual


@pytest.mark.parametrize("escala", [2, 3, 4, 10, 20])
def test_a_cota_acumulada_feita_a_mao_diz_o_mesmo(galpao, folhas, escala):  # noqa: F811
    """Achado da revisão: 0, 50 e 100 mm saíam 0, 125 e 250, medidos pela vista do lado."""
    s, (p, e) = Sessao(folhas["VM.1"]), galpao
    c = s.vista("mesa 0")["caixa"]
    novos = s.usar("Cota acumulada", (c[0], c[1]), (c[0] + 0.05, c[1]), (c[0] + 0.1, c[1]), None, (c[0], c[1] - 0.05))
    era = sorted(_textos(novos))
    assert {"0", "50", "100"} <= set(era)
    outros = {o.id for o in folhas["VM.1"].objetos}
    s.fazer(mp.alterar(s.doc, "mesa 0", escala=escala, escala_escrita=False))
    dela = [o for o in s.doc.objetos if o.id not in outros]
    assert sorted(_textos(dela)) == era and {o.id for o in dela} <= set(pj.da_vista(s.doc, "mesa 0"))
    assert _refeito(e, p.criterios, s.gravado())[0].igual


@pytest.mark.parametrize("peca,escala", [("PM.3", 2), ("PM.3", 3), ("PM.2", 3), ("PM.2", 4)])
def test_a_caixa_da_chapa_fica_na_vista_dela(folhas, peca, escala):  # noqa: F811
    s = Sessao(folhas[peca])

    def onde(doc) -> list:
        return [(x["marca"], pj._dona(doc.aplicacao, x)) for x in doc.aplicacao["pecas_no_desenho"]]
    era = onde(s.doc)
    s.fazer(mp.alterar(s.doc, "alma", escala=escala))
    assert onde(s.doc) == era


@pytest.mark.parametrize("peca", ["VM.1", "PM.3"])
def test_as_vistas_ficam_no_lugar_e_o_resto_abre_espaco(galpao, folhas, peca):  # noqa: F811
    s, (p, e) = Sessao(folhas[peca]), galpao
    n, antes = s.doc.escala, mp.molduras(s.doc)
    juntas = pj.vinculadas(s.doc, "alma")
    s.fazer(mp.alterar(s.doc, "alma", escala=n * 0.8))
    depois = mp.molduras(s.doc)
    assert depois[juntas[0]][0] == pytest.approx(antes[juntas[0]][0], abs=1e-5) and depois[juntas[0]][3] == pytest.approx(antes[juntas[0]][3], abs=1e-5)
    ids = {i for v in juntas for i in pj.da_vista(s.doc, v)}
    outros = [q for o in s.doc.objetos if o.id not in ids and (q := mp._caixa_do(s.doc, o)) is not None]
    caixas = [q for o in s.doc.objetos if o.id in ids and (q := mp._caixa_do(s.doc, o)) is not None]
    assert not any(mp._cruzam(a, b) for a in [*caixas, *(s.vista(v)["caixa"] for v in juntas)] for b in outros)
    assert _refeito(e, p.criterios, s.gravado())[0].igual


def test_desenho_que_chega_desvinculado_se_alinha(folhas):  # noqa: F811
    s = Sessao(folhas["VM.1"])
    s.fazer(pj.mover_vista(s.doc, "alma", 0.3, 0.0))
    mp.ampliar(s.doc, "alma", 2.5)
    s.fazer(mp.alterar(s.doc, "alma", escala=2))
    a, b = (s.vista(n) for n in ("mesa 0", "alma"))
    assert a["k"] == b["k"] == 2.5 and a["caixa"][0] == pytest.approx(b["caixa"][0], abs=1e-6)
    s = Sessao(folhas["VM.1"])
    s.fazer(pj.mover_vista(s.doc, "alma", 0.3, 0.0))
    s.fazer(pj.mover_com_as_vinculadas(s.doc, "alma", 0.0, -0.1))
    assert s.vista("mesa 0")["caixa"][0] == pytest.approx(s.vista("alma")["caixa"][0], abs=1e-6)


# --- o corte de seção (MET.30g) ------------------------------------------------------------------------------------------------
def _secao(folhas, pecas, nome="VM.1", vista="alma", ao_longo=0.1, fundo=0.05, **opcoes):  # noqa: F811
    s = Sessao(folhas[nome])
    c, em_pe = s.vista(vista)["caixa"], s.vista(vista)["eixo"] == "y"
    p = ((c[0] + c[2]) / 2, c[1] + ao_longo) if em_pe else (c[0] + ao_longo, (c[1] + c[3]) / 2)
    q = (p[0], p[1] + fundo) if em_pe else (p[0] + fundo, p[1])
    s.usar("Corte de seção", p, q, (4.0, -3.0), peca=copy.deepcopy(pecas[nome]), **opcoes)
    return s


def test_corte_de_secao_com_tres_cliques(galpao, folhas, pecas):  # noqa: F811
    s, (p, e) = _secao(folhas, pecas), galpao
    d = s.doc.aplicacao["criadas"][-1]
    assert (d["titulo"], d["ve"], d["para"], d["escala"], d["limites"]) == ("CORTE B-B", 50.0, [-1.0, 0.0, 0.0], 5, None)
    assert d["ponto"][0] - pecas["VM.1"].desenho.acabado[0] == pytest.approx(100.0, abs=0.1)
    assert _lados(s.vista(_criada(s))) == pytest.approx([0.165, 0.310], abs=1e-3)                   # só o W 310 x 38,7, em tamanho natural
    outro = _secao(folhas, pecas, fundo=-0.08).doc.aplicacao["criadas"][-1]                         # a caixa para o outro lado
    assert (outro["ve"], outro["para"]) == (80.0, [1.0, 0.0, 0.0])
    assert _refeito(e, p.criterios, s.gravado())[0].igual and len(s.acoes) == 1


def test_a_profundidade_da_caixa_diz_o_que_o_corte_mostra(folhas, pecas):  # noqa: F811
    curto, fundo = (_secao(folhas, pecas, fundo=-x) for x in (0.05, 0.099))                         # a chapa de topo começa a 88 mm da linha
    alto = [_lados(s.vista(_criada(s)))[1] for s in (curto, fundo)]
    assert alto == pytest.approx([0.310, 0.340], abs=1e-3)


def test_corte_de_secao_no_pilar_e_na_vista_de_cima(folhas, pecas):  # noqa: F811
    d = _secao(folhas, pecas, "PM.3", ao_longo=0.7).doc.aplicacao["criadas"][-1]
    assert abs(d["para"][0]) == 1.0 and d["ve"] > 0
    d = _secao(folhas, pecas, vista="mesa 0").doc.aplicacao["criadas"][-1]
    assert (d["mae"], d["ve"]) == ("mesa 0", 50.0)


def test_previa_e_recusas_do_corte_de_secao(folhas, pecas):  # noqa: F811
    s = Sessao(folhas["VM.1"])
    f, c = fd.nova(M + "Corte de seção", nivel=232, peca=copy.deepcopy(pecas["VM.1"])), s.vista("alma")["caixa"]
    p = (c[0] + 0.1, (c[1] + c[3]) / 2)
    assert f.objetos_da_previa(s.doc, (50.0, 50.0)) == [] and "Ponto da peça" in f.pedido
    (linha,) = f.objetos_da_previa(s.doc, p)
    assert linha.primitiva.pontos == [pytest.approx((p[0], c[1] - 0.02)), pytest.approx((p[0], c[3] + 0.02))]
    with pytest.raises(cd.ComandoRecusado, match="dentro de uma das vistas"):
        f.clicar(s.doc, [], (50.0, 50.0))
    assert not f.pontos and f.clicar(s.doc, [], p) is None and "Caixa de escopo" in f.pedido
    previa = f.objetos_da_previa(s.doc, (p[0] + 0.12, p[1]))
    assert "PROFUNDIDADE 120 mm" in [o.anotacao.texto for o in previa if o.anotacao is not None]
    f.desfazer_ponto()
    assert not f.pontos


def test_corte_de_secao_pelo_botao(editor):  # noqa: F811
    from estructo_ui.folha.editor_metalica import SECAO
    v = editor.vista
    c = next(x["caixa"] for x in v.doc.aplicacao["projecoes"] if x["nome"] == "alma")
    editor.botoes[SECAO].click()
    for q in ((c[0] + 0.1, c[1] + 0.1), (c[0] + 0.2, c[1] + 0.1), (4.0, -2.0)):
        v._mostrar_previa(q)
        v.clicar_ponto(q)
    assert v.doc.aplicacao["criadas"][-1]["ve"] == 100.0
    v.desfazer()
    assert not editor.alterado()


@pytest.mark.parametrize("peca", ["VM.1", "PM.3"])
def test_o_simbolo_de_solda_da_folha_anda_com_a_vista_e_com_a_ponta_dele(galpao, folhas, peca):  # noqa: F811
    """MET.25b: o símbolo é da vista em que aponta; na escala nova a seta segue no mesmo ponto da peça e o símbolo guarda o tamanho de papel."""
    s, dono = Sessao(folhas[peca]), pj.vista_do_objeto(folhas[peca])
    soldas = {o.id: copy.deepcopy(o.anotacao.pontos) for o in s.doc.objetos if o.anotacao is not None and o.anotacao.tipo == "Solda"}
    assert soldas and all(i in dono for i in soldas)
    na_peca = {i: pj.na_peca(s.vista(dono[i]), q[0]) for i, q in soldas.items()}
    s.fazer(mp.alterar(s.doc, "alma", escala=s.doc.escala * 0.8))
    for o in s.doc.objetos:
        if o.id in soldas:
            (a, b), (c, d) = soldas[o.id], o.anotacao.pontos
            assert pj.na_peca(s.vista(dono[o.id]), c) == pytest.approx(na_peca[o.id], abs=0.1)
            assert (d[0] - c[0], d[1] - c[1]) == pytest.approx((b[0] - a[0], b[1] - a[1]), abs=1e-6)
