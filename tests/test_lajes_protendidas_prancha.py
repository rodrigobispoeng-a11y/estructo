"""LP.6: planta de cabos das lajes protendidas (cotas de altura, linhas adicionais de cotagem, tabela de protensão e o
detalhe da prancha). Oráculos à mão: interpolação linear das alturas da elevação entre estações e as contas da tabela
de protensão do TQS (L_3_8: unitário por cordoalha com 0,90 m por ponta ativa, total = unitário × cordoalhas × Q,
A/P = placas, uma por cordoalha)."""
from __future__ import annotations

import pytest

from estructo.lajes import cotas_cabos as cc
from estructo.modelo import comandos as cm
from estructo.modelo import protensao_lajes as pl
from estructo.protensao import tabela as ptab


def _cabo(pontos, **k):
    base = dict(nome="Cabo 5", numero=5, pontos=[tuple(p) for p in pontos], cordoalhas=2, bitola=12.7)
    base.update(k)
    return pl.CaboLaje(**base)


# --- pontos notáveis e cotas -----------------------------------------------------------------------------------------
def test_pontos_notaveis_do_perfil():
    """Perfil de 2 vãos: 10 (ponta) → 4 (vão) → 16 (apoio, patamar de 0,45 a 0,55) → 4 → 10. Notáveis: pontas, os
    dois baixos e o meio do patamar."""
    al = [(0.0, 10.0), (0.25, 4.0), (0.45, 16.0), (0.55, 16.0), (0.75, 4.0), (1.0, 10.0)]
    assert cc.fracoes_notaveis(al) == pytest.approx([0.0, 0.25, 0.5, 0.75, 1.0])
    assert cc.fracoes_notaveis([(0.0, 3.5), (1.0, 3.5)]) == [0.0, 1.0]
    assert cc.texto_da_altura(17.66) == "17.7" and cc.texto_da_altura(25.0) == "25" and cc.texto_da_altura(3.5) == "3.5"


def test_cotas_do_perfil_so_no_cabo_do_meio_da_rpu():
    """3 cabos da mesma RPU: as cotas do perfil saem uma vez, sobre o do meio (índice 2), nas pontas e no baixo."""
    al = [(0.0, 10.0), (0.5, 4.0), (1.0, 16.0)]
    cabos = [_cabo([(0, y), (10, y)], id=f"c{i}", rpu_id="r5", indice=i, alturas=al)
             for i, y in ((1, 0.0), (2, 0.3), (3, 0.6))]
    cotas = cc.cotas_do_perfil(cabos)
    assert {c.cabo_id for c in cotas} == {"c2"}
    assert [(c.ponto, c.altura) for c in cotas] == [((0, 0.3), 10.0), ((5.0, 0.3), 4.0), ((10, 0.3), 16.0)]
    assert all(c.angulo == pytest.approx(0.0) for c in cotas)


def test_cotas_nos_cruzamentos_com_e_sem_a_marca():
    """Cabo x (y = 2, de 0 a 10 m, alturas 10 → 4 → 16) e cabo y (x = 2,5, de 0 a 8 m, 12 cm constante). No cruzamento
    (2,5; 2) o cabo x está a 1/4 do comprimento: 10 + (4 − 10)·0,5 = 7,0 cm (à mão); o y, 12 cm."""
    cx = _cabo([(0, 2), (10, 2)], id="x", alturas=[(0.0, 10.0), (0.5, 4.0), (1.0, 16.0)])
    cy = _cabo([(2.5, 0), (2.5, 8)], id="y", nome="Cabo 7", numero=7, direcao="Secundária",
               alturas=[(0.0, 12.0), (1.0, 12.0)])
    assert cc.cotas_dos_cruzamentos([cx, cy]) == []                 # sem a marca nem o critério: nada
    cotas = cc.cotas_dos_cruzamentos([cx, cy], todos=True)
    assert {(c.cabo_id, round(c.altura, 6)) for c in cotas} == {("x", 7.0), ("y", 12.0)}
    assert all(c.ponto == pytest.approx((2.5, 2.0)) for c in cotas)
    assert {c.cabo_id: round(c.angulo) for c in cotas} == {"x": 0, "y": 90}
    cy.cotar_cruzamentos = True                                     # «Cotar cruzamentos do cabo» (Dados de cabos)
    assert len(cc.cotas_dos_cruzamentos([cx, cy])) == 2
    cy.alturas = []                                                 # avulso, sem perfil: sem cota
    assert cc.cotas_dos_cruzamentos([cx, cy], todos=True) == []


