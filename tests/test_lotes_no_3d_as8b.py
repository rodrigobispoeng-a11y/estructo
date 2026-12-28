"""AS.8b: cores por lote e fase no 3D, lote nas Propriedades e nas pranchas, parafusos por lote e buscas no template do escritório.

Contas à mão com o galpão da MET.20c: 6 pilares HP 250 × 62,0 e 4 vigas W 310 × 38,7 de dois vãos de 6 m, ou 8 peças de viga. Cada pilar tem 4
chumbadores; cada ponta de viga, uma ligação.
"""
from __future__ import annotations

import copy
from collections import Counter

import pytest
from test_listas_lotes_aco_as8 import _definir, _ler, _por, galpao  # noqa: F401
from test_macros_de_ligacao_met28 import g  # noqa: F401
from test_macros_de_ligacao_met28c import tesoura  # noqa: F401
from test_pecas_soldadas_met25 import _chapa, obra  # noqa: F401

from estructo.aco import fabricacao as fb
from estructo.aplicacoes import cores_aco as ca
from estructo.aplicacoes import listas_aco as li
from estructo.aplicacoes import planilha_aco as pl
from estructo.modelo import comandos as cm
from estructo.modelo import lotes_aco as la
from estructo.modelo import template_edificio as tpl
from estructo.modelo import validar


# --- o lote de cada elemento, sem a fabricação --------------------------------------------------------------------------
def _confere_com_a_lista(e):
    """A leitura rápida é a das peças da lista."""
    todas = li.pecas(e)
    for campo in (ca.LOTE, ca.FASE):
        esperado: dict[str, set] = {}
        for p in todas:
            for i in p.ids:
                esperado.setdefault(i, set()).add(getattr(p, campo))
        lidos = ca.valores(e, campo)
        assert {i: set(lidos[i]) for i in esperado} == esperado


def test_leitura_rapida_no_galpao(galpao):  # noqa: F811
    _p, e, h = galpao
    assert set(ca.valores(e, ca.LOTE).values()) == {frozenset({""})} and not ca.ha(e, ca.LOTE)
    v1 = _por(li.pecas(e), nome="V1", pavimento="Mezanino")
    _definir(h, e, v1[:1], lote="L1", fase="A")
    _confere_com_a_lista(e)
    assert ca.valores(e, ca.LOTE, v1[0].ids) == {v1[0].ids[0]: frozenset({"L1", ""})}          # um trecho no lote e o outro sem
    _definir(h, e, v1[1:], lote="L2")
    _confere_com_a_lista(e)
    _definir(h, e, _por(li.pecas(e), funcao="Pilar"), lote="L2", fase="B")
    _confere_com_a_lista(e)
    assert ca.valores(e, ca.LOTE, ["não existe"]) == {}


def test_leitura_rapida_da_chapa_soldada_e_da_tesoura(obra, tesoura):  # noqa: F811
    from estructo.aplicacoes import lancar_pecas as lp
    _p, e, h, _v = obra
    c = _chapa(obra, (-0.1, 1.0), (0.1, 1.3), espessura=12.5, onde=lp.FACE_DA_FRENTE)
    [pilar] = [x for x in li.pecas(e) if c.id in x.ids]
    _definir(h, e, [pilar], lote="L1")
    _confere_com_a_lista(e)
    assert ca.valores(e, ca.LOTE)[c.id] == {"L1"}                          # a chapa vai soldada no pilar
    e = tesoura.e
    todas = li.pecas(e)
    [t] = [x for x in todas if len(x.perfis) > 5]
    tesoura.h.executar(li.definir(e, [t], todas, lote="T"))
    _confere_com_a_lista(e)
    assert {ca.valores(e, ca.LOTE)[i] for i in t.ids} == {frozenset({"T"})}


