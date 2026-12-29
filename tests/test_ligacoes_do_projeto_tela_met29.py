"""MET.29: as telas das ligações do projeto: a lista de grupos, a calculadora ligada ao nó e o botão «Importar ligações»."""
from __future__ import annotations

import pytest
from test_ligacoes_do_projeto_met29 import carregar, entrada, galpao
from test_ligacoes_do_projeto_met29d import com_opostas, com_viga_em_viga

from estructo.aco import ligacao_guardada as gd
from estructo.aco import ligacao_tipos as lt
from estructo.aplicacoes import importar_ligacoes as il
from estructo.aplicacoes import ligacoes_do_projeto as lj
from estructo.modelo import comandos as cm
from estructo.modelo import elementos as el
from estructo.modelo import ligacoes_projeto as lgp
from estructo.modelo import nos_metalicos as nm


@pytest.fixture
def j(qtbot):
    from estructo_ui.janela_principal import JanelaPrincipal
    janela = JanelaPrincipal()
    qtbot.addWidget(janela)
    g = galpao()
    carregar(g)
    janela.definir_projeto(g.projeto)
    yield janela
    janela.ligacoes.fechar()


def edificio(j):
    return j.projeto.edificios[0]


def aprovar(j, x) -> None:
    """Como o Calcular guarda quando atende, sem esperar os elementos finitos."""
    y = lj.copy.deepcopy(x)
    y.resultado = {"ok": True, "aproveitamento": 0.5, "governa": "Chapas", "caso": "ELU 1", "assinatura": lgp.assinatura(y.entrada)}
    assert j.ligacoes.guardar(y)


def item_da(lista, nome: str):
    from PySide6.QtWidgets import QTreeWidgetItem
    return next((i for i in lista._todos() if i.text(0).startswith(f"{nome} (")), QTreeWidgetItem([""] * 6))


def test_sugerir_dimensionar_e_importar_pela_lista(j, qtbot):
    j.registro.executar("metalica.ligacoes_projeto")
    lista = j.ligacoes.lista
    assert not lista.vazia.isHidden() and not lista.importar_bt.isEnabled()
    lista.sugerir_bt.click()
    qtbot.waitUntil(lambda: lista.vazia.isHidden())
    e = edificio(j)
    nos = sum(len(x.lugares) for x in e.ligacoes_projeto)
    assert nos == 6 + 6 + 4 and all(x.origem == lgp.DO_PORTICO for x in e.ligacoes_projeto)
    assert "kN" in item_da(lista, "LG1").text(3) or "tf" in item_da(lista, "LG1").text(3)
    for x in list(e.ligacoes_projeto):
        aprovar(j, x)
    qtbot.waitUntil(lista.importar_bt.isEnabled)
    lista.importar_bt.click()
    assert len(e.ligacoes_metalicas) == nos and all(il.situacao(e, x, j.ligacoes.chave()).nome == il.NO_3D for x in e.ligacoes_projeto)
    qtbot.waitUntil(lambda: item_da(lista, "LG1").text(5) == il.NO_3D)
    # um desfazer tira tudo do 3D, e a lista volta a oferecer
    j.desfazer_modelo()
    assert not e.ligacoes_metalicas
    qtbot.waitUntil(lista.importar_bt.isEnabled)


def test_a_lista_diz_o_que_o_modelo_desatualizou(j, qtbot):
    lista = j.ligacoes.abrir_lista()
    lista.sugerir_bt.click()
    e = edificio(j)
    for x in list(e.ligacoes_projeto):
        aprovar(j, x)
    b = e.barras_metalicas[0]
    assert j._executar_dominio(cm.alterar(e, b.id, carga_permanente=60.0))
    qtbot.waitUntil(lambda: item_da(lista, "LG1").text(5).startswith(il.DESATUALIZADA))
    assert not j.ligacoes.importar()
    lista.arvore.clearSelection()
    assert lista.atualizar_esforcos()
    situacoes = {il.situacao(e, x, j.ligacoes.chave()).nome for x in e.ligacoes_projeto}
    # as vigas de cima não sentem a carga nova na mesma medida, mas nenhuma fica com esforço velho
    assert il.DESATUALIZADA not in situacoes and il.A_DIMENSIONAR in situacoes