def test_cotas_nas_linhas_adicionais():
    """Linha de (7,5; −1) a (7,5; 3) corta 2 cabos em x = 7,5 (3/4 do comprimento): 4 + (16 − 4)·0,5 = 10,0 cm; o
    cabo sem altura fica sem cota e o corte num vértice do cabo conta uma vez."""
    al = [(0.0, 10.0), (0.5, 4.0), (1.0, 16.0)]
    a = _cabo([(0, 0), (10, 0)], id="a", alturas=al)
    b = _cabo([(0, 1), (7.5, 1), (10, 1)], id="b", indice=2, alturas=al)
    c = _cabo([(0, 2), (10, 2)], id="c", indice=3)
    linha = pl.LinhaCotagemCabos(pontos=[(7.5, -1.0), (7.5, 3.0)])
    cotas = cc.cotas_das_linhas([a, b, c], [linha])
    assert [(k.cabo_id, k.ponto, round(k.altura, 6)) for k in cotas] == [("a", (7.5, 0.0), 10.0),
                                                                          ("b", (7.5, 1.0), 10.0)]


# --- linha adicional no pavimento ------------------------------------------------------------------------------------
def test_linha_de_cotagem_no_pavimento_com_desfazer_validacao_e_arquivo():
    from estructo.modelo import arquivo_provisorio as ap
    from estructo.modelo import validar
    from tools.exemplo_3d import projeto_exemplo
    proj = projeto_exemplo()
    ed = proj.edificios[0]
    pav = ed.pavimentos[0]
    linha = pl.LinhaCotagemCabos(nome="Linha 1", pontos=[(1.0, 0.0), (1.0, 5.0)])
    dif = cm.criar(ed, linha, pav.id)
    cm.aplicar(ed, dif)
    assert pav.linhas_cotagem_cabos == [linha]
    assert not [p for p in validar(proj, documentos=False) if "linhas_cotagem_cabos" in p.caminho]
    lido = ap.de_dicionario(ap.para_dicionario(proj))
    l2 = next(p for p in lido.edificios[0].pavimentos if p.id == pav.id).linhas_cotagem_cabos[0]
    assert l2.pontos == [(1.0, 0.0), (1.0, 5.0)] and l2.id == linha.id
    assert pl.validar_linha_cotagem(pl.LinhaCotagemCabos(pontos=[(0.0, 0.0)]), "x")
    cm.reverter(ed, dif)
    assert pav.linhas_cotagem_cabos == []