def test_classes_e_cores(galpao):  # noqa: F811
    _p, e, h = galpao
    v1 = _por(li.pecas(e), nome="V1", pavimento="Mezanino")
    _definir(h, e, _por(li.pecas(e), funcao="Pilar"), lote="Lote 10")
    _definir(h, e, _por(li.pecas(e), nome="V2"), lote="Lote 2")
    _definir(h, e, v1[:1], lote="Lote 1")
    vs = ca.valores(e, ca.LOTE)
    linhas = ca.classes(e, ca.LOTE, vs)
    assert [c.rotulo for c in linhas] == ["Lote 1", "Lote 2", "Lote 10", "Trechos em lotes diferentes", "Sem lote"]
    assert len({c.cor for c in linhas}) == 5
    assert ca.Pintura(vs, {}).contar() == {"=Lote 10": 6, "=Lote 2": 2, ca.VARIOS: 1, ca.SEM: 1}      # a V1 do mezanino em dois; a da cobertura, sem
    cores = ca.cores(vs, linhas, frozenset({ca.SEM}))
    assert len(cores) == 9 and cores[v1[0].ids[0]] == ca.COR_VARIOS and {cores[q.id] for q in e.pilares} == {linhas[2].cor}
    so_vigas = {i: v for i, v in vs.items() if i not in {q.id for q in e.pilares}}      # com menos peças à vista, a mesma cor
    assert {c.chave: c.cor for c in ca.classes(e, ca.LOTE, so_vigas)}.items() <= {c.chave: c.cor for c in linhas}.items()


# --- parafusos por lote -------------------------------------------------------------------------------------------------
def _por_item(xs) -> Counter:
    soma: Counter = Counter()
    for x in xs:
        soma[x.item] += x.quantidade
    return soma


def _confere_os_parafusos(e, criterios=()):
    f = fb.fabricacao(e, criterios)
    todas = li.pecas(e, criterios, f)
    xs = li.parafusos(f, todas)
    assert _por_item(xs) == {k: n for k, n in f.parafusos.items() if n > 0}
    assert sum(x.arruelas for x in xs) == sum(n for c, n in f.quantas.items() if c.prefixo == fb.ARRUELA)
    return f, todas, xs


def test_soma_dos_parafusos(galpao, obra, tesoura):  # noqa: F811
    p, e, _h = galpao
    _f, todas, xs = _confere_os_parafusos(e, p.criterios)
    chumbadores = [x for x in xs if x.chumbador]
    assert len(chumbadores) == 6 and {x.quantidade for x in chumbadores} == {4} and {x.peca.funcao for x in chumbadores} == {"Pilar"}
    # cada vão de viga leva os das duas pontas dele, menos onde o parafuso passa pela alma do pilar do meio e prende as duas vigas
    assert all(x.peca is not None and x.peca.funcao == "Viga" for x in xs if not x.chumbador)
    _confere_os_parafusos(obra[1])
    _confere_os_parafusos(tesoura.e)


def test_parafuso_vai_com_a_ultima_peca_montada(galpao):  # noqa: F811
    p, e, h = galpao
    pilares, vigas = _por(li.pecas(e), funcao="Pilar"), _por(li.pecas(e), funcao="Viga")

    def lotes() -> set:
        _f, _t, xs = _confere_os_parafusos(e, p.criterios)
        return {(x.peca.lote, x.peca.fase) for x in xs if not x.chumbador}
    _definir(h, e, pilares, lote="Lote 1")
    assert lotes() == {("Lote 1", "")}                                     # a viga ainda está sem lote
    _definir(h, e, vigas, lote="Lote 2")
    assert lotes() == {("Lote 2", "")}
    _definir(h, e, vigas, fase="Fase 1")
    _definir(h, e, pilares, fase="Fase 2")
    assert lotes() == {("Lote 1", "Fase 2")}                               # a fase manda: aqui o pilar chega depois
    _definir(h, e, vigas, lote="", fase="Fase 3")
    assert lotes() == {("", "Fase 3")}                                     # também a da peça sem lote


