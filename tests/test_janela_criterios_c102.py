"""C.10.2: aba Critérios no ribbon e janela de critérios com uma seção por tipo de elemento.

Oráculo: o catálogo do domínio (estructo.criterios, C.10.1/C.10.1b) e a ordem de abas aprovada pelo
Eng. Rodrigo em 05/11/2026 (PLANEJAMENTO 3), escritos à mão aqui.
"""
import pytest

from estructo import criterios as cr
from estructo.modelo import Criterio, Edificio, Obra, Pavimento, Projeto
from estructo_ui.janelas.criterios import COL_CODIGO, COLUNAS_LISTA, NENHUM_CRITERIO, JanelaCriterios
from estructo_ui.ribbon import COMANDO_CRITERIOS, COMANDO_CRITERIOS_POR_TIPO

# esperado por tipo, escrito à mão a partir das decisões C.10.1/C.10.1b
CODIGOS_POR_TIPO = {
    "Gerais": ["CR1", "CR2", "CR3"], "Estabilidade global": ["CR7"], "Vigas": ["CR5", "CR9"],
    "Pilares": ["CR4"], "Lajes": ["CR6", "CR8"], "Fundações": [], "Reservatórios": [], "Muros de arrimo": [],
}


def _projeto(*criterios):
    e = Edificio("Torre A", pavimentos=[Pavimento("Tipo", 0.0, 3.0)])
    return Projeto(obra=Obra("X", autores=["Eng. Rodrigo"]), edificios=[e], criterios=list(criterios))


def _janela(qtbot, projeto, **kw):
    j = JanelaCriterios(projeto, **kw)
    qtbot.addWidget(j)
    j.show()
    return j


def _codigos_na_tabela(j):
    return [j.lista.item(r, COL_CODIGO).text() for r in range(j.lista.rowCount())]


@pytest.fixture
def principal(qtbot):
    from estructo_ui.janela_principal import JanelaPrincipal
    jp = JanelaPrincipal()
    qtbot.addWidget(jp)
    return jp


# --- ribbon ---------------------------------------------------------------------------

def test_aba_criterios_logo_depois_de_projeto(principal):
    nomes = principal.ribbon.nomes_das_abas()
    assert nomes[:3] == ["Projeto", "Critérios", "Modelagem"]
    assert "Reservatórios" not in nomes and "Muros de arrimo" not in nomes   # C.11
    # a janela continua abrindo em Modelagem (Conceito A)
    assert principal.ribbon.tabText(principal.ribbon.currentIndex()) == "Modelagem"


def test_aba_criterios_tem_um_comando_por_tipo_no_registro(principal):
    assert list(COMANDO_CRITERIOS_POR_TIPO) == list(cr.TIPOS_ELEMENTO_CRITERIO)
    for id_ in (COMANDO_CRITERIOS, *COMANDO_CRITERIOS_POR_TIPO.values()):
        comando = principal.registro.obter(id_)
        assert comando.aba == "Critérios"
        assert id_ in principal.ribbon.botoes


def test_comando_da_aba_abre_janela_e_aplica_com_desfazer(principal, monkeypatch):
    projeto = _projeto()
    principal.definir_projeto(projeto)
    vistos = []

    def aceitar(self):
        vistos.append(self.tipo_atual())
        self.adicionar()   # sobrescrita do critério selecionado (CR1 γc)
        return 1

    monkeypatch.setattr(JanelaCriterios, "exec", aceitar)
    principal.ribbon.setCurrentIndex(principal.ribbon.nomes_das_abas().index("Critérios"))
    principal.ribbon.botoes[COMANDO_CRITERIOS].click()
    assert vistos == ["Gerais"]
    assert [(c.chave, c.valor) for c in projeto.criterios] == [("gama_c", 1.4)]
    principal.pilha_desfazer.undo()
    assert projeto.criterios == []


def test_comando_por_tipo_abre_na_secao_do_tipo(principal, monkeypatch):
    projeto = _projeto()
    principal.definir_projeto(projeto)
    vistos = []

    def aceitar(self):
        vistos.append((self.tipo_atual(), _codigos_na_tabela(self), self.chave_atual()))
        self.adicionar()
        return 1

    monkeypatch.setattr(JanelaCriterios, "exec", aceitar)
    principal.ribbon.botoes[COMANDO_CRITERIOS_POR_TIPO["Vigas"]].click()
    assert vistos == [("Vigas", ["CR5", "CR9"], "inercia_vigas")]
    assert [c.chave for c in projeto.criterios] == ["inercia_vigas"]
    principal.pilha_desfazer.undo()
    assert projeto.criterios == []


