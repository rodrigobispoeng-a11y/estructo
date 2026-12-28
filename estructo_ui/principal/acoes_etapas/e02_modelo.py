"""Ações dos comandos: etapa 2, «Modelo».

I1 da revisão do código (10/12/2026): cada etapa registra os seus comandos num arquivo seu, e
`JanelaPrincipal._ligar_comandos` só percorre as listas; comando novo não toca mais a janela principal. Cada linha:
(id do comando, nome do método da janela) ou (id, função que recebe a janela)."""
from __future__ import annotations

ACOES = (
    ("metalica.vista_trabalho", "abrir_vista_de_trabalho"),  # MET.20c
    ("metalica.nos_e_barras", "abrir_nos_e_barras"),  # MET.20g
    ("metalica.tirante", lambda j: j.abrir_macro_metalica("tirante")),  # MET.39
    ("metalica.carga_no", lambda j: j.abrir_cargas_na_estrutura("carga_no")),  # MET.35
    ("metalica.carga_barra", lambda j: j.abrir_cargas_na_estrutura("carga_barra")),
    ("metalica.carga_plano", lambda j: j.abrir_cargas_na_estrutura("carga_plano")),
    ("metalica.editar_carga", lambda j: j.abrir_cargas_na_estrutura("editar_carga")),
    ("metalica.tabela_cargas", lambda j: j.abrir_cargas_na_estrutura("")),
    ("metalica.tesoura", lambda j: j.abrir_macro_metalica("Tesoura")),  # MET.20d
    ("metalica.tercas", lambda j: j.abrir_macro_metalica("Terças")),
    ("metalica.contraventamento_cobertura", lambda j: j.abrir_macro_metalica("Contraventamento da cobertura")),
    ("metalica.contraventamento", lambda j: j.abrir_macro_metalica("Contraventamento vertical")),
    ("metalica.pilar_trelicado", lambda j: j.abrir_macro_metalica("Pilar treliçado")),
    ("metalica.ligacoes", lambda j: j.abrir_macro_metalica("ligar_pecas")),  # MET.28
    ("metalica.ligacoes_categoria", lambda j: j.abrir_ligacoes_por_categoria()),  # MET.38
    ("metalica.ligacoes_projeto", lambda j: j.ligacoes.abrir_lista()),  # MET.29
    ("metalica.importar_ligacoes", lambda j: j.ligacoes.importar()),
    ("metalica.biblioteca_ligacoes", lambda j: j.ligacoes.biblioteca.abrir()),  # AS.3
    ("metalica.soldar", "soldar_pecas"),  # MET.25
    ("metalica.separar", "separar_pecas"),
    ("metalica.pecas_conjuntos", "abrir_pecas_e_conjuntos"),
    ("metalica.conferir_modelo", "conferir_modelo_de_aco"),  # AS.1
    ("metalica.numerar", lambda j: j.abrir_pecas_e_conjuntos(marcas=True)),  # AS.2
    ("metalica.listas", "abrir_listas_do_aco"),  # AS.8
    ("metalica.exportar_cnc", "abrir_exportar_cnc"),  # MET.31
    ("metalica.selecionar_conjunto", lambda j: j.conjuntos.selecionar()),  # MET.26
    ("metalica.isolar_conjunto", lambda j: j.conjuntos.isolar()),
    ("metalica.ocultar_conjunto", lambda j: j.conjuntos.ocultar()),
    ("metalica.reexibir_pecas", lambda j: j.conjuntos.reexibir()),
    ("metalica.vistas_desenho", lambda j: j.vistas_desenho.abrir()),  # MET.22g
    ("metalica.detalhar_selecao", "detalhar_selecao"),  # MET.22e
    ("modelo.grupos", lambda j: j.grupos.abrir_caixa()),  # MET.22g
    ("metalica.correntes", lambda j: j.abrir_macro_metalica("Linhas de corrente")),  # MET.20e
    ("metalica.fechamento", lambda j: j.abrir_macro_metalica("Fechamento")),
    ("metalica.abertura", lambda j: j.abrir_macro_metalica("Porta ou janela")),
    ("metalica.abertura_cobertura", lambda j: j.abrir_macro_metalica("Abertura na cobertura")),  # AS.9d
    ("metalica.telhas", lambda j: j.abrir_macro_metalica("Telhas da cobertura")),  # AS.9a
    ("metalica.telhas_parede", lambda j: j.abrir_macro_metalica("Telhas e painéis da parede")),
    ("metalica.steel_deck", lambda j: j.abrir_macro_metalica("Steel deck e painéis")),
    ("metalica.abertura_piso", lambda j: j.abrir_macro_metalica("Abertura no piso")),  # AS.9s
    ("metalica.lista_chapas", lambda j: j.abrir_lista_de_chapas()),
    ("metalica.laje_mista", lambda j: j.abrir_laje_mista()),                 # AS.9f
    ("metalica.maos_francesas", lambda j: j.abrir_macro_metalica("Mãos-francesas")),
    ("metalica.escada", lambda j: j.abrir_macro_metalica("Escada")),
    ("metalica.escada_lu", lambda j: j.abrir_macro_metalica("Escada em L ou U")),  # AS.11
    ("metalica.escada_central", lambda j: j.abrir_macro_metalica("Escada de longarina central")),  # AS.11d
    ("metalica.escada_marinheiro", lambda j: j.abrir_macro_metalica("Escada marinheiro")),
    ("metalica.escada_helicoidal", lambda j: j.abrir_macro_metalica("Escada helicoidal")),
    ("metalica.guarda_corpo", lambda j: j.abrir_macro_metalica("Guarda-corpo")),
    ("metalica.piso", lambda j: j.abrir_macro_metalica("Piso metálico")),  # AS.6
    ("metalica.posicao", "posicionar_perfis"),  # MET.32
    ("metalica.curvar", "curvar_perfis"),  # AS.4c
    ("metalica.agrupar", "agrupar_perfis"),  # MET.21h
    ("metalica.desagrupar", "desagrupar_perfis"),
    ("premoldado.etapas", "abrir_etapas_montagem"),  # PRE.9b
    ("modelagem.padrao_titulos", "editar_padroes_titulo"),
    ("modelo.parametros_visualizacao", lambda j: j.editar_parametros_planta()),
    ("fundacoes.calcular_bloco", "calcular_bloco_selecionado"),  # Q.8b1
    ("fundacoes.calcular_sapata", "calcular_sapata_selecionada"),  # P.6i3d5b
    ("fundacoes.associar_pilares", "iniciar_associar_pilares"),  # 13/11/2026
    ("modelagem.fundacao", "lancar_bloco"),  # Q.2b2
    ("fundacoes.sapata", "lancar_sapata"),  # P.6i2
    ("fundacoes.tubulao", "lancar_tubulao"),  # SE.6b1
    ("fundacoes.viga_alavanca", "lancar_viga_alavanca"),  # P.6i2
    ("fundacoes.sapata_corrida", "lancar_sapata_corrida"),  # sapatas especiais 27/11
    ("lajes.carregamentos", "editar_cargas_do_elemento"),
    ("modelo.referencias_visiveis", "alternar_referencias"),
    ("editar.filtro", "_mostrar_filtro_selecao"),
    ("modelo.capturas", lambda j: j._mostrar_menu(j.menu_capturas, "modelo.capturas")),
    ("modelo.transformacao_global", "transformacao_global"),  # J.19c
    ("modelagem.consistencia", "consistencia_da_planta"),
    ("modelagem.central", "atualizar_central"),  # P.13b
    # J.6 (5.1, MOD-04): marcadores clicáveis das ocorrências da consistência, ligados por padrão
    ("modelagem.marcadores", lambda j: j.mostrar_marcadores(not j.marcadores_visiveis)),
    # J.1o (PLA-45): renumerar pelo CG
    ("pilares.renumerar", lambda j: j.renumerar("Pilar")),
    ("editar.mover", "mover_selecao"),
    ("lajes.bordo", "iniciar_bordo"),
    ("lajes.escada", "iniciar_escada"),
    ("lajes.rampa", "iniciar_rampa"),  # VI.10e7
    ("pilares.inclinado", "iniciar_pilar_inclinado"),  # D-576
    ("modelagem.abertura", lambda j: j.iniciar_abertura()),
    ("editar.copiar", "copiar_selecao"),
    ("editar.espelhar", "espelhar_selecao"),
    ("editar.rodar", "rodar_selecao"),  # J.4
    ("editar.escalar", "escalar_selecao"),  # J.13
    ("editar.semelhantes", "selecionar_semelhantes"),  # J.4
    ("editar.estender", "estender_selecao"),
    ("editar.converter", "converter_elementos"),
    ("desenho.linha", "iniciar_linha"),
    ("desenho.cota_parametrica", "alternar_cota_parametrica"),  # 11/11/2026
    ("vigas.inverter", "inverter_vigas"),  # J.15h
    ("vigas.unir", "unir_vigas"),  # J.15j
    ("desenho.estilo_cota", "editar_estilo_cota"),
    ("desenho.estilos_anotacao", "editar_estilos_anotacao"),
    ("desenho.detalhes_tipicos", "abrir_detalhes_tipicos"),  # J.20
    ("desenho.malha_eixos", "malha_de_eixos"),  # J.3i
    ("desenho.eixos_pilares", "eixos_pelos_pilares"),  # 21/11/2026
    ("desenho.titulo_automatico", "titulo_automatico"),  # G.16 (05/12/2026)
    ("desenho.cotar_automaticamente", "cotar_automaticamente"),  # G.17c (05/12/2026)
    ("modelagem.eixos", "malha_de_eixos"),
    ("modelagem.inserir_eixo", lambda j: j.iniciar_anotacao("eixo")),
    ("lajes.nivel", lambda j: j.iniciar_anotacao("nivel_laje")),
    ("lajes.tipo_vazio", lambda j: j.iniciar_anotacao("tipo_vazio")),   # D-2391
    ("vigas.furos", lambda j: j.iniciar_anotacao("furo_viga")),  # J.3b
    ("vigas.consolo", lambda j: j.iniciar_anotacao("consolo")),  # P.12e1c
    ("vigas.familias_consolo", "familias_de_consolo"),
    ("vigas.dividir", lambda j: j.iniciar_anotacao("dividir_viga")),  # J.15i
    ("vigas.ajustar_face", lambda j: j.iniciar_anotacao("ajustar_face")),  # J.15k
    ("vigas.viga_viga", lambda j: j.iniciar_anotacao("viga_viga")),  # J.15o
    ("modelagem.copiar_planta", "copiar_planta"),  # pedido de 11/11/2026 19h14
    ("pilares.dados", lambda j: j.dados_do_lancamento("modelagem.pilar")),  # 18h44
    ("vigas.dados", lambda j: j.dados_do_lancamento("modelagem.viga")),
    ("lajes.dados", lambda j: j.dados_do_lancamento("modelagem.laje")),
    ("vigas.inserir_face_inferior", lambda j: j.colocar_viga_alinhada("inferior")),
    ("vigas.inserir_face_superior", lambda j: j.colocar_viga_alinhada("superior")),
    ("pilares.ponto_insercao", lambda j: j.modificar_insercao_pilar("F2")),
    ("pilares.rotacionar", lambda j: j.modificar_insercao_pilar("F4")),
    ("modelagem.numeracao", lambda j: j._mostrar_menu(j.menu_renumerar(), "modelagem.numeracao")),
    ("modelo.processar_pavimento", lambda j: j.processar(so_pavimento=True)),
)
