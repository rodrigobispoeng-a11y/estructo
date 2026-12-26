"""D.2O.3: janela de critérios de distribuição de pranchas (DOC-05). Sem distribuição (G11A).

Oráculo: docs/interface/PEDIDOS-07-11-2026.md, linha DOC-05: tamanho da folha e do selo, margem esquerda e
demais margens, espaçamento horizontal e vertical; caderno (folha menor, permitir redução de escala);
ordenação mantendo a sequência numérica ou otimizando a área útil; relação do aço (tipo, número inicial,
indicação do comprimento total), relação por elemento e por prancha; resumo do aço (apresentação,
acréscimo no peso, só resumo, comprimento unitário); curvatura das armaduras; acréscimo no peso do aço
de protensão. Acréscimo de 08/11/2026 (Eng. Rodrigo, D-14): largura do campo "Peças detalhadas" do carimbo.
Selo e campo têm padrão provisório decidido pelo Eng. Rodrigo (D-14); margens e espaçamentos seguem como hipótese.
"""
from dataclasses import fields, replace

import pytest

from estructo.modelo import ERRO, Obra, Projeto, validar
from estructo.modelo.arquivo_provisorio import ArquivoInvalido, de_dicionario, para_dicionario
from estructo.modelo.pranchas import ORDENACOES, CriteriosPranchas, validar_criterios_pranchas
from estructo_ui.janela_principal import JanelaPrincipal
from estructo_ui.janelas.criterios_pranchas import GRUPOS, JanelaCriteriosPranchas

PEDIDOS = {"formato", "largura_selo", "altura_selo", "margem_esquerda", "margem_demais", "espacamento_horizontal",
           "espacamento_vertical", "caderno", "formato_caderno", "permitir_reducao_escala", "ordenacao",
           "tipo_relacao", "numero_inicial", "indicar_comprimento_total", "relacao_por_elemento",
           "relacao_por_prancha", "apresentacao_resumo", "acrescimo_peso", "so_resumo", "comprimento_unitario",
           "representar_curvatura", "acrescimo_peso_protensao", "largura_campo_pecas",
           # carimbo por campos (P.7b, D-263)
           "altura_texto_carimbo", "altura_titulo_carimbo", "disciplina_codigo", "modelo_codigo",
           # áreas reservadas da folha (pedido de 14/11/2026)
           "reservar_notas", "largura_notas", "reservar_corte", "largura_corte", "altura_corte",
           "texto_minimo_corte",  # pedido de 27/11/2026 12h50: menor texto impresso do corte
           "nota_corte", "regularizacao_contrapiso", "regularizacao_lajes",  # EO.1 OBRA-3 R02 (08/12): nota do corte
           "ampliacao_chamada",   # pedido de 04/12/2026: escala da chamada de detalhe (1:50 → 1:25)
           "linha_regiao_chamada",   # pedido de 04/12/2026 19h38: retângulo da região tracejado, configurável
           "escala_corte",  # 04/12/2026 18h22: corte na folha em 1:250 (~60 %); 08/12/2026: 1:200 (cartão)
           "nomes_no_andar_corte",  # 08/12/2026 (EO.1 002): nome do pavimento dentro do andar, como a entrega
           "reservar_detalhes_tipicos", "altura_detalhes_tipicos", "tabela_aco_no_canto_armaduras", "titulos_corte_sapatas",
           "reservar_corte_armaduras", "altura_detalhes_tipicos_armaduras", "notas_dos_detalhes", "camada_ferro", "afastamento_moldura",
           "cor_ferro", "cor_hachura_pilar",
           # pedido de 15/11/2026: distribuição em linhas e notas só num trecho acima do carimbo nas armaduras
           "altura_notas_armaduras", "distribuir_em_linhas",
           "camada_estribos_gabarito", "cor_estribos_gabarito", "cor_estribos_gabarito_pdf", "linha_estribos_gabarito",
           # pedido de 15/11/2026 01h36: hachura do pilar mais clara (PDF e tela), por baixo do contorno
           "cor_hachura_pilar_pdf",
           # pedido de 15/11/2026 01h38: camadas e cores do DXF no padrão do escritório (referência 004)
           "camadas_do_escritorio", "camada_textos", "cor_textos", "camada_arranques", "cor_arranques",
           "camada_barras_cortadas", "cor_barras_cortadas", "camada_indicacao", "cor_indicacao",
           "camada_hachura_pilar", "camada_titulos", "cor_titulos",
           # P.7m5: carimbo do escritório (referências 004 e 006)
           "modelo_carimbo", "escritorio_nome", "escritorio_endereco", "escritorio_contato", "desenhista",
           "observacoes_armacao", "observacoes_pilares", "observacoes_vigas", "camada_faixa", "cor_faixa", "cor_faixa_pdf",
           # P.7p: emissão (nuvem de revisão e pasta por emissão)
           "nuvem_revisao", "camada_nuvem", "cor_nuvem", "pasta_por_emissao",
           # pedido de 22/11/2026 10h44 Cuiabá: blocos de EPS da treliçada em cinza claro (BLOCOEPS, cor 9)
           "camada_enchimentos", "cor_enchimentos", "cor_enchimentos_pdf",
           "cor_enchimentos_planta_pdf", "cor_arquitetura_planta_pdf",  # 09/12/2026 (OBRA-3 R02, folha 012)
           "cor_protendida_planta_pdf", "cor_listras_protendida_planta_pdf", "transparencia_protendida_planta_pdf",
           "cor_pilar_morre_planta_pdf", "cor_corte_rebatido_planta_pdf",  # 10/12/2026 (OBRA-3 R02, folha 023)
           "cor_desnivel_planta_pdf", "transparencia_desnivel_planta_pdf",  # 11/12/2026 (D-1744)
           # pedido de 25/11/2026: tarja «Projeto não liberado para execução» até a fase «Liberado para obra»
           "tarja_nao_liberado", "camada_nao_liberado",
           # EO.3 (07/12/2026): planta de fôrmas no nível da entrega do escritório
           "titulo_planta_formas", "cotas_internas_formas", "tipicos_formas", "ambientes_formas",
           "arquitetura_formas",  # GD.1 (11/12/2026)
           "formato_cresce_planta"}   # 10/12/2026 (D-1493)
