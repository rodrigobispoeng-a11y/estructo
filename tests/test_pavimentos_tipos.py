"""Pedidos do Eng. Rodrigo de 09/11/2026 sobre os pavimentos (Dados do edifício). Regras de dados, sem cálculo.

Oráculo: o próprio pedido, caso a caso, escrito à mão abaixo.
- O nome acompanha o tipo ("Ático", "Térreo"), com a sequência crescente 0, 1, 2... de baixo para cima.
- Subsolo sempre entre a fundação e o térreo; mezanino sempre acima do térreo; ático sempre o último
  (acima dele só barrilete, casa de máquinas, reservatório e cobertura: hipótese registrada).
"""
import pytest

from estructo.modelo import (
    ERRO, Edificio, Obra, Pavimento, Projeto, nome_automatico, nomes_automaticos, numeros_dos_pavimentos,
    problemas_ordem_pavimentos, siglas_das_ocorrencias, validar,
)
from estructo_ui.janelas.edificio import JanelaEdificio


def test_numeros_em_sequencia_crescente_contando_repeticoes():
    # (cota, repetições) fora de ordem: Fundação -1, Térreo 0, Tipo 3 (×4), Ático 15
    assert numeros_dos_pavimentos([(3.0, 4), (-1.0, 1), (15.0, 1), (0.0, 1)]) == [2, 0, 6, 1]


def test_nomes_seguem_o_tipo_e_a_sequencia():
    entrada = [("Fundação", "Fundação", -1.0, 1), ("Pavimento 2", "Tipo", 0.0, 1), ("Pavimento 3", "Tipo", 3.2, 1),
               ("Pavimento 4", "Tipo", 6.2, 4), ("Pavimento 9", "Ático", 18.2, 1)]
    assert nomes_automaticos(entrada) == ["Fundação", "Pavimento 1", "Pavimento 2", "Tipo", "Ático"]
    # dois subsolos numerados de baixo para cima; nome digitado não muda
    entrada = [("Pavimento 1", "Subsolo", -6.0, 1), ("x", "Subsolo", -3.0, 1), ("Lazer", "Tipo", 3.0, 1),
               ("", "Subsolo", -4.5, 1)]
    assert nomes_automaticos(entrada) == ["Subsolo 1", "x", "Lazer", "Subsolo 2"]
    assert nome_automatico("Pavimento 12") and nome_automatico("Ático") and nome_automatico("Subsolo 2")
    assert not nome_automatico("Lazer") and not nome_automatico("Pavimento A")


def _edificio(*pavs) -> Edificio:
    return Edificio("E", "Residencial", pavimentos=[Pavimento(n, c, h, t) for n, c, h, t in pavs])


@pytest.mark.parametrize("pavs, mensagens", [
    # subsolo acima do térreo
    ((("F", -4.0, 1.0, "Fundação"), ("T", -3.0, 3.0, "Térreo"), ("S", 0.0, 3.0, "Subsolo")), ["o subsolo"]),
    # subsolo entre fundação e térreo: certo
    ((("F", -4.0, 1.0, "Fundação"), ("S", -3.0, 3.0, "Subsolo"), ("T", 0.0, 3.0, "Térreo")), []),
    # mezanino abaixo do térreo
    ((("F", -4.0, 1.0, "Fundação"), ("M", -3.0, 3.0, "Mezanino"), ("T", 0.0, 3.0, "Térreo")), ["o mezanino"]),
    # ático abaixo de um tipo
    ((("F", -1.0, 1.0, "Fundação"), ("T", 0.0, 3.0, "Térreo"), ("A", 3.0, 3.0, "Ático"), ("P", 6.0, 3.0, "Tipo")),
     ["o ático"]),
    # ático com barrilete, reservatório e cobertura acima: certo
    ((("F", -1.0, 1.0, "Fundação"), ("T", 0.0, 3.0, "Térreo"), ("A", 3.0, 3.0, "Ático"),
      ("B", 6.0, 2.0, "Barrilete"), ("R", 8.0, 2.0, "Reservatório"), ("C", 10.0, 1.0, "Cobertura")), []),
])
def test_ordem_dos_tipos(pavs, mensagens):
    e = _edificio(*pavs)
    achados = [m for _k, m in problemas_ordem_pavimentos(e)]
    assert len(achados) == len(mensagens)
    for achado, trecho in zip(achados, mensagens):
        assert trecho in achado
    erros = [p.mensagem for p in validar(Projeto(obra=Obra("O", autores=["A"]), edificios=[e])) if p.severidade == ERRO]
    assert all(any(a in m for m in erros) for a in achados)