def test_juntar_e_separar_pela_lista(j, qtbot):
    lista = j.ligacoes.abrir_lista()
    lista.sugerir_bt.click()
    qtbot.waitUntil(lambda: lista.vazia.isHidden())
    e = edificio(j)
    grupo = next(x for x in e.ligacoes_projeto if len(x.lugares) > 1)
    no = item_da(lista, grupo.nome).child(0)
    lista.arvore.clearSelection()
    no.setSelected(True)
    assert lista.botoes["separar"].isEnabled() and lista.separar()
    antes = len(e.ligacoes_projeto)
    nova = e.ligacoes_projeto[-1]
    assert len(nova.lugares) == 1
    qtbot.waitUntil(lambda: item_da(lista, nova.nome).childCount() == 1)
    lista.arvore.clearSelection()
    item_da(lista, grupo.nome).setSelected(True)
    item_da(lista, nova.nome).setSelected(True)
    assert lista.juntar() and len(e.ligacoes_projeto) == antes - 1


def test_criar_pelo_no_calcular_e_importar(j, qtbot, monkeypatch):
    e = edificio(j)
    vista = j.abrir_nos_e_barras()
    no = next(n for n in vista.quadro_3d.conteudo.nos if n.ponto == pytest.approx((0.0, 0.0, 0.0)))
    vista._nos_escolhidos([no.ponto], False)
    vista.painel_nos.botao_ligacao.click()
    [aberta] = j.ligacoes.calculadoras.values()
    calc = aberta.calc
    assert calc.tipo.currentData() == lt.BASE and calc.tipo.count() == 1 and not calc.pilar.isEnabled()
    assert e.ligacoes_projeto[0].origem == lgp.DO_PORTICO and "LG1" in calc.faixa.texto.text()
    # a entrada da tela é a guardada, sem perder casas nos esforços
    assert aberta.entrada() == e.ligacoes_projeto[0].entrada and not aberta.mudada
    # os outros cinco pés, parecidos, entram no mesmo detalhe
    assert not aberta.parecidos_bt.isHidden()
    aberta.parecidos_bt.click()
    n = len(e.ligacoes_projeto[0].lugares)
    assert n > 1 and f"{n} nós" in calc.faixa.texto.text()
    assert not aberta.importar_bt.isEnabled()
    calc.elemento.setValue(80.0)
    from estructo.aco import ligacao_mef as lm
    monkeypatch.setattr(lm, "calcular", lambda g, avanco=None: _aprovado(g))
    monkeypatch.setattr(calc, "_mostrar", lambda r: setattr(calc, "resultado", r))
    assert calc.calcular()
    assert e.ligacoes_projeto[0].resultado["ok"] and aberta.importar_bt.isEnabled(), calc.faixa.texto.text()
    aberta.importar_bt.click()
    assert len(e.ligacoes_metalicas) == n and "No 3D" in calc.faixa.texto.text() and not aberta.importar_bt.isEnabled()
    # editar e calcular de novo refaz as mesmas no 3D
    macros = [m.id for m in e.ligacoes_metalicas]
    calc.t_chapa.setValue(calc.t_chapa.value() + 6)
    assert calc.calcular() and aberta.importar()
    assert [m.id for m in e.ligacoes_metalicas] == macros
    assert {c.espessura for c in e.chapas_metalicas} == {calc.t_chapa.value()}
    calc.close()


def _aprovado(g):
    from types import SimpleNamespace
    v = SimpleNamespace(conferencia=SimpleNamespace(aproveitamento=0.5), caso=next(iter(g.casos)))
    return SimpleNamespace(ok=True, casos=[], maximos=lambda: {"Chapas": v})