def test_comando_sem_projeto_avisa(principal):
    principal.registro.executar(COMANDO_CRITERIOS_POR_TIPO["Lajes"])
    assert "Crie ou abra um projeto" in principal.statusBar().currentMessage()


# --- janela por tipo --------------------------------------------------------------------

def test_lista_lateral_tem_os_tipos_na_ordem(qtbot):
    j = _janela(qtbot, _projeto())
    tipos = [j.tipos.item(r).text().split("\n")[0] for r in range(j.tipos.count())]
    assert tipos == list(cr.TIPOS_ELEMENTO_CRITERIO)
    assert j.tipo_atual() == "Gerais" and j.chave_atual() == "gama_c"


def test_cada_secao_tem_os_criterios_do_seu_tipo(qtbot):
    j = _janela(qtbot, _projeto())
    for tipo, codigos in CODIGOS_POR_TIPO.items():
        j.mostrar_tipo(tipo)
        assert _codigos_na_tabela(j) == codigos, tipo
        if codigos:
            assert j.paginas_secao.currentWidget() is j.lista
            assert j.titulo_secao.text().startswith(tipo)


def test_coluna_codigo_e_a_primeira(qtbot):
    j = _janela(qtbot, _projeto())
    assert COLUNAS_LISTA[0] == "Código" and COL_CODIGO == 0
    assert j.lista.horizontalHeaderItem(0).text() == "Código"
    assert list(COLUNAS_LISTA[1:]) == ["Critério", "Valor efetivo", "Padrão", "Faixa", "Unidade",
                                       "Item (NBR 6118)", "Sobrescritas", "De onde vem"]
    j.mostrar_tipo("Lajes")
    assert [j.lista.item(r, 1).text() for r in range(2)] == [
        "Redução de rigidez: lajes", "Flecha limite em lajes: vão / n (aceitabilidade visual)"]
    # o código não entra no texto de origem (C.10)
    assert "CR" not in j.lista.item(1, COLUNAS_LISTA.index("De onde vem")).text()


@pytest.mark.parametrize("tipo", ["Fundações", "Reservatórios", "Muros de arrimo"])
def test_tipo_sem_criterio_mostra_texto(qtbot, tipo):
    j = _janela(qtbot, _projeto(), tipo=tipo)
    assert j.tipo_atual() == tipo
    assert j.paginas_secao.currentWidget() is j.vazio
    assert NENHUM_CRITERIO in j.texto_vazio.text() and NENHUM_CRITERIO in j.titulo_secao.text()
    r = cr.TIPOS_ELEMENTO_CRITERIO.index(tipo)
    assert j.tipos.item(r).text() == f"{tipo}\n{NENHUM_CRITERIO}"
    # sem critério selecionado: não há onde sobrescrever
    assert j.chave_atual() is None
    assert not j.botao_adicionar.isEnabled() and j.pilha.currentWidget() is j.sem_selecao
    j.adicionar()
    assert j.criterios() == []


def test_abrir_ja_num_tipo_ou_num_codigo(qtbot):
    j = _janela(qtbot, _projeto(), tipo="Lajes")
    assert (j.tipo_atual(), _codigos_na_tabela(j), j.chave_atual()) == ("Lajes", ["CR6", "CR8"], "inercia_lajes")
    j2 = _janela(qtbot, _projeto(), codigo="CR9")
    assert (j2.tipo_atual(), j2.chave_atual()) == ("Vigas", "flecha_denominador_vigas")
    assert j2.grupo_sobrescritas.title().startswith("Sobrescritas de CR9 ")
    with pytest.raises(ValueError):
        JanelaCriterios(_projeto(), tipo="Escadas")


def test_lista_lateral_conta_sobrescritas_por_tipo(qtbot):
    j = _janela(qtbot, _projeto(Criterio("flecha_denominador_vigas", 300.0, "escritório")))
    vigas = j.tipos.item(cr.TIPOS_ELEMENTO_CRITERIO.index("Vigas")).text()
    assert vigas == "Vigas\n2 critérios · 1 sobrescrita"
    assert j.tipos.item(cr.TIPOS_ELEMENTO_CRITERIO.index("Pilares")).text() == "Pilares\n1 critério"