def test_parafuso_no_trecho_certo_da_viga(galpao):  # noqa: F811
    """A V1 do mezanino em dois lotes: o do pilar da esquerda vai com o primeiro vão e o da direita com o segundo."""
    p, e, h = galpao
    v1 = sorted(_por(li.pecas(e), nome="V1", pavimento="Mezanino"), key=lambda x: x.centro[0])
    _definir(h, e, v1[:1], lote="E")
    _definir(h, e, v1[1:], lote="D")
    f, _todas, xs = _confere_os_parafusos(e, p.criterios)
    pontas = {"E": min, "D": max}
    for lote, extremo in pontas.items():
        ligacoes = [y for y in f.ligacoes if y.viga_id == v1[0].ids[0]]
        na_ponta = extremo(ligacoes, key=lambda y: y.ponto[0])
        assert sum(x.quantidade for x in xs if x.peca.lote == lote) >= na_ponta.parafusos
    assert sum(x.quantidade for x in xs if x.peca.lote) == _dos_furos(f, v1[0].ids[0])


def test_parafusos_a_mao_e_dos_dois_vaos(galpao):  # noqa: F811
    """São 8 vigas de duas pontas, 16 ligações de 6 parafusos; em 4 delas o mesmo parafuso prende as vigas dos dois lados da alma: 12 × 6 = 72. Bases: 6 × 4."""
    p, e, h = galpao
    f = fb.fabricacao(e, p.criterios)
    assert sum(n for item, n in f.parafusos.items() if not li.e_chumbador(item)) == 72
    assert sum(n for item, n in f.parafusos.items() if li.e_chumbador(item)) == 24


def test_grupo_que_passa_de_um_vao_a_outro(galpao):  # noqa: F811
    from estructo.modelo.pecas_soldadas import ParafusosMetalicos
    p, e, h = galpao
    v1 = sorted(_por(li.pecas(e), nome="V1", pavimento="Mezanino"), key=lambda x: x.centro[0])
    _definir(h, e, v1[:1], lote="E")
    _definir(h, e, v1[1:], lote="D")
    _x, y, z = v1[0].centro
    e.parafusos_metalicos.append(ParafusosMetalicos(nome="G", lugares=[[3.0, y + 0.05, z + 0.3], [9.0, y + 0.05, z + 0.3]], direcao=(0, 0, -1)))
    _f, _todas, xs = _confere_os_parafusos(e, p.criterios)
    assert sorted((x.quantidade, x.peca.lote) for x in xs if x.quantidade == 1) == [(1, "D"), (1, "E")]


def _dos_furos(f, viga: str) -> int:
    """Os parafusos da viga, com o que passa pelas duas uma vez só."""
    return sum(x.quantidade for x in f.fixacoes if any(i == viga for i, _p in x.pecas))


def test_planilha_do_lote(galpao, tmp_path):  # noqa: F811
    p, e, h = galpao
    _definir(h, e, _por(li.pecas(e), funcao="Pilar"), lote="Lote 1", fase="F1")
    todas = _definir(h, e, _por(li.pecas(e), funcao="Viga"), lote="Lote 2", fase="F2")
    f = fb.fabricacao(e, p.criterios)
    inteira = _ler(pl.gravar(e, f, li.pecas(e, p.criterios, f), tmp_path / "o.xlsx"))
    linhas = inteira["Parafusos"][4:-1]
    assert {(x[0], x[5], x[6]) for x in linhas} == {("Chumbador", "Lote 1", "F1"), ("Parafuso com porca e arruela", "Lote 2", "F2")}
    assert inteira["Resumo"][-1][3] == pytest.approx(f.peso)
    parafusos = sum(n for k, n in f.parafusos.items() if n > 0 and "mm" not in k[1])
    assert [x[5] for x in inteira["Resumo"] if x and x[0] in ("Lote 1", "Lote 2")] == [0, parafusos]
    todas = li.pecas(e, p.criterios, f)
    do_2 = _ler(pl.gravar(e, f, [x for x in todas if x.lote == "Lote 2"], tmp_path / "2.xlsx", "Obra", "Lote 2", todas))
    assert do_2["Parafusos"][-1][4] == parafusos and not any(x and str(x[0]).startswith("Arruelas") for x in do_2["Resumo"])
    with pytest.raises(ValueError):
        pl.gravar(e, f, todas[:1], tmp_path / "3.xlsx", "Obra", "Uma peça")