def test_a_tela_le_e_devolve_todos_os_tipos(j, qtbot):
    """O que a calculadora ligada mostra volta igual ao projeto: nada muda só por abrir."""
    from estructo.aco import ancoragem as anc
    from estructo_ui.janelas.calculadora_ligacao_metalica import CalculadoraLigacaoMetalica
    calc = CalculadoraLigacaoMetalica(calcular_ao_abrir=False)
    qtbot.addWidget(calc)
    casos = {"C1": (1.234, -2.345, -60.123, 0.0, 40.567, 0.001)}
    for tipo in (lt.TOPO, lt.SOLDADA, lt.CHAPA_SIMPLES, lt.EMENDA_TOPO, lt.EMENDA_TALAS, lt.BASE):
        for ancorar in (None, anc.GANCHO, anc.PARABOLT, anc.QUIMICO) if tipo == lt.BASE else (None,):
            p = entrada(tipo, casos=casos)
            if ancorar:
                lt.ancorar(p, ancorar)
            d = gd.guardar(p, 4.0, 6.5)
            calc.abrir_dados(gd.ler(d), 4.0, 6.5)
            volta = gd.guardar(calc.dados(), calc.limite.value(), calc.vao.value())
            _iguais(volta, d)


def _iguais(a, b) -> None:
    assert set(a) == set(b)
    for c in a:
        x, y = a[c], b[c]
        if isinstance(x, float) and isinstance(y, float):
            assert x == pytest.approx(y, abs=0.06), c
        elif c in ("furos", "furos_mesa"):
            assert {k: v for k, v in x.items() if k != "posicoes"} == {k: v for k, v in y.items() if k != "posicoes"}, c
            assert [v for q in sorted(x["posicoes"]) for v in q] == pytest.approx([v for q in sorted(y["posicoes"]) for v in q], abs=0.06), c
        else:
            assert x == y, c


def test_fechar_com_mudanca_pergunta(j, qtbot, monkeypatch):
    lista = j.ligacoes.abrir_lista()
    lista.sugerir_bt.click()
    x = edificio(j).ligacoes_projeto[0]
    aberta = j.ligacoes.abrir(x.id)
    antes = aberta.calc.t_chapa.value()
    aberta.calc.t_chapa.setValue(antes + 3)
    monkeypatch.setattr(aberta, "perguntar", lambda: "cancelar")
    assert not aberta.calc.close() and aberta.calc.isVisible()
    monkeypatch.setattr(aberta, "perguntar", lambda: "guardar")
    assert aberta.calc.close() and j.ligacoes.ligacao(x.id).entrada["t_chapa"] == antes + 3
    outra = j.ligacoes.abrir(x.id)
    assert outra is not aberta and outra.calc.t_chapa.value() == antes + 3


def _abrir(j, no: str):
    """A primeira ligação sugerida desse tipo de nó, aberta na calculadora com o cálculo trocado por um que aprova."""
    j.ligacoes.abrir_lista().sugerir_bt.click()
    x = next(q for q in edificio(j).ligacoes_projeto if q.no == no)
    return x, j.ligacoes.abrir(x.id)


def _trocar_casos(j, x, casos: dict, **mudar) -> None:
    y = lj.copy.deepcopy(j.ligacoes.ligacao(x.id))
    y.entrada["casos"] = casos
    for k, v in mudar.items():
        setattr(y, k, v)
    assert j.ligacoes.guardar(y)


