"""LP.6: planta de cabos das lajes protendidas (cotas de altura, linhas adicionais de cotagem, tabela de protensão e o
detalhe da prancha). Oráculos à mão: interpolação linear das alturas da elevação entre estações e as contas da tabela
de protensão do TQS (L_3_8: unitário por cordoalha com 0,90 m por ponta ativa, total = unitário × cordoalhas × Q,
A/P = placas, uma por cordoalha)."""
from __future__ import annotations

import math

import pytest

from estructo.lajes import cotas_cabos as cc
from estructo.modelo import comandos as cm
from estructo.modelo import protensao_lajes as pl
from estructo.protensao import tabela as ptab


def _cabo(pontos, **k):
    base = dict(nome="Cabo 5", numero=5, pontos=[tuple(p) for p in pontos], cordoalhas=2, bitola=12.7)
    base.update(k)
    return pl.CaboLaje(**base)


# --- elevação e cotas -----------------------------------------------------------------------------------------------
def test_abscissas_da_elevacao_a_50_cm_das_pontas_e_a_cada_100():
    """Regra do Eng. Rodrigo (06/12/2026): 1ª e última a 50 cm das pontas (o trecho reto), a cada 100 cm entre elas.
    L = 10 m: 0,5; 1,5 … 8,5 e 9,5 (10 pontos). L = 4,2 m: 0,5; 1,5; 2,5; o 3,5 fica a 0,20 m do 3,7 (< 1/4 do
    passo) e sai; 3,7. L = 0,8 m (menor que 2 × 0,5): um ponto no meio, 0,4."""
    assert cc.abscissas_das_cotas(10.0) == pytest.approx([0.5 + k for k in range(10)])
    assert cc.abscissas_das_cotas(4.2) == pytest.approx([0.5, 1.5, 2.5, 3.7])
    assert cc.abscissas_das_cotas(0.8) == pytest.approx([0.4])
    assert cc.abscissas_das_cotas(6.0, passo=2.0, ponta=1.0) == pytest.approx([1.0, 3.0, 5.0])
    assert cc.texto_da_altura(17.66) == "17.7" and cc.texto_da_altura(25.0) == "25" and cc.texto_da_altura(3.5) == "3.5"


def test_elevacao_e_cotas_so_nos_cabos_marcados():
    """3 cabos de 10 m da mesma RPU, perfil 10 → 4 → 16 cm; só o do meio marcado («Adicionar elevação e cotas»).
    À mão: s = 0,5 (f 0,05) → 10 − 6·0,1 = 9,4; s = 5,5 (f 0,55) → 4 + 12·0,1 = 5,2; s = 9,5 (f 0,95) → 4 + 12·0,9 =
    14,8. Distâncias: 50, 9 × 100, 50 cm (soma 10 m)."""
    al = [(0.0, 10.0), (0.5, 4.0), (1.0, 16.0)]
    cabos = [_cabo([(0, y), (10, y)], id=f"c{i}", rpu_id="r5", indice=i, alturas=al, cotar_elevacao=(i == 2))
             for i, y in ((1, 0.0), (2, 0.3), (3, 0.6))]
    cotas = cc.cotas_do_perfil(cabos)
    assert {c.cabo_id for c in cotas} == {"c2"} and len(cotas) == 10
    por_x = {round(c.ponto[0], 6): c.altura for c in cotas}
    assert por_x[0.5] == pytest.approx(9.4) and por_x[5.5] == pytest.approx(5.2) and por_x[9.5] == pytest.approx(14.8)
    assert all(c.angulo == pytest.approx(0.0) and c.ponto[1] == pytest.approx(0.3) for c in cotas)
    dist = cc.cotas_das_distancias(cabos)
    assert [d.texto for d in dist] == ["50"] + ["100"] * 9 + ["50"]
    assert sum(d.distancia for d in dist) == pytest.approx(10.0)
    assert cc.cotas_do_perfil([c for c in cabos if c.id != "c2"]) == []          # sem marca: nada