def test_campo_invalido_em_secao_escondida_aparece_na_lista(qtbot):
    j = _janela(qtbot, _projeto())
    j.mostrar_tipo("Vigas")
    j.adicionar()
    m = j.tabelas["inercia_vigas"].modelo
    m.setData(m.index(0, 2), "3")    # fora da faixa 0,1 a 1,0
    j.mostrar_tipo("Gerais")
    texto = j.tipos.item(cr.TIPOS_ELEMENTO_CRITERIO.index("Vigas")).text()
    assert texto.endswith("· campo inválido")
    assert not j.barra.botao_aplicar.isEnabled()


def test_pesquisa_por_codigo_e_por_nome(qtbot):
    j = _janela(qtbot, _projeto())
    j.pesquisa.setText("cr8")
    assert (j.tipo_atual(), _codigos_na_tabela(j)) == ("Lajes", ["CR8"])
    assert j.chave_atual() == "flecha_denominador"
    j.pesquisa.setText("flecha")      # está em Vigas e Lajes; continua em Lajes
    assert (j.tipo_atual(), _codigos_na_tabela(j)) == ("Lajes", ["CR8"])
    assert j.tipos.item(cr.TIPOS_ELEMENTO_CRITERIO.index("Vigas")).text() == "Vigas\n1 de 2 encontrados"
    assert j.tipos.item(cr.TIPOS_ELEMENTO_CRITERIO.index("Gerais")).text() == "Gerais\nnada encontrado"
    j.mostrar_tipo("Gerais")
    assert j.paginas_secao.currentWidget() is j.vazio and "flecha" in j.texto_vazio.text()
    assert j.chave_atual() is None
    j.pesquisa.setText("REDUCAO DE RIGIDEZ")   # sem acento e sem caixa também acha
    assert j.tipo_atual() == "Vigas"   # primeiro tipo com resultado na ordem de TIPOS_ELEMENTO_CRITERIO
    assert _codigos_na_tabela(j) == ["CR5"]
    j.pesquisa.clear()
    assert _codigos_na_tabela(j) == ["CR5", "CR9"]
    assert j.tipos.item(0).text() == "Gerais\n3 critérios"


def test_sobrescrita_em_outra_secao_preservada_ao_trocar_de_tipo(qtbot):
    j = _janela(qtbot, _projeto(), tipo="Vigas")
    j.adicionar()
    m = j.tabelas["inercia_vigas"].modelo
    m.setData(m.index(0, 2), "0,5")
    j.mostrar_tipo("Lajes")
    j.mostrar_tipo("Vigas")
    assert [(c.chave, c.valor) for c in j.criterios()] == [("inercia_vigas", 0.5)]
    assert j.lista.item(0, COLUNAS_LISTA.index("Valor efetivo")).text() == "0,500"
    assert "análise global (esforços)" in j.invalidados.text()
    assert j.barra.botao_aplicar.isEnabled()


# --- Dados do edifício ------------------------------------------------------------------

def test_resumo_do_edificio_abre_criterios_no_tipo(principal, monkeypatch):
    from estructo_ui.janelas.edificio import JanelaEdificio
    projeto = _projeto()
    principal.definir_projeto(projeto)
    vistos = []

    def criterios_exec(self):
        vistos.append(self.tipo_atual())
        return 0

    def edificio_exec(self):
        r = cr.TIPOS_ELEMENTO_CRITERIO.index("Lajes")
        self.resumo_criterios.cellActivated.emit(r, 0)        # duplo clique / Enter na linha
        self.resumo_criterios.selectRow(cr.TIPOS_ELEMENTO_CRITERIO.index("Pilares"))
        self.botao_criterios.click()                          # botão abre o tipo selecionado
        self.resumo_criterios.clearSelection()
        self.botao_criterios.click()                          # sem seleção: abre em Gerais
        return 0

    monkeypatch.setattr(JanelaCriterios, "exec", criterios_exec)
    monkeypatch.setattr(JanelaEdificio, "exec", edificio_exec)
    principal.editar_edificio()
    assert vistos == ["Lajes", "Pilares", "Gerais"]
    assert projeto.criterios == []