def test_janela_renomeia_pelo_tipo_e_mantem_a_sequencia(qtbot):
    e = _edificio(("Fundação", -1.0, 1.0, "Fundação"), ("Pavimento 2", 0.0, 3.2, "Tipo"),
                  ("Pavimento 3", 3.2, 3.0, "Tipo"), ("Pavimento 4", 6.2, 3.0, "Tipo"))
    j = JanelaEdificio(e, projeto=Projeto(obra=Obra("O", autores=["A"])))
    qtbot.addWidget(j)
    modelo = j.tabela.modelo
    k_tipo = next(i for i, c in enumerate(modelo.colunas) if c.chave == "tipo")
    modelo.setData(modelo.index(0, k_tipo), "Ático")              # linha de cima (cota 6,2) vira ático
    assert [l["nome"] for l in modelo.linhas] == ["Ático", "Pavimento 2", "Pavimento 1", "Fundação"]
    modelo.setData(modelo.index(2, k_tipo), "Térreo")
    assert [l["nome"] for l in modelo.linhas] == ["Ático", "Pavimento 2", "Térreo", "Fundação"]
    j.tabela.clearSelection()
    j.adicionar_pavimento()                                         # sem linha escolhida: no topo, na sequência
    assert [l["nome"] for l in modelo.linhas][0] == "Pavimento 4"


def test_adicionar_acima_e_abaixo_da_linha_escolhida(qtbot):
    """Pedido do Eng. Rodrigo (21/11/2026): o pavimento novo (pé-direito 3,00) entra logo acima ou logo abaixo da
    linha escolhida, que fica na cota dela. Tabela de cima para baixo: P4 6,2 (3,0), P3 3,2 (3,0), P2 0,0 (3,2),
    Fundação −1,0 (1,0). Escolhido o P2 (linha 2):
    - acima: novo na linha 2 com cota 0,0 + 3,2 = 3,2; P3 sobe para 3,2 + 3,0 = 6,2 e P4 para 9,2; P2 e Fundação ficam;
    - abaixo: novo na linha 3 com cota 0,0 − 3,0 = −3,0; a Fundação desce para −3,0 − 1,0 = −4,0; P2, P3, P4 ficam."""
    def janela():
        e = _edificio(("Fundação", -1.0, 1.0, "Fundação"), ("P2", 0.0, 3.2, "Tipo"),
                      ("P3", 3.2, 3.0, "Tipo"), ("P4", 6.2, 3.0, "Tipo"))
        j = JanelaEdificio(e, projeto=Projeto(obra=Obra("O", autores=["A"])))
        qtbot.addWidget(j)
        return j
    j = janela()
    j.tabela.selectRow(2)
    j.botao_adicionar.click()
    assert [l["cota"] for l in j.tabela.modelo.linhas] == pytest.approx([9.2, 6.2, 3.2, 0.0, -1.0])
    assert j.tabela.modelo.linhas[2]["altura"] == pytest.approx(3.0)
    assert j.tabela.currentIndex().row() == 2
    j = janela()
    j.tabela.selectRow(2)
    j.botao_adicionar_abaixo.click()
    assert [l["cota"] for l in j.tabela.modelo.linhas] == pytest.approx([6.2, 3.2, 0.0, -3.0, -4.0])
    assert j.tabela.modelo.linhas[3]["altura"] == pytest.approx(3.0)
    assert j.tabela.modelo.linhas[4]["tipo"] == "Fundação"


def test_aba_modelo_explica_os_modelos_e_caixas_menores(qtbot):
    from PySide6.QtWidgets import QLabel
    j = JanelaEdificio(_edificio(("Fundação", -1.0, 1.0, "Fundação")), projeto=Projeto(obra=Obra("O", autores=["A"])))
    qtbot.addWidget(j)
    for chave in ("IV", "VI"):
        texto = j.findChild(QLabel, f"explicacaoModelo{chave}").text()
        assert f"Modelo {chave}" in texto and "pórtico espacial" in texto
    assert j.tabela_corpos.maximumHeight() <= 130 and j.tabela_juntas.maximumHeight() <= 130


def test_siglas_de_tres_letras_pelo_padrao_de_nomenclatura():
    """Tabela de localização do padrão de nomenclatura (07/11/2026): 2SS abaixo de 1SS, TER, MEZ, 01P em
    diante a partir do térreo (o mezanino não conta), ATC, BAR, CXA, COB. FUN, GAR e CMQ: hipótese."""
    tipos = ["Fundação", "Subsolo", "Subsolo", "Garagem", "Térreo", "Mezanino", "Tipo", "Tipo", "Ático",
             "Barrilete", "Casa de Máquinas", "Reservatório", "Cobertura"]
    assert siglas_das_ocorrencias(tipos) == ["FUN", "2SS", "1SS", "GAR", "TER", "MEZ", "01P", "02P", "ATC",
                                             "BAR", "CMQ", "CXA", "COB"]
    assert siglas_das_ocorrencias(["Fundação", "Tipo", "Tipo"]) == ["FUN", "01P", "02P"]   # sem térreo
    assert all(len(x) == 3 for x in siglas_das_ocorrencias(tipos))