# --- buscas no template do escritório -----------------------------------------------------------------------------------
def _salvar_busca(h, e, nome="Vigas"):
    h.executar(la.salvar_busca(e, la.BuscaSalva(nome, [la.CondicaoDeBusca("Peça", "é", "Viga")])))


def test_template_leva_as_buscas_e_nao_os_lotes(galpao, tmp_path):  # noqa: F811
    p, e, h = galpao
    _definir(h, e, _por(li.pecas(e), funcao="Pilar"), lote="Lote 1")
    _salvar_busca(h, e)
    tpl.salvar(tpl.do_projeto(p, e), tmp_path / "a.json")
    assert la.da(e).lotes                                                  # a obra não perdeu nada
    novo = tpl.novo_edificio(tpl.ler(tmp_path / "a.json"), "Outra obra")
    [o] = novo.organizacao_metalica
    assert [b.nome for b in o.buscas] == ["Vigas"] and not (o.lotes or o.fases or o.lugares) and o.id != la.da(e).id


def test_template_com_busca_estragada_e_recusado(galpao, tmp_path):  # noqa: F811
    p, e, h = galpao
    _salvar_busca(h, e)
    t = tpl.do_projeto(p, e)
    t.edificio.organizacao_metalica[0].buscas[0].condicoes[0].operador = "parece"
    tpl.salvar(t, tmp_path / "a.json")
    with pytest.raises(tpl.TemplateInvalido, match="buscas"):
        tpl.ler(tmp_path / "a.json")


def test_carregar_o_template_na_janela_do_edificio(galpao, tmp_path, qtbot):  # noqa: F811
    from estructo_ui.janelas.edificio import JanelaEdificio
    p, e, h = galpao
    _salvar_busca(h, e)
    tpl.salvar(tpl.do_projeto(p, e), tmp_path / f"a{tpl.EXTENSAO}")
    h.executar(la.apagar_busca(e, "Vigas"))
    _definir(h, e, _por(li.pecas(e), funcao="Pilar"), lote="Lote 1")
    _salvar_busca(h, e, "Minha")
    janela = JanelaEdificio(e, projeto=p)
    qtbot.addWidget(janela)
    assert janela.carregar_template(str(tmp_path / f"a{tpl.EXTENSAO}"))
    [o] = janela.edificio().organizacao_metalica
    assert sorted(b.nome for b in o.buscas) == ["Minha", "Vigas"] and o.lotes == la.da(e).lotes      # os lotes da obra ficam
    assert [b.nome for b in la.da(e).buscas] == ["Minha"]                  # antes do OK, nada muda


def test_juntar_buscas_nao_repete_nome():
    a = la.OrganizacaoMetalica(buscas=[la.BuscaSalva("vigas", [la.CondicaoDeBusca("Peça", "é", "Viga")])])
    b = copy.deepcopy(a)
    b.buscas[0].nome = "Vigas"
    [o] = la.com_as_buscas([a], [b])
    assert [x.nome for x in o.buscas] == ["vigas"] and la.com_as_buscas([], []) == []


# --- lista de material das pranchas -------------------------------------------------------------------------------------
def _lista(p, e) -> list[list[str]]:
    """Os textos da lista de material, linha por linha, da esquerda para a direita."""
    from estructo.aplicacoes import metalica_desenho as md
    docs, _avisos = md.documentos(e, p.criterios, md.Escolha(desenhos=frozenset({md.LISTA})))
    por: dict[tuple, list] = {}
    for k, d in enumerate(docs):
        for a in (o.anotacao for o in d.objetos if o.anotacao is not None):
            por.setdefault((k, -round(a.pontos[0][1], 3)), []).append((a.pontos[0][0], a.texto))
    return [[t for _x, t in sorted(v)] for _y, v in sorted(por.items())]


def _tem(linhas, *textos) -> bool:
    return any(all(t in x for t in textos) for x in linhas)


def test_lista_sem_lote_fica_como_era(galpao):  # noqa: F811
    p, e, h = galpao
    antes = _lista(p, e)
    assert not any(t in ("LOTE", "FASE") or t.startswith("PESO POR") for x in antes for t in x)
    _salvar_busca(h, e)                                                    # só a busca não muda a prancha
    assert _lista(p, e) == antes