# pedido de 25/11/2026: nomenclatura das folhas, numa janela própria (Documentação › Folhas)
NOMENCLATURA = {"nomes_folhas", "formatos_folhas", "arranjo_metalicas"}
# OBRA-3 R02 (10/12/2026): folha de vigas no menor formato que couber
PEDIDOS |= {"menor_formato_vigas", "formato_minimo_vigas", "menor_formato_lajes", "formato_minimo_lajes"}
# G.10 (26/11/2026): o estilo das perspectivas, também numa janela própria (Documentação › Folhas)
PERSPECTIVAS = {"estilo_perspectiva"}
# 07/12/2026: agente e obra da nomenclatura do escritório no código da folha (grupo do carimbo)
CODIGO = {"agente_codigo", "obra_codigo", "formato_data"}   # formato_data: EO.5 (D-1350)
# EO.2 (revisão de 07/12/2026 22h54 UTC): camada, cor e espessura da seção cortada e da vista do corte do edifício
CORTES = {"camada_corte_secao", "cor_corte_secao", "espessura_corte_secao", "camada_corte_vista", "cor_corte_vista",
          "espessura_corte_vista"}
# EO.3: os detalhes típicos escolhidos em cada pavimento (lembrados pela geração, sem campo na janela)
LEMBRADOS = {"tipicos_por_pavimento", "tipicos_vigas_protendidas", "notas_vigas_protendidas",
             "altura_pe_vigas_protendidas",   # + 09/12/2026: pé da folha das protendidas
             "tipicos_tabela_cargas"}         # + 13/12/2026: observações da tabela geral de cargas


def test_todos_os_itens_do_doc05():
    assert {f.name for f in fields(CriteriosPranchas)} == PEDIDOS | CODIGO | CORTES | NOMENCLATURA | PERSPECTIVAS | LEMBRADOS
    assert {c for _, chaves in GRUPOS for c in chaves} == PEDIDOS | CODIGO | CORTES      # cada um tem campo na janela
    assert ORDENACOES == ("Manter a sequência numérica", "Otimizar a área útil")