# --- tabela de protensão ---------------------------------------------------------------------------------------------
def test_tabela_dos_cabos_de_laje_a_mao():
    """RPU 5: 4 cabos retos de 20 m, 2 cordoalhas Ø12,7, ativa no fim (alongamento 130 mm). À mão (L_3_8 do TQS):
    unitário = 20 + 0,90 = 20,9 m; total = 20,9 × 2 × 4 = 167,2 m; A = P = 2 × 4 = 8. Um cabo desviado com 20,3 m em
    planta sai noutra linha «C5»: 21,2 m, total 42,4 m. Cabo da RPU 2 vem antes. Resumo: (167,2 + 42,4 + 2·(10 + 1,8))
    × 0,890 kgf/m."""
    r5 = [_cabo([(0, y), (20, y)], id=f"c{i}", indice=i, ancoragem_inicio="Passiva", ancoragem_fim="Ativa",
                alongamento_fim=130.0) for i, y in enumerate((0.0, 0.3, 0.6, 0.9), 1)]
    desv = _cabo([(0, 1.2), (10, 1.2 + 1.5), (20, 1.2)], id="d", indice=5, ancoragem_inicio="Passiva",
                 ancoragem_fim="Ativa", alongamento_fim=130.0)
    assert pl.comprimento_do_cabo(desv) == pytest.approx(2 * (10 ** 2 + 1.5 ** 2) ** 0.5)     # 20,224 m
    desv.pontos = [(0, 1.2), (10, 1.2 + 1.75), (20, 1.2)]                                        # 20,304 m
    r2 = [_cabo([(0, 5), (10, 5)], id="r2", nome="Cabo 2", numero=2, ancoragem_inicio="Ativa",
                ancoragem_fim="Ativa", alongamento_inicio=31.0, alongamento_fim=30.6)]
    linhas = ptab.linhas_dos_cabos_de_laje(r5 + [desv] + r2)
    assert [(l.cabo, l.quantidade, l.unitario, l.total, l.ativas, l.passivas, l.along_ini, l.along_fim)
            for l in linhas] == [("C2", 1, 11.8, 23.6, 4, 0, 31, 31),
                                 ("C5", 4, 20.9, 167.2, 8, 8, 0, 130),
                                 ("C5", 1, 21.2, 42.4, 2, 2, 0, 130)]
    (r,) = ptab.resumo(linhas)
    assert r.comprimento == pytest.approx(23.6 + 167.2 + 42.4) and r.peso == pytest.approx(233.2 * 0.890)
    assert ptab.massa_linear_da_bitola(15.2) == pytest.approx(0.890 + 0.41 * 0.785, abs=1e-3)


def test_tabela_na_prancha_mantem_o_numero_da_rpu():
    """A tabela da viga protendida renumera C1, C2… pela folha; a da laje fica com o número da RPU."""
    from types import SimpleNamespace
    from estructo.desenho import relacao_prancha as rp
    linhas = [l.como_dict() for l in ptab.linhas_dos_cabos_de_laje([_cabo([(0, 0), (20, 0)], numero=7)])]
    doc_laje = SimpleNamespace(aplicacao={"protensao": {"tabela": linhas, "nomes_fixos": True}}, multiplicador=1)
    doc_viga = SimpleNamespace(aplicacao={"protensao": {"tabela": linhas}}, multiplicador=1)
    orig = rp.documentos_da_folha
    try:
        rp.documentos_da_folha = lambda _e, _f: [doc_laje, doc_viga]
        assert [l.cabo for l in rp.linhas_protensao(None, "f")] == ["C7", "C2"]
    finally:
        rp.documentos_da_folha = orig


# --- detalhe da prancha ----------------------------------------------------------------------------------------------
def _pavimento_com_cabos():
    from tests.test_lajes_protendidas_cabos import _edificio_com_rpu
    proj, ed, pav, r = _edificio_com_rpu()
    cabos = pl.cabos_da_rpu(r, 4)
    L = pl.comprimento(r)
    for c in cabos:
        c.alturas = [(0.0, 10.0), (0.25, 4.0), (0.5, 16.0), (0.75, 4.0), (1.0, 10.0)]
        c.alongamento_fim = 120.0
    xm = (r.pontos[0][0] + r.pontos[1][0]) / 2
    y0 = r.pontos[0][1]
    cy = pl.CaboLaje(nome="Cabo 9", numero=9, direcao="Secundária", pontos=[(xm + 0.4, y0 - 2.0), (xm + 0.4, y0 + 2.0)],
                     cordoalhas=6, alturas=[(0.0, 8.0), (1.0, 8.0)], cotar_cruzamentos=True)
    pav.cabos_laje = cabos + [cy]
    pav.linhas_cotagem_cabos = [pl.LinhaCotagemCabos(pontos=[(r.pontos[0][0] + 0.25 * L, y0 - 1.5),
                                                             (r.pontos[0][0] + 0.25 * L, y0 + 1.5)])]
    return proj, ed, pav, r