def test_lista_de_material_por_lote(galpao):  # noqa: F811
    p, e, h = galpao
    todas = li.pecas(e, p.criterios)
    vigas = _por(todas, funcao="Viga")
    _definir(h, e, _por(todas, funcao="Pilar"), lote="Lote 1")
    _definir(h, e, vigas[:3], lote="Lote 2")
    f, _t, _xs = _confere_os_parafusos(e, p.criterios)
    linhas = _lista(p, e)
    textos = [t for x in linhas for t in x]
    assert "LOTE" in textos and "FASE" not in textos and "PESO POR LOTE" in textos
    assert sum(n for m in {v.marca for v in vigas} for n in [sum(int(x[1]) for x in linhas if x[0] == m and "Lote 2" in x)]) == 3
    from estructo.aplicacoes.metalica_folha import _dec
    assert _tem(linhas, "Lote 2", "3", _dec(sum(v.peso for v in vigas[:3]))) and _tem(linhas, "Sem lote", "5", _dec(sum(v.peso for v in vigas[3:])))
    assert f"PESO TOTAL {_dec(f.peso)} kg" in textos
    assert any(x[0].startswith("Chumbador CB") and "24" in x and "Lote 1" in x for x in linhas), [x for x in linhas if x[0].startswith("Chumb")]   # a marca do desenho do chumbador (MET.37)


def test_quadro_de_muitos_lotes_vai_para_outra_folha(galpao, monkeypatch):  # noqa: F811
    from estructo.aplicacoes import metalica_desenho as md
    p, e, h = galpao
    monkeypatch.setattr(md, "LINHAS_POR_COLUNA", 20)

    def folhas() -> int:
        return len(md.documentos(e, p.criterios, md.Escolha(desenhos=frozenset({md.LISTA})))[0])
    assert folhas() == 1
    for k, x in enumerate(li.pecas(e)):                                    # 14 linhas de peças e 14 de lotes: juntas, passam da folha
        _definir(h, e, [x], lote=f"Lote {k}")
    assert folhas() == 2


# --- o mapa na planta e no 3D -------------------------------------------------------------------------------------------
@pytest.fixture
def em_lotes(galpao, qtbot):  # noqa: F811
    """O programa com o galpão: pilares no Lote 1 e vigas do mezanino no Lote 2; as da cobertura, sem lote."""
    from estructo_ui.janela_principal import JanelaPrincipal
    p, e, h = galpao
    _definir(h, e, _por(li.pecas(e), funcao="Pilar"), lote="Lote 1")
    _definir(h, e, _por(li.pecas(e), pavimento="Mezanino"), lote="Lote 2")
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.resize(1500, 900)
    j.show()
    j.definir_projeto(p)
    j.selecionar_na_arvore(j.nos["Edifícios"].child(0).data())
    return j, p, j.projeto.edificios[0]


def _cor(classe_ou_cor):
    from PySide6.QtGui import QColor
    return QColor(classe_ou_cor).getRgbF()[:3]


def test_mapa_por_lote_sem_processar(em_lotes):
    j, _p, e = em_lotes
    assert j.contexto_do_resultado() is None and j.alternar_mapa(True) and j.mapa_criterio == ca.LOTE
    vista = j.vista_principal.vista3d
    mapa, legenda = vista.cena.mapa_cores, vista.legenda_mapa
    assert mapa[e.pilares[0].id] == _cor(ca.CORES[0]) and mapa[e.pavimentos[1].vigas[0].id] == _cor(ca.CORES[1]) and mapa[e.pavimentos[2].vigas[0].id] == _cor(ca.COR_SEM)
    assert [legenda.criterio.itemText(k) for k in range(legenda.criterio.count())] == ["Lote"]          # sem fase e sem resultado
    assert {k: n.text() for k, (_a, _c, n) in legenda.linhas.items()} == {"=Lote 1": "6", "=Lote 2": "2", ca.SEM: "2"}
    assert not legenda.mudou.isVisible()
    legenda.linhas["=Lote 1"][1].click()                                   # desligado, o pilar fica em vulto
    assert e.pilares[0].id not in vista.cena.mapa_cores and e.pavimentos[1].vigas[0].id in vista.cena.mapa_cores
    assert not j.alternar_mapa(False) and vista.cena.mapa_cores is None and legenda.isHidden()