def test_esforcos_novos_entram_na_calculadora_que_esta_sendo_editada(j, qtbot, monkeypatch):
    """Editar a chapa e, antes de calcular, atualizar os esforços do projeto: a tela calcula com os novos, e a edição fica."""
    from estructo.aco import ligacao_mef as lm
    x, aberta = _abrir(j, lgp.MESA)
    calc = aberta.calc
    monkeypatch.setattr(lm, "calcular", lambda g, avanco=None: _aprovado(g))
    monkeypatch.setattr(calc, "_mostrar", lambda r: setattr(calc, "resultado", r))
    calc.t_chapa.setValue(calc.t_chapa.value() + 6)
    chapa, novos = calc.t_chapa.value(), {"ELU novo": [1.25, 0.0, -91.0, 0.0, 47.0, 0.0]}
    _trocar_casos(j, x, novos)
    qtbot.waitUntil(lambda: aberta.entrada()["casos"] == novos)
    assert calc.t_chapa.value() == chapa and aberta.mudada
    assert calc.calcular()
    y = j.ligacoes.ligacao(x.id)
    assert y.entrada["casos"] == novos and y.entrada["t_chapa"] == chapa and y.origem == lgp.DO_PORTICO and y.resultado["ok"]
    # os que o usuário digitou na tela não se perdem, e a ligação passa a ser de esforços digitados
    calc.casos.item(0, 3).setText("-9,9")
    _trocar_casos(j, x, {"ELU outro": [0.0, 0.0, -120.0, 0.0, 60.0, 0.0]})
    assert calc.calcular()
    y = j.ligacoes.ligacao(x.id)
    assert [c[2] for c in y.entrada["casos"].values()] == [pytest.approx(-9.9 * 9.80665)] and y.origem == lgp.DIGITADOS


def test_esforcos_novos_entram_mesmo_com_outro_campo_ilegivel(j, qtbot, monkeypatch):
    from estructo.aco import ligacao_mef as lm
    x, aberta = _abrir(j, lgp.MESA)
    monkeypatch.setattr(lm, "calcular", lambda g, avanco=None: _aprovado(g))
    monkeypatch.setattr(aberta.calc, "_mostrar", lambda r: None)
    certo, novos = aberta.calc.alturas.text(), {"ELU novo": [0.0, 0.0, -191.0, 0.0, 97.0, 0.0]}
    aberta.calc.alturas.setText("abc")
    assert aberta.entrada() is None
    _trocar_casos(j, x, novos)
    qtbot.waitUntil(lambda: aberta._casos_da_tela()[0] == novos)
    aberta.calc.alturas.setText(certo)
    assert aberta.calc.calcular()
    y = j.ligacoes.ligacao(x.id)
    assert y.entrada["casos"] == novos and y.origem == lgp.DO_PORTICO


def test_calcular_usa_os_esforcos_de_agora(j, qtbot, monkeypatch):
    """Calcular logo depois de o projeto mudar usa os esforços novos; os que mudam durante o cálculo não ficam com o resultado dos velhos."""
    from estructo.aco import ligacao_mef as lm
    x, aberta = _abrir(j, lgp.MESA)
    usados, durante = [], []

    def calcular(g, avanco=None):
        usados.append(list(g.casos))
        return _aprovado(g)
    monkeypatch.setattr(lm, "calcular", calcular)
    monkeypatch.setattr(aberta.calc, "_mostrar", lambda r: durante and _trocar_casos(j, x, durante.pop()))
    _trocar_casos(j, x, {"ELU novo": [0.0, 0.0, -91.0, 0.0, 47.0, 0.0]})
    aberta.calc.calcular()
    y = j.ligacoes.ligacao(x.id)
    assert usados == [["ELU novo"]] and y.resultado["ok"] and y.resultado["assinatura"] == lgp.assinatura(y.entrada)
    durante.append({"ELU maior": [0.0, 0.0, -200.0, 0.0, 90.0, 0.0]})
    aberta.calc.calcular()
    y = j.ligacoes.ligacao(x.id)
    assert list(y.entrada["casos"]) == ["ELU maior"] and y.resultado.get("assinatura") != lgp.assinatura(y.entrada)
    assert "calcule de novo" in aberta.calc.faixa.texto.text() and not aberta.importar_bt.isEnabled()