def test_corte_mostra_a_sigla_no_vao_central():
    from estructo_ui.corte_esquematico import geometria
    e = _edificio(("Fundação", -1.0, 1.0, "Fundação"), ("Térreo", 0.0, 3.0, "Térreo"),
                  ("Pavimento 2", 3.0, 3.0, "Tipo"), ("Ático", 6.0, 3.0, "Ático"))
    g = geometria(e, 330, 600, None)
    assert [(a.sigla, a.numero) for a in g.andares] == [("FUN", 0), ("TER", 1), ("01P", 2), ("ATC", 3)]


def test_fck_da_planta_por_lista_de_classes(qtbot):
    """Pedido de 09/11/2026: fck diferenciado escolhido numa lista (classes C20 a C90, NBR 8953)."""
    from estructo_ui.janelas.edificio import FCK_DO_EDIFICIO, OPCOES_FCK_PLANTA
    e = _edificio(("Fundação", -1.0, 1.0, "Fundação"), ("Térreo", 0.0, 3.0, "Térreo"))
    e.pavimentos[1].fck_pilares = 40.0
    j = JanelaEdificio(e, projeto=Projeto(obra=Obra("O", autores=["A"])))
    qtbot.addWidget(j)
    modelo = j.tabela.modelo
    assert OPCOES_FCK_PLANTA[0] == FCK_DO_EDIFICIO and "C25" in OPCOES_FCK_PLANTA and "C90" in OPCOES_FCK_PLANTA
    assert [c.opcoes for c in modelo.colunas if c.chave in ("fck", "fck_pilares")] == [OPCOES_FCK_PLANTA] * 2
    terreo = next(r for r, l in enumerate(modelo.linhas) if l["tipo"] == "Térreo")
    assert (modelo.linhas[terreo]["fck"], modelo.linhas[terreo]["fck_pilares"]) == (FCK_DO_EDIFICIO, "C40")
    k = next(i for i, c in enumerate(modelo.colunas) if c.chave == "fck")
    modelo.setData(modelo.index(terreo, k), "C35")
    novo = next(p for p in j.edificio().pavimentos if p.tipo == "Térreo")
    assert (novo.fck, novo.fck_pilares) == (35.0, 40.0)
    j.adicionar_pavimento()
    assert modelo.linhas[0]["fck"] == FCK_DO_EDIFICIO


def test_fundacao_nao_definida_e_o_padrao():
    from estructo.modelo import FUNDACAO_NAO_DEFINIDA, TIPOS_FUNDACAO
    assert Edificio("E").fundacao == FUNDACAO_NAO_DEFINIDA == "Não definido"
    assert set(TIPOS_FUNDACAO) == {"Não definido", "Blocos sobre estacas", "Sapatas", "Radier"}


def test_dados_da_obra_na_janela_do_edificio(qtbot):
    """Pedido do Eng. Rodrigo (21/11/2026): obra, cliente, autores e local do «Novo projeto» também nos Dados do
    edifício. Sem mudança, nada a aplicar; mudando, a obra nova (autores separados por ;, UF em maiúsculas) entra pela
    configuração do projeto e volta no desfazer."""
    from estructo_ui.janelas.edificio import AlterarObra
    projeto = Projeto(obra=Obra("Residencial A", cliente="C", autores=["Eng. Rodrigo"], cidade="Cuiabá", uf="MT"))
    j = JanelaEdificio(_edificio(("Fundação", -1.0, 1.0, "Fundação")), projeto=projeto)
    qtbot.addWidget(j)
    assert j.campos_obra["nome"].text() == "Residencial A" and j.campos_obra["autores"].text() == "Eng. Rodrigo"
    assert j.obra() is None
    j.campos_obra["nome"].setText("Residencial B")
    j.campos_obra["autores"].setText("Eng. Rodrigo; Eng. Fulano")
    j.campos_obra["uf"].setText("mt")
    nova = j.obra()
    assert (nova.nome, nova.autores, nova.uf, nova.cidade) == ("Residencial B", ["Eng. Rodrigo", "Eng. Fulano"], "MT",
                                                               "Cuiabá")
    comando = AlterarObra(projeto, nova)
    comando.redo()
    assert projeto.obra.nome == "Residencial B"
    comando.undo()
    assert projeto.obra.nome == "Residencial A" and projeto.obra.autores == ["Eng. Rodrigo"]