def test_mapa_acompanha_o_modelo_e_some_com_o_ultimo_lote(em_lotes):
    j, _p, e = em_lotes
    j.colorir_por(ca.LOTE)
    vista = j.vista_principal.vista3d
    v = e.pavimentos[2].vigas[0]
    j.definir_lote_das_pecas(ca.LOTE, "Lote 3", {v.id})
    j._apos_alteracao_agora()  # noqa: SLF001
    assert vista.cena.mapa_cores[v.id] == _cor(ca.CORES[2]) and vista.legenda_mapa.linhas["=Lote 3"][2].text() == "1"
    j.definir_lote_das_pecas(ca.LOTE, "", set(ca.elementos(e)))
    j._apos_alteracao_agora()  # noqa: SLF001
    assert not j.mapa_ligado and vista.cena.mapa_cores is None and j.mapa_criterio == "aproveitamento"
    assert not j.alternar_mapa(True) and "Processe" in j.statusBar().currentMessage()


def test_planta_por_lote(em_lotes, qtbot):
    j, _p, e = em_lotes
    j.definir_arranjo("Só planta")
    j.abrir_editor(j.vista_principal.alvo)
    planta = j.abas_centrais.currentWidget().plantas["Planta"]
    j.colorir_por(ca.LOTE)
    cores = planta.mapa(planta.pavimento_ativo)
    assert cores[e.pilares[0].id] == ca.CORES[0]
    desenhados = {f.elemento_id for f in planta.figuras if f.camada == "ativo"} & set(ca.elementos(e))
    assert sum(int(n.text()) for _a, _c, n in planta.legenda_mapa.linhas.values()) == len(desenhados)


# --- as Propriedades ----------------------------------------------------------------------------------------------------
def test_lote_nas_propriedades(em_lotes):
    j, _p, e = em_lotes
    faixa = j.inspector.lotes
    pilar, viga = e.pilares[0], e.pavimentos[2].vigas[0]
    j._selecionar_do_3d({pilar.id})  # noqa: SLF001
    assert not faixa.isHidden() and faixa.campos[ca.LOTE].currentText() == "Lote 1" and faixa.campos[ca.FASE].currentText() == ""
    j._selecionar_do_3d({pilar.id, viga.id})  # noqa: SLF001
    assert faixa.campos[ca.LOTE].currentText() == "" and faixa.campos[ca.LOTE].lineEdit().placeholderText() == "(vários)"
    campo = faixa.campos[ca.LOTE].lineEdit()
    campo.setText("")
    campo.editingFinished.emit()                                           # sem digitar, o misto não muda
    assert la.da(e).lotes[pilar.id] == "Lote 1"
    campo.setModified(True)
    faixa.campos[ca.LOTE].setEditText("lote 2")
    campo.setModified(True)
    campo.editingFinished.emit()
    campo.editingFinished.emit()
    assert la.da(e).lotes[pilar.id] == la.da(e).lotes[viga.id] == "Lote 2"         # o nome que a obra já tem
    j.desfazer_modelo()
    assert la.da(e).lotes[pilar.id] == "Lote 1" and viga.id not in la.da(e).lotes
    j._selecionar_do_3d({pilar.id})  # noqa: SLF001
    faixa.campos[ca.LOTE].activated.emit(0)                                # «Sem lote», na lista
    assert pilar.id not in la.da(e).lotes
    j._selecionar_do_3d(())  # noqa: SLF001
    assert faixa.isHidden()


def _digitar(caixa, texto: str, enter: bool = True) -> None:
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    caixa.lineEdit().selectAll()
    QTest.keyClicks(caixa.lineEdit(), texto)
    if enter:
        QTest.keyClick(caixa.lineEdit(), Qt.Key.Key_Return)