def test_ligacao_apagada_com_a_calculadora_aberta_nao_volta(j, qtbot, monkeypatch):
    from estructo.aco import ligacao_mef as lm
    x, aberta = _abrir(j, lgp.MESA)
    monkeypatch.setattr(lm, "calcular", lambda g, avanco=None: _aprovado(g))
    monkeypatch.setattr(aberta.calc, "_mostrar", lambda r: setattr(aberta.calc, "resultado", r))
    j.ligacoes.guardar([], apagar=[x.id])
    aberta.calc.calcular()
    assert j.ligacoes.ligacao(x.id) is None and "saiu do projeto" in aberta.calc.faixa.texto.text()


def test_ligacao_que_nao_se_le_nao_se_calcula(j, qtbot):
    x, aberta = _abrir(j, lgp.BASE)
    aberta.calc.close()
    y = lj.copy.deepcopy(j.ligacoes.ligacao(x.id))
    y.entrada["aco_chapa"] = "aço que não existe"
    assert j.ligacoes.guardar(y)
    aberta = j.ligacoes.abrir(x.id)
    calc = aberta.calc
    assert "não se lê" in calc.faixa.texto.text()
    assert not (calc.calcular_bt.isEnabled() or aberta.guardar_bt.isEnabled() or aberta.importar_bt.isEnabled())
    calc.t_chapa.setValue(calc.t_chapa.value() + 6)
    assert not aberta.importar() and j.ligacoes.ligacao(x.id).entrada == y.entrada and calc.close()


def test_a_lista_avisa_a_viga_dos_dois_lados(j, qtbot):
    lista = j.ligacoes.abrir_lista()
    lista.sugerir_bt.click()
    qtbot.waitUntil(lambda: lista.vazia.isHidden())
    com = [x for x in edificio(j).ligacoes_projeto if "outra" in x.entrada]
    assert com and lista.nota.isHidden()                    # as duas vigas estão na conta
    y = lj.copy.deepcopy(com[0])
    del y.entrada["outra"]
    assert j.ligacoes.guardar(y)
    qtbot.waitUntil(lambda: not lista.nota.isHidden())
    assert lista.nota.text().startswith(f"{y.nome}: há viga do outro lado do apoio fora da conta")


def test_calculadora_ligada_mostra_as_duas_vigas_com_um_detalhe_so(j, qtbot, monkeypatch):
    """MET.29b: mudar a chapa de um lado muda a dos dois; os esforços são de cada um, e o Calcular guarda os dois."""
    from estructo.aco import ligacao_mef as lm
    j.ligacoes.abrir_lista().sugerir_bt.click()
    x = lj.copy.deepcopy(next(x for x in edificio(j).ligacoes_projeto if "outra" in x.entrada))
    aberta = j.ligacoes.abrir(x.id)
    calc = aberta.calc
    assert calc.dois_lados.isChecked() and calc.dois_lados.isEnabled() and not aberta.mudada and not calc.apoio.isEnabled()
    calc.trocar_lado(True)
    assert not aberta.mudada and not calc.rebaixo.isVisibleTo(calc)
    calc.t_chapa.setValue(calc.t_chapa.value() + 6)
    calc.casos.item(0, 3).setText("-9,9")
    monkeypatch.setattr(lm, "calcular", lambda g, avanco=None: _aprovado(g))
    monkeypatch.setattr(calc, "_mostrar", lambda r: None)
    assert calc.calcular()
    y = j.ligacoes.ligacao(x.id)
    um, *_ = y.entrada["casos"]
    assert y.entrada["t_chapa"] == y.entrada["outra"]["t_chapa"] == x.entrada["t_chapa"] + 6
    assert y.entrada["outra"]["casos"][um][2] == pytest.approx(-9.9 * 9.80665) and y.entrada["casos"] == x.entrada["casos"]
    assert y.origem == lgp.DIGITADOS and calc.mesmo_detalhe
    # os esforços novos do projeto chegam aos dois lados com o outro nos campos
    z = lj.copy.deepcopy(y)
    z.entrada["casos"] = {"ELU novo": [0.0, 0.0, -91.0, 0.0, 47.0, 0.0]}
    gd.por_a_outra(z.entrada, {"ELU novo": [0.0, 0.0, -31.0, 0.0, -17.0, 0.0]})
    calc.t_chapa.setValue(calc.t_chapa.value() + 3)
    assert j.ligacoes.guardar(z)
    qtbot.waitUntil(lambda: aberta._casos_da_tela() == (z.entrada["casos"], gd.casos_da_outra(z.entrada)))
    assert aberta.mudada and calc._no_outro
    # sem par nos nós, não há o que ligar
    so = next(x for x in edificio(j).ligacoes_projeto if x.no == lgp.MESA and "outra" not in x.entrada)
    outra = j.ligacoes.abrir(so.id).calc
    assert not outra.dois_lados.isEnabled() and not outra.dois_lados.isChecked()