def test_planta_de_cabos_do_pavimento():
    from estructo.aplicacoes import cabos_laje_desenho as cld
    from estructo.desenho import saida_folha as sf
    _proj, ed, pav, r = _pavimento_com_cabos()
    doc = cld.documento(ed, pav, 50, elevacoes={r.id: {"n": 4, "pinf": 150.0, "area": 0.40}})
    textos = [o.anotacao for o in doc.objetos if o.anotacao is not None]
    titulo = next(t for t in textos if t.texto.endswith("Cabos de protensão"))
    assert titulo.altura_texto == 4.0                                       # títulos de detalhe com 4 mm (27/11)
    # rótulo do TQS: «RPU: 5» e «(4x2 cord., Pinf/S=1.50 MPa)»: 4 × 150 kN / 0,40 m² = 1,50 MPa (à mão)
    assert {"RPU: 5", "(4x2 cord., Pinf/S=1.50 MPa)"} <= {t.texto for t in textos}
    cotas = sorted(t.texto for t in textos if any(o.anotacao is t and o.nivel == cld.N_COTAS for o in doc.objetos))
    # perfil: 10, 4, 16, 4, 10; linha a 1/4: 4 em cada cabo da RPU (4); cruzamento: os 2 cabos (o do meio e o 9)
    assert cotas.count("4") >= 2 + 4 and cotas.count("10") == 2 and cotas.count("16") == 1 and "8" in cotas
    assert "6C" in {t.texto for t in textos}                               # 6 cordoalhas: uma flecha com «6C»
    assert cld.colisoes(doc) == []                                         # textos fora das linhas e de outros textos
    assert sf.categoria_do_nivel(dict(cld.NIVEIS_CABOS)[cld.N_CABOS]) == "ferro"
    assert sf.categoria_do_nivel(dict(cld.NIVEIS_CABOS)[cld.N_COTAS]) == "textos"
    tab = doc.aplicacao["protensao"]
    assert tab["nomes_fixos"] and [l["cabo"] for l in tab["tabela"]] == ["C5", "C9"]


def test_detalhar_gera_a_planta_de_cabos():
    from estructo.aplicacoes import detalhar as dt
    proj, ed, pav, _r = _pavimento_com_cabos()
    docs, avisos = dt.gerar(proj, ed, ("cabos_lajes",), grelhas={})
    (doc,) = docs
    assert doc.pavimento_id == pav.id and doc.aplicacao["tipo"] == "cabos_laje"
    assert ("armadura_laje", "cabos_laje") in dt.DETALHES_DO_TIPO["cabos_lajes"]
    assert any("Pinf/S=" in o.anotacao.texto for o in doc.objetos if o.anotacao is not None) or avisos


def test_editor_linhas_adicionais_cria_cota_e_desfaz(qtbot):
    """LP.6: «Linhas adicionais» da aba Cabos: 2 pontos criam a linha de cotagem (comando com desfazer), os cabos
    cortados mostram a altura e a linha se seleciona pelo clique."""
    from tools.exemplo_3d import projeto_exemplo
    from estructo_ui.janelas.lajes_protendidas import JanelaLajesProtendidas
    proj = projeto_exemplo()
    ed = proj.edificios[0]
    pav = next(p for p in ed.pavimentos if p.lajes)
    pav.protendido = True
    xs = [p[0] for la in pav.lajes for p in la.contorno]
    ys = [p[1] for la in pav.lajes for p in la.contorno]
    ym = (min(ys) + max(ys)) / 2
    pav.cabos_laje = [pl.CaboLaje(nome="C1", numero=1, pontos=[(min(xs) + 0.3, ym), (max(xs) - 0.3, ym)],
                                  alturas=[(0.0, 10.0), (0.5, 4.0), (1.0, 10.0)])]
    j = JanelaLajesProtendidas(proj, ed, pav.id)
    qtbot.addWidget(j)
    j.inserir_linha_cotagem()
    assert j.area.modo == "linha_cotagem"
    xm = (min(xs) + max(xs)) / 2
    assert j.inserir_linha_cotagem_com([(xm, ym - 1.0), (xm, ym + 1.0)])
    assert len(pav.linhas_cotagem_cabos) == 1 and pav.linhas_cotagem_cabos[0].nome == "Linha 1"
    assert "1 cabo(s) cotado(s)" in j.rodape.text()
    j.area.grab()
    j.desfazer()
    assert pav.linhas_cotagem_cabos == []
    assert not j.inserir_linha_cotagem_com([(xm, ym), (xm, ym)])