def test_padroes_decididos():
    # oráculo: critérios de plotagem do TQS do escritório enviados pelo Eng. Rodrigo em 08/11/2026 (D-14):
    # carimbo 12,00 × 18,00 cm (altura × largura), campo "Peças detalhadas" 16,00 cm; perdas 7,5 % (D-06)
    c = CriteriosPranchas()
    assert (c.altura_selo, c.largura_selo, c.largura_campo_pecas) == (120.0, 180.0, 160.0)
    assert c.acrescimo_peso == 7.5


def test_validacao():
    c = CriteriosPranchas()
    assert validar_criterios_pranchas(c) == []
    assert [k for k, _ in validar_criterios_pranchas(replace(c, margem_esquerda=-1.0))] == ["margem_esquerda"]
    assert [k for k, _ in validar_criterios_pranchas(replace(c, numero_inicial=0))] == ["numero_inicial"]
    assert [k for k, _ in validar_criterios_pranchas(replace(c, largura_campo_pecas=200.0))] == ["largura_campo_pecas"]
    assert [k for k, _ in validar_criterios_pranchas(replace(c, caderno="sim"))] == ["caderno"]
    # caderno precisa de folha menor: A1 com caderno A1 não serve, A1 com caderno A3 serve
    assert [k for k, _ in validar_criterios_pranchas(replace(c, caderno=True, formato_caderno="A1"))] == ["formato_caderno"]
    assert validar_criterios_pranchas(replace(c, caderno=True, formato_caderno="A3")) == []
    p = Projeto(obra=Obra("X", autores=["A"]), criterios_pranchas=replace(c, ordenacao="Aleatória"))
    assert any(x.severidade == ERRO and x.caminho == "criterios_pranchas.ordenacao" for x in validar(p))


def test_arquivo():
    p = Projeto(obra=Obra("X"), criterios_pranchas=CriteriosPranchas(formato="A0", caderno=True, numero_inicial=5))
    dados = para_dicionario(p)
    assert de_dicionario(dados).criterios_pranchas == p.criterios_pranchas
    del dados["projeto"]["criterios_pranchas"]
    assert de_dicionario(dados).criterios_pranchas == CriteriosPranchas()        # arquivo antigo
    dados["projeto"]["criterios_pranchas"] = {"folha": "A1"}
    with pytest.raises(ArquivoInvalido):
        de_dicionario(dados)


@pytest.fixture
def janela(qtbot):
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.show()
    j.definir_projeto(Projeto(obra=Obra("X", autores=["A"])))
    return j


def test_janela_grava_com_desfazer(janela, monkeypatch):
    def exec_falso(self):
        assert not self.barra.botao_aplicar.isEnabled()                 # nada alterado
        assert not self.campos["formato_caderno"].isEnabled()           # só com caderno
        self.campos["caderno"].setChecked(True)
        assert self.campos["formato_caderno"].isEnabled()
        self.campos["formato_caderno"].setCurrentText("A1")             # igual à prancha: inválido
        assert not self.barra.botao_aplicar.isEnabled()
        self.campos["formato_caderno"].setCurrentText("A3")
        self.campos["margem_esquerda"].setValue(30.0)
        self.campos["numero_inicial"].setValue(101)
        self.campos["ordenacao"].setCurrentText("Otimizar a área útil")
        assert self.barra.botao_aplicar.isEnabled()
        return 1
    monkeypatch.setattr(JanelaCriteriosPranchas, "exec", exec_falso)
    janela.registro.executar("documentacao.criterios_pranchas")
    c = janela.projeto.criterios_pranchas
    assert (c.caderno, c.formato_caderno, c.margem_esquerda, c.numero_inicial, c.ordenacao) == (
        True, "A3", 30.0, 101, "Otimizar a área útil")
    assert not janela.pilha_desfazer.canUndo()   # MOD-21: configuração fica fora do Ctrl+Z
    janela.pilha_configuracoes.undo()
    assert janela.projeto.criterios_pranchas == CriteriosPranchas()


def test_comando_no_lugar_certo(janela):
    c = janela.registro.obter("documentacao.criterios_pranchas")
    assert (c.etapa, c.aba, c.grupo) == (7, "Documentação", "Folhas")