def test_desligar_e_religar_a_outra_viga_nao_troca_os_esforcos_dela(j):
    j.ligacoes.abrir_lista().sugerir_bt.click()
    x = lj.copy.deepcopy(next(x for x in edificio(j).ligacoes_projeto if "outra" in x.entrada))
    aberta = j.ligacoes.abrir(x.id)
    aberta.calc.dois_lados.setChecked(False)
    assert "outra" not in aberta.entrada()
    aberta.calc.dois_lados.setChecked(True)
    assert not aberta.mudada and gd.casos_da_outra(aberta.entrada()) == gd.casos_da_outra(x.entrada)


def test_a_outra_viga_que_sai_do_projeto_nao_leva_a_edicao_do_detalhe(j, qtbot):
    j.ligacoes.abrir_lista().sugerir_bt.click()
    x = lj.copy.deepcopy(next(x for x in edificio(j).ligacoes_projeto if "outra" in x.entrada))
    aberta = j.ligacoes.abrir(x.id)
    calc, y = aberta.calc, lj.copy.deepcopy(x)
    calc.trocar_lado(True)
    t = calc.t_chapa.value() + 6
    calc.t_chapa.setValue(t)
    gd.por_a_outra(y.entrada, {})
    assert j.ligacoes.guardar(y)
    qtbot.waitUntil(lambda: not calc._dois())
    assert calc.t_chapa.value() == t and aberta.entrada()["casos"] == y.entrada["casos"] and "outra" not in aberta.entrada() and not calc.dois_lados.isChecked()
    assert "As vigas do pilar mudaram" in calc.faixa.texto.text()
    assert j.ligacoes.guardar(lj.copy.deepcopy(x))
    qtbot.waitUntil(calc._dois)
    assert calc.t_chapa.value() == t and gd.casos_da_outra(aberta.entrada()) == gd.casos_da_outra(x.entrada) and calc.atualizar_previa()


def test_casos_digitados_mudam_a_origem(j, qtbot):
    lista = j.ligacoes.abrir_lista()
    lista.sugerir_bt.click()
    x = edificio(j).ligacoes_projeto[0]
    aberta = j.ligacoes.abrir(x.id)
    aberta.calc.casos.item(0, 3).setText("-9,9")
    assert aberta.guardar() and j.ligacoes.ligacao(x.id).origem == lgp.DIGITADOS
    # escolhida, volta aos do pórtico
    qtbot.waitUntil(lambda: "digitados" in item_da(lista, x.nome).text(3))
    lista.arvore.clearSelection()
    item_da(lista, x.nome).setSelected(True)
    assert lista.atualizar_esforcos() and j.ligacoes.ligacao(x.id).origem == lgp.DO_PORTICO


def com_projeto(qtbot, g):
    from estructo_ui.janela_principal import JanelaPrincipal
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.definir_projeto(g.projeto)
    return j