def test_digitar_nao_completa_com_outro_lote(em_lotes):
    j, p, e = em_lotes
    pilar, viga = e.pilares[0].id, e.pavimentos[2].vigas[0].id
    j.definir_lote_das_pecas(ca.LOTE, "Lote 10", set(ca.elementos(e)))
    j._selecionar_do_3d({pilar})  # noqa: SLF001
    campo = j.inspector.lotes.campos[ca.LOTE]
    _digitar(campo, "Lote 1")
    assert la.da(e).lotes[pilar] == "Lote 1"
    _digitar(campo, "sem lote")
    assert pilar not in la.da(e).lotes
    lista = j.abrir_listas_do_aco()
    lista.escolher({viga})
    _digitar(lista.campos["lote"][0], "Lote 1")
    assert la.da(e).lotes[viga] == "Lote 1"
    lista.close()


def test_digitado_sem_enter_vai_para_as_pecas_de_antes(em_lotes, qtbot):
    j, _p, e = em_lotes
    a, b = e.pilares[0].id, e.pilares[1].id
    for depois in ({b}, ()):
        j._selecionar_do_3d({a})  # noqa: SLF001
        _digitar(j.inspector.lotes.campos[ca.LOTE], f"Novo {len(depois)}", enter=False)
        j._selecionar_do_3d(depois)  # noqa: SLF001
        qtbot.waitUntil(lambda n=len(depois): la.da(e).lotes[a] == f"Novo {n}", timeout=5000)
        assert la.da(e).lotes[b] == "Lote 1" and j._selecao_3d == frozenset(depois)  # noqa: SLF001


def test_tab_do_lote_para_a_fase(em_lotes, qtbot):
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    j, _p, e = em_lotes
    j.abrir_editor(j.vista_principal.alvo)
    j._selecionar_do_3d({e.pilares[0].id})  # noqa: SLF001
    j.activateWindow()
    campos = j.inspector.lotes.campos
    qtbot.waitUntil(lambda: campos[ca.LOTE].isVisible(), timeout=5000)
    campos[ca.LOTE].setFocus()
    _digitar(campos[ca.LOTE], "K1", enter=False)
    QTest.keyClick(campos[ca.LOTE], Qt.Key.Key_Tab)
    qtbot.wait(300)
    assert la.da(e).lotes[e.pilares[0].id] == "K1" and campos[ca.FASE].hasFocus()


def test_dois_edificios(em_lotes):
    """O pavimento de trabalho é de um; as peças, as cores e a lista são do outro, que está à vista."""
    from copy import deepcopy
    j, p, e = em_lotes
    lista = j.abrir_listas_do_aco()
    outro = deepcopy(e)
    outro.id, outro.organizacao_metalica = "outro", []
    for pav in outro.pavimentos:
        pav.id += "-outro"
        for v in pav.vigas:
            v.id += "-outro"
    for q in outro.pilares:
        q.id += "-outro"
    outro.parafusos_metalicos, outro.chapas_metalicas, outro.barras_metalicas = [], [], []
    p.edificios.append(outro)
    j.pavimento_atual = outro.pavimentos[1].id
    assert j._edificio_de_trabalho() is outro  # noqa: SLF001
    vista, pilar = j.vista_principal.vista3d, e.pilares[0].id
    lista.das_cores[ca.LOTE].trigger()
    assert j.mapa_ligado and vista.cena.mapa_cores[pilar] == _cor(ca.CORES[0]) and vista.botao_mapa.isChecked()
    j.alternar_mapa(False)
    vista.botao_mapa.click()
    assert j.mapa_ligado and j.mapa_criterio == ca.LOTE
    j._selecionar_do_3d({pilar})  # noqa: SLF001
    assert not j.inspector.lotes.isHidden() and j.inspector.lotes.campos[ca.LOTE].currentText() == "Lote 1"
    _digitar(j.inspector.lotes.campos[ca.LOTE], "Lote 7")
    assert la.da(e).lotes[pilar] == "Lote 7" and not outro.organizacao_metalica
    assert j.alternar_mapa(True, outro) and "Processe" in j.statusBar().currentMessage()          # o outro não tem lotes: as cores deste ficam
    assert vista.cena.mapa_cores[pilar] is not None and j.mapa_criterio == ca.LOTE
    lista.close()