def test_grip_do_cabo_preso_a_1_para_12():
    """Cabo reto de (0,0) a (12,0) com vértice em (6,0): arrastar para (6; 1,0) passa de 1/12 (0,5 m em 6 m); o
    vértice para em t = 6/12 = 0,50 m. Para (6; 0,3), cabe e fica."""
    from estructo.lajes import edicao_cabos as ec
    c = _cabo([(0, 0), (6, 0), (12, 0)])
    assert ec.com_vertice_movido(c, 1, (6.0, 1.0), 1 / 12)["pontos"][1] == pytest.approx((6.0, 0.5))
    assert ec.com_vertice_movido(c, 1, (6.0, -0.3), 1 / 12)["pontos"][1] == pytest.approx((6.0, -0.3))
    assert ec.com_vertice_movido(c, 1, (6.0, 1.0))["pontos"][1] == pytest.approx((6.0, 1.0))   # sem limite: livre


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
            for l in linhas] == [("F2", 1, 11.8, 23.6, 4, 0, 31, 31),
                                 ("F5", 4, 20.9, 167.2, 8, 8, 0, 130),
                                 ("F5", 1, 21.2, 42.4, 2, 2, 0, 130)]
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
        assert [l.cabo for l in rp.linhas_protensao(None, "f")] == ["F7", "C2"]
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
    cc.cabo_do_meio(cabos)[0].cotar_elevacao = True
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
    doc = cld.documento(ed, pav, 50)
    textos = [o.anotacao for o in doc.objetos if o.anotacao is not None]
    titulo = next(t for t in textos if t.texto.endswith("Cabos de protensão"))
    assert titulo.altura_texto == 4.0                                       # títulos de detalhe com 4 mm (27/11)
    # só os cabos são plotados: nada da RPU (contorno ou rótulo) na planta (regra do Eng. Rodrigo, 06/12/2026)
    assert not any("RPU" in t.texto for t in textos)
    contorno = [tuple(p) for p in pl.contorno(r)]
    assert not any(o.primitiva is not None and o.primitiva.fechada and len(o.primitiva.pontos) == len(contorno)
                   and all(math.dist(a, b) < 1e-9 for a, b in zip(o.primitiva.pontos, contorno)) for o in doc.objetos)
    cotas = sorted(t.texto for t in textos if any(o.anotacao is t and o.nivel == cld.N_COTAS for o in doc.objetos))
    # cabo do meio marcado, 13 m: elevação em 0,5; 1,5 … 12,5 (13 pontos). À mão: s = 0,5 → f = 1/26, entre 10 e 4
    # no 1º quarto: 10 − 6·(1/26)/0,25 = 9,08 → «9.1»; s = 6,5 → f = 0,5 → «16». Distâncias: 50, 12 × 100, 50.
    # Linha a 1/4: «4» em cada um dos 4 cabos da RPU; cruzamento marcado: o 9 a 8 cm.
    assert cotas.count("9.1") == 2 and cotas.count("16") == 1 and cotas.count("4") == 4 and "8" in cotas
    assert cotas.count("100") == 12 and cotas.count("50") == 2
    textos_cota = [t for t in textos if any(o.anotacao is t and o.nivel == cld.N_COTAS for o in doc.objetos)]
    eixo = next(c for c in pav.cabos_laje if c.cotar_elevacao)
    t16 = next(t for t in textos_cota if t.texto == "16")
    assert abs(math.sin(t16.angulo)) == pytest.approx(1.0)        # perpendicular ao cabo (horizontal); rad
    assert eixo.indice in (2, 3)
    assert "6C" in {t.texto for t in textos}                               # 6 cordoalhas: uma flecha com «6C»
    assert cld.colisoes(doc) == []                                         # textos fora das linhas e de outros textos
    assert sf.categoria_do_nivel(dict(cld.NIVEIS_CABOS)[cld.N_CABOS]) == "ferro"
    assert sf.categoria_do_nivel(dict(cld.NIVEIS_CABOS)[cld.N_COTAS]) == "textos"
    tab = doc.aplicacao["protensao"]
    assert tab["nomes_fixos"] and [l["cabo"] for l in tab["tabela"]] == ["F5", "F9"]