def test_no_que_a_calculadora_nao_trata_diz_o_motivo(qtbot):
    g = galpao()
    for q in g.e.pilares:
        for lance in q.lances:
            lance.perfil = 'U 6" × 12,20'
    j = com_projeto(qtbot, g)
    nos = [n for n in nm.nos(edificio(j)) if n.ponto[2] > 3.0][:1]
    [(texto, _f, pode), *_] = j.ligacoes.opcoes_do_no(nos)
    assert not pode and "só tem apoio de perfil I ou H" in texto and "macro" in texto


def test_criar_no_no_as_duas_opostas_diferentes(qtbot):
    """MET.29d: no nó com W 310 de um lado e W 250 do outro o menu oferece uma ligação só, e a calculadora abre com as duas, cada uma com o seu detalhe."""
    j = com_projeto(qtbot, com_opostas(True))
    e = edificio(j)
    nos = [n for n in nm.nos(e) if abs(n.ponto[0] - 6.0) < 0.3 and abs(n.ponto[1]) < 0.3 and 2.0 < n.ponto[2] < 4.5]
    [(texto, criar, pode)] = j.ligacoes.opcoes_do_no(nos)
    assert pode and "e mais 1" in texto
    criar()
    [x] = e.ligacoes_projeto
    calc = next(iter(j.ligacoes.calculadoras.values())).calc
    assert x.dois_detalhes and not calc.mesmo_detalhe and not calc.dois_lados.isEnabled() and not calc.desnivel.isEnabled()
    assert calc.viga.currentText() == "W 310 × 38,7"
    calc._espera.stop()
    calc.resultado = object()                               # como depois de calcular: ver a outra viga não muda a ligação
    calc.trocar_lado(True)
    assert calc.viga.currentText() == "W 250 × 32,7" and not calc._espera.isActive()
    calc.resultado = None
    j.ligacoes.fechar()


@pytest.mark.parametrize("projeto, no", [(lambda: galpao(False), lgp.ALMA), (com_viga_em_viga, lgp.VIGA)])
def test_a_lista_cria_e_leva_ao_3d_a_viga_na_alma_e_a_viga_em_viga(qtbot, projeto, no):
    g = projeto()
    for v in g.e.pavimentos[1].vigas:
        v.cargas = [el.CargaAplicada(valor=5.0)]
    j = com_projeto(qtbot, g)
    e = edificio(j)
    lista = j.ligacoes.abrir_lista()
    lista.sugerir_bt.click()
    qtbot.waitUntil(lambda: lista.vazia.isHidden())
    dele = [x for x in e.ligacoes_projeto if x.no == no]
    assert dele and all(x.origem == lgp.DO_PORTICO for x in dele)
    assert all("mesa" not in item_da(lista, x.nome).text(2) and "na alma" in item_da(lista, x.nome).text(2) for x in dele)
    for x in dele:
        aprovar(j, x)
    qtbot.waitUntil(lista.importar_bt.isEnabled)
    lista.importar_bt.click()
    assert all(il.situacao(e, x, j.ligacoes.chave()).nome == il.NO_3D for x in e.ligacoes_projeto if x.no == no)
    j.ligacoes.fechar()


def test_a_viga_u_so_oferece_os_tipos_que_a_aceitam(qtbot):
    """MET.28h: os outros tipos recusam a viga U, e escolhê-los trocava o perfil dela por um I. A chapa de topo entrou na MET.28m."""
    from test_viga_u_met29i import U8, com_u
    j = com_projeto(qtbot, com_u())
    j.ligacoes.abrir_lista().sugerir_bt.click()
    x = next(q for q in edificio(j).ligacoes_projeto if q.no == lgp.VIGA and q.entrada["viga"]["perfil"] == U8)
    c = j.ligacoes.abrir(x.id).calc
    assert [c.tipo.itemData(i) for i in range(c.tipo.count())] == [lt.TOPO, lt.CHAPA_SIMPLES]
    assert (c.tipo.currentData(), c.viga.currentText()) == (lt.CHAPA_SIMPLES, U8)