def test_sem_lotes_o_mapa_passa_para_as_fases(em_lotes):
    j, _p, e = em_lotes
    j.definir_lote_das_pecas(ca.FASE, "F1", {e.pilares[0].id})
    j.colorir_por(ca.LOTE)
    j.definir_lote_das_pecas(ca.LOTE, "", set(ca.elementos(e)))
    j._apos_alteracao_agora()  # noqa: SLF001
    vista = j.vista_principal.vista3d
    assert j.mapa_ligado and j.mapa_criterio == ca.FASE and not vista.legenda_mapa.isHidden()
    assert vista.cena.mapa_cores[e.pilares[0].id] == _cor(ca.CORES[0])


def test_legenda_com_muitos_lotes_cabe_na_vista(em_lotes, qtbot):
    j, _p, e = em_lotes
    vista = j.vista_principal.vista3d
    j.colorir_por(ca.LOTE)
    baixa = vista.legenda_mapa
    assert baixa.rolagem.height() == baixa.grade.sizeHint().height()
    o = la.da(e)
    o.lotes.update({f"x{k}": f"Lote {k}" for k in range(3, 60)})
    e.barras_metalicas = [type("B", (), {"id": f"x{k}"})() for k in range(3, 60)]
    do_aco = {f"x{k}": frozenset({f"Lote {k}"}) for k in range(3, 60)}
    baixa.mostrar(ca.LOTE, ca.classes(e, ca.LOTE, do_aco), ca.Pintura(do_aco, {}).contar(), frozenset(), False)
    assert len(baixa.linhas) == 58 and baixa.height() <= vista.area_desenho.height() and baixa.rolagem.height() < baixa.grade.sizeHint().height()
    e.barras_metalicas = []


def test_faixa_so_no_aco(em_lotes):
    from copy import deepcopy

    from estructo_ui import lotes_tela
    _j, p, e = em_lotes
    concreto = deepcopy(e)
    for x in concreto.pilares[0].lances:
        x.perfil = ""
    faixa = lotes_tela.FaixaDeLotes()
    lotes_tela.preencher(faixa, concreto, {concreto.pilares[0].id})
    assert faixa.isHidden()
    lotes_tela.preencher(faixa, concreto, {concreto.pilares[0].id, concreto.pilares[1].id})
    assert faixa.ids == {concreto.pilares[1].id}


# --- a vista de trabalho do aço -----------------------------------------------------------------------------------------
def test_vista_de_trabalho_colorida(em_lotes, qtbot):
    j, _p, e = em_lotes
    v = j.abrir_nos_e_barras()
    q, pilar, viga = v.quadro_3d, e.pilares[0].id, e.pavimentos[2].vigas[0].id
    do_layer = dict(q.cores)
    lista = v.abrir_listas_do_aco()
    assert lista.das_cores[ca.LOTE].isEnabled() and not lista.das_cores[ca.FASE].isEnabled()
    lista.das_cores[ca.LOTE].trigger()
    assert q.cores[pilar] == ca.CORES[0] and q.cores[viga] == ca.COR_SEM and v.quadro_plano.cores == do_layer
    assert v.escolha_das_cores.valor() == ca.LOTE and not v.legenda_mapa.isHidden()
    v.legenda_mapa.linhas["=Lote 1"][1].click()
    assert q.cores[pilar] not in ca.CORES
    v.legenda_mapa.linhas["=Lote 1"][1].click()
    v.definir_selecao({pilar})
    v.elementoClicado.emit(pilar, False)
    qtbot.waitUntil(lambda: not v.propriedades.lotes.isHidden(), timeout=5000)
    assert v.propriedades.lotes.campos[ca.LOTE].currentText() == "Lote 1"
    v.propriedades.lotes.definido.emit(ca.LOTE, "Lote 2", v.propriedades.lotes.ids)
    qtbot.waitUntil(lambda: q.cores[pilar] == ca.CORES[1], timeout=5000)
    v.legenda_mapa.fecharPedido.emit()
    assert q.cores == do_layer and v.legenda_mapa.isHidden() and v.escolha_das_cores.valor() == ""
    lista.close()
    v.close()
