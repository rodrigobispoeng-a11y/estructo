"""MET.29: as telas das ligações do projeto: a lista de grupos, a calculadora ligada ao nó e o botão «Importar ligações»."""
from __future__ import annotations

import pytest
from test_ligacoes_do_projeto_met29 import carregar, entrada, galpao

from estructo.aco import ligacao_guardada as gd
from estructo.aco import ligacao_tipos as lt
from estructo.aplicacoes import importar_ligacoes as il
from estructo.aplicacoes import ligacoes_do_projeto as lj
from estructo.modelo import comandos as cm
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
    return SimpleNamespace(ok=True, maximos=lambda: {"Chapas": v})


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


def test_no_que_a_calculadora_nao_trata_diz_o_motivo(qtbot):
    from estructo_ui.janela_principal import JanelaPrincipal
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.definir_projeto(galpao(girado=False).projeto)
    e = edificio(j)
    nos = [n for n in nm.nos(e) if n.ponto[2] > 3.0][:1]
    [(texto, _f, pode), *_] = j.ligacoes.opcoes_do_no(nos)
    assert not pode and "chega à alma do pilar" in texto and "macro" in texto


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