def test_detalhar_gera_a_planta_de_cabos():
    from estructo.aplicacoes import detalhar as dt
    proj, ed, pav, _r = _pavimento_com_cabos()
    docs, avisos = dt.gerar(proj, ed, ("cabos_lajes",), grelhas={})
    doc = docs[0]                                     # LP.6b: a elevação dos cabos vem logo depois da planta
    assert len(docs) == 2
    assert doc.pavimento_id == pav.id and doc.aplicacao["tipo"] == "cabos_laje"
    assert ("armadura_laje", "cabos_laje") in dt.DETALHES_DO_TIPO["cabos_lajes"]
    assert not any("RPU" in o.anotacao.texto for o in doc.objetos if o.anotacao is not None)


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


def test_editor_adicionar_elevacao_e_cotas_marca_o_cabo_do_meio(qtbot):
    """«Adicionar elevação e cotas» (aba Cabos): marca o cabo do meio de cada RPU à vista num comando (Ctrl+Z
    desfaz); de novo, desmarca."""
    from estructo_ui.janelas.lajes_protendidas import JanelaLajesProtendidas
    proj, ed, pav, _r = _pavimento_com_cabos()
    for c in pav.cabos_laje:
        c.cotar_elevacao = False
    pav.protendido = True
    j = JanelaLajesProtendidas(proj, ed, pav.id)
    qtbot.addWidget(j)
    j.area.parametros_cabos["duas_direcoes"] = True
    assert j.adicionar_elevacao_e_cotas()
    marcados = {c.nome for c in pav.cabos_laje if c.cotar_elevacao}
    assert marcados == {c.nome for c in cc.cabo_do_meio(j.area.cabos_visiveis())} and len(marcados) == 2
    j.area.grab()
    j.desfazer()
    assert not any(c.cotar_elevacao for c in pav.cabos_laje)
    j.adicionar_elevacao_e_cotas()
    j.adicionar_elevacao_e_cotas()
    assert not any(c.cotar_elevacao for c in pav.cabos_laje)


def test_editor_ver_cabos_por_direcao(qtbot):
    """Controle de visualização da aba Cabos: só a principal (4 cabos da RPU 5), só a secundária (o cabo 9) ou as
    duas (5), sem mexer no modelo."""
    from estructo_ui.janelas.lajes_protendidas import JanelaLajesProtendidas
    proj, ed, pav, _r = _pavimento_com_cabos()
    pav.protendido = True
    j = JanelaLajesProtendidas(proj, ed, pav.id)
    qtbot.addWidget(j)
    j.ver_cabos(pl.DIRECOES[0])
    assert {c.direcao for c in j.area.cabos_visiveis()} == {pl.DIRECOES[0]} and len(j.area.cabos_visiveis()) == 4
    j.ver_cabos(pl.DIRECOES[1])
    assert [c.nome for c in j.area.cabos_visiveis()] == ["Cabo 9"] and j.botoes["ver_cabos_secundaria"].isChecked()
    j.ver_cabos(None)
    assert len(j.area.cabos_visiveis()) == 5 and not j.botoes["ver_cabos_principal"].isChecked()


def test_editor_camadas_mostrar_ou_ocultar(qtbot):
    """Botão «Camadas»: cada coisa da planta se mostra ou oculta (RPU, RTE, cabos, números, elevações, cotas,
    cruzamentos, linhas adicionais, diagramas), só na tela."""
    from estructo_ui.janelas import lajes_protendidas as lpj
    proj, ed, pav, _r = _pavimento_com_cabos()
    pav.protendido = True
    j = lpj.JanelaLajesProtendidas(proj, ed, pav.id)
    qtbot.addWidget(j)
    j.ver_cabos(None)

    def textos():
        sob = j.area.__dict__.get("_sobreposicoes", {}).get("cabos") or []
        return [i.text() for i in sob if hasattr(i, "text")]
    assert "9.1" in textos() and "100" in textos()
    j.alternar_camada("elevacoes", False)
    assert "9.1" not in textos() and "100" in textos()
    j.alternar_camada("cotas", False)
    assert "100" not in textos()
    j.alternar_camada("cabos", False)
    assert j.area.cabos_visiveis() == []
    j.alternar_rpus()
    assert not j.area.camadas["rpu"] and not j.area.camadas["rte"]
    j.menu_camadas()
    rotulos = [a.text() for a in j._menu_camadas.actions()]
    assert rotulos == [r for _n, r in lpj.ROTULOS_CAMADAS]
    assert not next(a for a in j._menu_camadas.actions() if a.text() == "RPU").isChecked()
    j._menu_camadas.close()