def test_projeto_trocado_fecha_as_telas(j, qtbot):
    lista = j.ligacoes.abrir_lista()
    lista.sugerir_bt.click()
    j.ligacoes.abrir(edificio(j).ligacoes_projeto[0].id)
    j.definir_projeto(galpao().projeto)
    assert j.ligacoes.lista is None and not j.ligacoes.calculadoras


def test_sem_portico_a_ligacao_nasce_com_esforcos_de_exemplo(j, qtbot, monkeypatch):
    import estructo.execucao_global as eg

    def falha(*_a, **_k):
        raise ValueError("estrutura hipostática")
    monkeypatch.setattr(eg, "portico_para_consulta", falha)
    lista = j.ligacoes.abrir_lista()
    lista.sugerir_bt.click()
    e = edificio(j)
    assert e.ligacoes_projeto and all(x.origem == lgp.DE_EXEMPLO for x in e.ligacoes_projeto)
    assert not j.ligacoes.importar() and not e.ligacoes_metalicas and lista.aviso.text()


def test_ajustar_as_que_nao_atendem_pela_lista(j, qtbot):
    """MET.29c: a base que não atende engrossa e fica pronta para o 3D; a que já atende não entra na conta."""
    from test_ajustar_ligacao_met29c import detalhe
    lista = j.ligacoes.abrir_lista()
    lista.sugerir_bt.click()
    e = edificio(j)
    for x in list(e.ligacoes_projeto):
        aprovar(j, x)
    base = lj.copy.deepcopy(next(x for x in e.ligacoes_projeto if x.no == lgp.BASE))
    ruim = gd.guardar(detalhe(lt.BASE, -100.0, 0.0, -60.0, 0.0, 90.0, 0.0))
    ruim["pilar"] = base.entrada["pilar"]
    base.entrada, base.origem, base.resultado = ruim, lgp.DIGITADOS, {}
    assert j.ligacoes.guardar(base)
    outras = {x.id: x.entrada for x in e.ligacoes_projeto if x.id != base.id}
    qtbot.waitUntil(lista.botoes["ajustar"].isEnabled)
    lista.arvore.clearSelection()
    lista.botoes["ajustar"].click()
    y = j.ligacoes.ligacao(base.id)
    assert y.resultado["ok"] and y.entrada["furos"]["d"] == 31.8 and il.situacao(e, y, j.ligacoes.chave()).nome == il.PRONTA
    assert {x.id: x.entrada for x in e.ligacoes_projeto if x.id != base.id} == outras
    assert f"{y.nome} atende" in lista.aviso.text() and 'chumbadores de 1" ASTM A36 para 1 1/4" ASTM A36' in lista.aviso.text()
    j.desfazer_modelo()
    assert j.ligacoes.ligacao(base.id).entrada == ruim


def test_ajustar_na_calculadora_ligada_guarda_no_projeto(j, qtbot):
    from test_ajustar_ligacao_met29c import detalhe
    lista = j.ligacoes.abrir_lista()
    lista.sugerir_bt.click()
    e = edificio(j)
    x = lj.copy.deepcopy(next(x for x in e.ligacoes_projeto if x.no == lgp.BASE))
    ruim = gd.guardar(detalhe(lt.BASE, -100.0, 0.0, -60.0, 0.0, 90.0, 0.0))
    x.entrada, x.origem = {**ruim, "pilar": x.entrada["pilar"]}, lgp.DIGITADOS
    assert j.ligacoes.guardar(x)
    aberta = j.ligacoes.abrir(x.id)
    assert aberta.calc.ajustar()
    y = j.ligacoes.ligacao(x.id)
    assert y.resultado["ok"] and y.entrada == aberta.entrada() and y.entrada["furos"]["d"] == 31.8 and not aberta.mudada
    assert aberta.importar_bt.isEnabled(), aberta.calc.faixa.texto.text()
    aberta.calc.close()
