"""Etapa 2 da ribbon, «Modelo» (I2 da revisão do código, 10/12/2026: um arquivo por etapa, para os
botões novos de uma frente não colidirem com os das outras em `ribbon.py`). Sem Qt."""
from __future__ import annotations

from estructo_ui.ribbon_aco import organizar
from estructo_ui.ribbon_dados import (
    AbaRibbon,
    Etapa,
    GrupoRibbon,
    _g,
    _grupo_editar_elementos,
    _l,
    _p,
)
from estructo_ui.ribbon_etapas import e01_projeto

DECLARADA = Etapa(2, "Modelo", "pilar", (
    # Aba Modelo (D.2J, pedido de 07/11/2026, MOD-03): como a aba Modelo do modelador do TQS
    AbaRibbon("Modelo", (
        # IU.7 (Eng. Rodrigo, 28/11/2026): o pavimento de trabalho se troca só no combo da barra superior e na
        # linha de contexto do modelador (combo e setas ↑↓); «Pavimento atual/acima/abaixo» saíram do ribbon e
        # continuam como comandos (comandos.COMANDOS_EXTRAS), para a busca, os atalhos e as setas
        GrupoRibbon("Planta", (_g("modelagem.referencia", "Referência externa", "referencia_externa",
                                  palavras=("DWG", "IFC", "arquitetura", "xref")),
                               _p("modelo.referencias_visiveis", "Ligar/desligar referências", "referencias_visiveis"),
                               _p("modelagem.copiar_planta", "Copiar planta", "copiar_planta",
                                  palavras=("entre pavimentos", "replicar")),
                               _p("modelo.transformacao_global", "Transformação global", "transformacao_global",
                                  palavras=("mover planta", "rodar planta")),
                               _p("modelo.regerar", "Regerar", "regerar", palavras=("redesenhar",)))),
        GrupoRibbon("Aço", (_g("metalica.vista_trabalho", "Vista de trabalho", "vista_trabalho",      # MET.20c
                               palavras=("plano", "elevação", "contraventamento", "terça", "barra inclinada", "perfil")),
                            _g("metalica.nos_e_barras", "Nós e barras 3D", "nos_e_barras",                    # MET.20g
                               palavras=("nó", "3D", "pórtico", "vínculo", "apoio", "carga no nó", "copiar pórtico", "perfil")),
                            _p("metalica.tirante", "Tirante flexível", "tirante_flexivel",                  # MET.39
                               palavras=("barra redonda", "contraventamento", "corrente", "pendural", "esticador", "só à tração", "cabo", "vergalhão")),
                            _p("metalica.tesoura", "Tesoura", "macro_tesoura",                              # MET.20d
                               palavras=("treliça", "cobertura", "telhado", "macro", "Pratt", "Howe", "Warren", "Fink")),
                            _p("metalica.tercas", "Terças", "macro_tercas", palavras=("cobertura", "telhado", "macro")),
                            _p("metalica.contraventamento_cobertura", "Contraventamento da cobertura", "macro_contraventamento_cobertura",
                               palavras=("telhado", "X", "macro")),
                            _p("metalica.contraventamento", "Contraventamento vertical", "macro_contraventamento", palavras=("X", "macro")),
                            _p("metalica.pilar_trelicado", "Pilar treliçado", "macro_pilar_trelicado", palavras=("coluna", "macro")),
                            _p("metalica.correntes", "Linhas de corrente", "macro_correntes",               # MET.20e
                               palavras=("terça", "tirante", "agulha", "escora", "macro")),
                            _p("metalica.fechamento", "Fechamento", "macro_fechamento",
                               palavras=("longarina", "montante", "parede", "oitão", "tapamento", "telha", "vento", "macro")),
                            _p("metalica.abertura", "Abertura", "macro_abertura",                    # MET.20h; um comando só desde a AS.9z3
                               palavras=("porta", "janela", "portão", "vão", "verga", "peitoril", "ombreira", "esquadria", "fechamento", "cobertura", "domo", "claraboia",
                                         "exaustor", "alçapão", "lanternim", "requadro", "telhado", "shaft", "furo", "piso", "steel deck", "painel Wall", "macro")),
                            _p("metalica.telhas", "Telhas da cobertura", "macro_telhas",                    # AS.9a
                               palavras=("telha", "calha", "condutor", "termoacústica", "trapezoidal", "fechamento", "macro")),
                            _p("metalica.calha", "Calha", "macro_calha",                                  # AS.9z4
                               palavras=("telha", "beiral", "rincão", "água", "condutor", "chuva", "pluvial", "macro")),
                            _p("metalica.rufo", "Rufo ou cumeeira", "macro_cumeeira", palavras=("telha", "arremate", "água", "cobertura", "macro")),
                            _p("metalica.telhas_parede", "Telhas da parede", "macro_telhas_parede",
                               palavras=("telha", "painel", "Wall", "Glasroc", "placa cimentícia", "isofachada", "fechamento", "macro")),
                            _p("metalica.steel_deck", "Steel deck e painéis", "macro_painel_area",
                               palavras=("piso", "laje", "forma", "Metform", "painel Wall", "fechamento", "macro")),
                            _p("metalica.lista_chapas", "Lista de chapas", "lista_chapas", palavras=("telha", "painel", "quantidade", "peso")),
                            _p("metalica.laje_mista", "Laje de steel deck", "laje_mista",                     # AS.9f
                               palavras=("laje mista", "concretagem", "escora", "catálogo", "Metform", "tabela", "sobrecarga")),
                            _p("metalica.maos_francesas", "Mãos-francesas", "macro_mao_francesa", palavras=("banzo inferior", "travamento", "macro")),
                            _p("metalica.escada", "Escada metálica", "macro_escada", palavras=("longarina", "degrau", "patamar", "macro")),
                            _p("metalica.escada_lu", "Escada em L ou U", "macro_escada_lu",                 # AS.11
                               palavras=("patamar", "lance", "pilarete", "degrau", "macro")),
                            _p("metalica.escada_central", "Longarina central", "macro_escada_central",      # AS.11d
                               palavras=("escada", "espinha de peixe", "tubo", "degrau", "balanço", "macro")),
                            _p("metalica.escada_marinheiro", "Escada marinheiro", "macro_escada_marinheiro",       # AS.10
                               palavras=("vertical", "gaiola", "degrau", "NR-12", "acesso", "macro")),
                            _p("metalica.escada_helicoidal", "Escada helicoidal", "macro_escada_helicoidal",       # AS.10b
                               palavras=("caracol", "espiral", "poste central", "degrau", "macro")),
                            _p("metalica.guarda_corpo", "Guarda-corpo", "macro_guarda_corpo", palavras=("corrimão", "montante", "rodapé", "macro")),
                            _p("metalica.piso", "Piso metálico", "macro_piso",                                 # AS.6
                               palavras=("grade", "chapa xadrez", "grelha de piso", "plataforma", "mezanino", "passarela", "abertura", "grampo", "macro")),
                            _p("metalica.ligacoes", "Ligações", "ligacao_topo",                                # MET.28
                               palavras=("placa de base", "chapa de topo", "chapa simples", "tala", "emenda", "chapa de nó", "gusset", "enrijecedor", "chumbador",
                                         "parafuso", "graute", "chapa de reforço da alma", "doubler", "macro", "Advance Steel")),
                            _g("metalica.ligacoes_categoria", "Ligações por categoria", "ligacoes_categoria",  # MET.38
                               palavras=("biblioteca", "catálogo", "macro", "placa de base", "chapa de topo", "cantoneira", "joelho", "emenda", "assento",
                                         "Advance Steel", "connection vault")),
                            _g("metalica.ligacoes_projeto", "Ligações do projeto", "ligacoes_projeto",         # MET.29
                               palavras=("dimensionar", "grupo", "esforços", "calculadora", "conexão", "nó", "elementos finitos", "CYPE Connect")),
                            _p("metalica.importar_ligacoes", "Importar ligações", "importar_ligacoes",
                               palavras=("3D", "atualizar", "dimensionada", "detalhe", "conexão")),
                            _p("metalica.biblioteca_ligacoes", "Biblioteca de ligações", "biblioteca_ligacoes",   # AS.3
                               palavras=("escritório", "detalhe", "padrão", "reaproveitar", "tabela", "library", "Advance Steel")),
                            _p("metalica.soldar", "Soldar peças", "soldar_pecas",                              # MET.25
                               palavras=("solda", "conjunto", "composta", "chapa", "fábrica", "multiple part", "weld")),
                            _p("metalica.separar", "Separar peças", "separar_pecas", palavras=("dessoldar", "solda", "conjunto")),
                            _p("metalica.pecas_conjuntos", "Peças e conjuntos", "pecas_conjuntos",
                               palavras=("single part", "marcas", "lista", "simples", "composta", "chapa", "parafuso", "peso")),
                            _p("metalica.conferir_modelo", "Conferir modelo", "conferir_modelo_aco",            # AS.1
                               palavras=("choque", "interferência", "colisão", "clash", "repetida", "duplicada", "solta", "parafuso", "borda", "chave", "erro",
                                         "Advance Steel")),
                            _p("metalica.numerar", "Numerar peças", "numerar_pecas",                             # AS.2
                               palavras=("marca", "número", "prefixo", "renumerar", "comparar", "peça principal", "revisão", "Advance Steel")),
                            _p("metalica.listas", "Listas e lotes", "listas_aco",                                # AS.8
                               palavras=("lista de material", "planilha", "Excel", "lote", "fase", "busca", "filtro", "peso", "centro de gravidade", "Advance Steel")),
                            _p("metalica.exportar_cnc", "Exportar para CNC", "exportar_cnc",                     # MET.31
                               palavras=("NC", "DSTV", "nc1", "DXF", "corte", "furação", "chapa", "fábrica", "Tekla", "Advance Steel")),
                            _p("metalica.selecionar_conjunto", "Selecionar conjunto", "selecionar_conjunto",     # MET.26
                               palavras=("filtro", "anexadas", "soldadas", "assembly", "vermelho", "fábrica")),
                            _p("metalica.isolar_conjunto", "Isolar conjunto", "isolar", palavras=("filtro", "só o conjunto", "esconder")),
                            _p("metalica.ocultar_conjunto", "Ocultar conjunto", "sel_ocultar", palavras=("filtro", "esconder")),
                            _p("metalica.reexibir_pecas", "Reexibir peças", "mostrar_tudo", palavras=("mostrar", "desisolar", "conjunto")),
                            _p("metalica.vistas_desenho", "Vistas da prancha", "vista_desenho",                  # MET.22g
                               palavras=("câmera", "caixa de vista", "escopo", "elevação", "corte", "ligação", "3D", "região", "detalhe")),
                            _p("metalica.detalhar_selecao", "Detalhar a seleção", "detalhar_selecao",             # MET.22e
                               palavras=("fabricação", "chapa", "peça", "conjunto", "folha", "croqui")),
                            _p("metalica.posicao", "Posição do perfil", "posicao_perfil",                      # MET.32
                               palavras=("deslocar", "girar", "rotação", "excentricidade", "alinhar", "encostar", "lado", "profundidade", "plano", "ponta",
                                         "Tekla", "position")),
                            _p("metalica.curvar", "Curvar perfil", "curvar_perfil",                    # AS.4c
                               palavras=("calandrar", "calandrado", "arco", "raio", "flecha", "curvo", "endireitar")),
                            _p("metalica.agrupar", "Agrupar perfis", "agrupar_perfis",                 # MET.21h
                               palavras=("grupo", "mesmas propriedades", "CYPE")),
                            _p("metalica.desagrupar", "Desagrupar perfis", "desagrupar_perfis", palavras=("grupo",)))),
        # MET.35 (26/12/2026): as cargas sobre a estrutura metálica, como no CYPE 3D
        GrupoRibbon("Cargas na estrutura", (_g("metalica.carga_no", "Carga em nó", "carga_no", palavras=("força", "momento", "pontual", "CYPE 3D")),
                                            _g("metalica.carga_barra", "Carga em barra", "carga_barra",
                                               palavras=("uniforme", "faixa", "triangular", "trapezoidal", "concentrada", "momento", "perfil", "CYPE 3D")),
                                            _g("metalica.carga_plano", "Carga em plano", "carga_plano",
                                               palavras=("superfície", "painel", "área", "telhado", "kN/m²", "faixas", "CYPE 3D")),
                                            _p("metalica.editar_carga", "Editar carga", "carga_editar", palavras=("mudar", "apagar carga")),
                                            _p("metalica.tabela_cargas", "Tabela de cargas", "carga_tabela", palavras=("lista", "soma", "casos")))),
        GrupoRibbon("Pré-moldado", (_g("premoldado.etapas", "Etapas de montagem", "etapas_montagem", funcionalidade="pre_moldados",     # PRE.9b
                                       palavras=("região", "solidarizar", "sequência", "fases", "construtivas", "içamento")),)),
        # R.13 (24/12/2026): Modificar ao lado de Planta (regra 3.1.2: Criar · Modificar · Verificar…); no fim da aba ele
        # era o primeiro a virar menu quando faltava largura
        GrupoRibbon("Modificar", (_p("editar.mover", "Mover", "mover"), _p("editar.copiar", "Copiar", "copiar"),
                                  _p("editar.rodar", "Rodar", "rodar"), _p("editar.espelhar", "Espelhar", "espelhar"),
                                  _p("editar.escalar", "Escalar", "escalar",
                                     palavras=("scale", "redimensionar", "ampliar", "reduzir", "tamanho")),
                                  _p("editar.estender", "Estender", "estender",
                                     palavras=("stretch", "esticar", "alongar")),
                                  _p("editar.converter", "Converter elementos", "converter",
                                     palavras=("matriz", "array", "matriz polar", "girar", "cópias")),
                                  _p("editar.semelhantes", "Selecionar semelhantes", "semelhantes"),
                                  # IU.TM2 (25/12/2026): como no Tekla, em vigas e barras metálicas
                                  _p("editar.dividir", "Dividir peças", "dividir", palavras=("split", "partes iguais", "barra")),
                                  _p("editar.unir", "Unir peças", "unir", palavras=("combine", "juntar", "barra")),
                                  _p("editar.ajustar_ponta", "Ajustar ponta", "ajustar_pecas",
                                     palavras=("fit part end", "extend", "trim", "aparar", "prolongar")),
                                  _p("editar.cortar", "Cortar", "cortar_peca", palavras=("cut", "part cut", "polígono", "linha", "aparar")),
                                  _p("editar.copiar_pavimentos", "Copiar para pavimentos", "copiar_pavimentos",
                                     palavras=("copy special", "repetir", "planta", "andar")))),
        GrupoRibbon("Elementos", (_p("modelagem.numeracao", "Renumerar", "renumerar", palavras=("numeração",)),
                                  _p("modelagem.padrao_titulos", "Padrão de títulos", "padrao_titulo",
                                     palavras=("prefixo", "sufixo", "nomenclatura", "nome")),
                                  _p("modelo.capturas", "Modos de captura", "captura", palavras=("snap", "osnap")),
                                  _p("editar.filtro", "Filtro de seleção", "filtro",
                                     palavras=("só vigas", "só pilares", "bloquear seleção")),
                                  # pedido de 11/11/2026 19h49: acesso rápido aos filtros mais usados
                                  _p("editar.filtro_pilares", "Só pilares", "filtro_pilares",
                                     palavras=("filtro", "selecionar pilares")),
                                  _p("editar.filtro_vigas", "Só vigas", "filtro_vigas",
                                     palavras=("filtro", "selecionar vigas")),
                                  _p("editar.filtro_lajes", "Só lajes", "filtro_lajes",
                                     palavras=("filtro", "selecionar lajes")),
                                  _p("editar.filtro_fundacoes", "Só fundações", "filtro_fundacoes",
                                     palavras=("filtro", "selecionar fundações", "sapatas", "blocos")),
                                  # pedido de 11/11/2026 20h52
                                  _p("editar.filtro_cargas", "Só cargas", "filtro_cargas",
                                     palavras=("filtro", "selecionar cargas")),
                                  # pedido de 20/12/2026: cotas e textos num clique, sem abrir o filtro
                                  _p("editar.filtro_cotas", "Só cotas e textos", "filtro_cotas",
                                     palavras=("filtro", "selecionar cotas", "selecionar textos", "anotações")))),
        # R.13: «Configurações» e «Visualização» tinham um botão cada
        GrupoRibbon("Visualização", (_g("modelo.visualizacao_3d", "Visualização do modelo 3D", "vista3d",
                                        palavras=("3D", "modelo 3D")),
                                     _g("modelo.layers", "Layers", "layers",
                                        palavras=("camadas", "ocultar", "reexibir", "congelar", "bloquear", "isolar", "layoff", "layon",
                                                  "layiso", "layfrz", "laythw", "laylck", "layer")),
                                     _g("modelo.grupos", "Grupos", "grupos_nomeados",                  # MET.22g
                                        palavras=("nome", "ocultar", "bloquear", "reexibir", "isolar", "conjunto", "seleção", "group")),
                                     _p("modelo.parametros_visualizacao", "Parâmetros de visualização",
                                        "parametros_visualizacao",
                                        palavras=("eixos na plotagem", "auxiliares", "grupo padrão")))),
        GrupoRibbon("Consistência", (_g("modelagem.consistencia", "Consistência da planta", "consistencia_planta",
                                        palavras=("auditoria", "erros", "avisos")),
                                     _g("modelo.processar_pavimento", "Processar o pavimento", "processar"),
                                     _p("modelagem.verificar", "Verificar", "verificar"),
                                     _p("modelagem.marcadores", "Marcadores na planta e no 3D", "marcadores",
                                        palavras=("marcador", "ocorrências", "consistência", "erros")),
                                     _p("modelagem.central", "Central de avisos", "aviso",
                                        palavras=("central", "avisos", "erros", "pendências")),
                                     _p("modelagem.conectividade", "Conectividade", "conectividade"))),
        # D.2L: eixos (antes na aba Referências) e edição (antes na aba Editar) entram aqui para
        # caber as abas Pilares, Vigas, Lajes e Fundações (limite de 7 abas por etapa, ADR-0003)
        GrupoRibbon("Eixos", (_p("modelagem.eixos", "Eixos", "eixos"),
                              _p("modelagem.inserir_eixo", "Inserir eixo", "inserir_eixo"),
                              _p("modelagem.editar_eixos", "Editar eixos", "editar_eixos"))),
    )),
    # Abas de lançamento (D.2L, pedidos MOD-11 a MOD-13 de 07/11/2026), como no modelador do TQS (Pilares, Vigas,
    # Lajes, Fundações); "pilares nos cruzamentos de eixos" e "renumerar pilares" vêm do mesmo menu do TQS
    AbaRibbon("Pilares", (
        GrupoRibbon("Criar", (_g("modelagem.pilar", "Pilar", "pilar"),
                              _p("pilares.inclinado", "Pilar inclinado", "pilar_inclinado",      # D-576 (27/11/2026)
                                 palavras=("inclinado", "oblíquo", "pavimento inicial", "pavimento final")),
                              _p("pilares.inserir_em_eixos", "Pilares nos cruzamentos de eixos", "pilares_em_eixos"))),
        GrupoRibbon("Dados", (_g("pilares.dados", "Dados do pilar", "dados_pilar", palavras=("propriedades", "seção")),
                              _p("pilares.secoes_por_planta", "Seções por planta", "secoes_por_planta",
                                 palavras=("nasce", "morre", "lances")),
                              _p("pilares.vinculos", "Vínculos e molas", "vinculos_molas", palavras=("articulado", "elástico")))),
        GrupoRibbon("Modificar", (_p("pilares.rotacionar", "Ângulo de inserção", "angulo_insercao"),
                                  _p("pilares.ponto_insercao", "Ponto de inserção", "ponto_insercao"),
                                  _p("pilares.renumerar", "Renumerar pilares", "renumerar_pilares"))),
        GrupoRibbon("Verificar", (_p("pilares.interferencias", "Interferências", "interferencia"),)),
        _grupo_editar_elementos(),
    )),
    AbaRibbon("Vigas", (
        GrupoRibbon("Criar", (_g("modelagem.viga", "Viga", "viga"),
                              _p("vigas.inserir_face_inferior", "Alinhada pela face inferior", "viga_face_inferior"),
                              _p("vigas.inserir_face_superior", "Alinhada pela face superior", "viga_face_superior"))),
        GrupoRibbon("Dados", (_g("vigas.dados", "Dados da viga", "dados_viga",
                                 palavras=("propriedades", "mesa colaborante", "DFS", "transição")),
                              _p("vigas.furos", "Furos em viga", "furo_viga", palavras=("passagem", "tubulação")))),
        GrupoRibbon("Geometria", (_p("vigas.dividir", "Dividir", "dividir"), _p("vigas.unir", "Unir", "unir"),
                                  _p("vigas.retificar", "Retificar pelos eixos", "retificar"),
                                  _p("vigas.inverter", "Inverter o sentido", "inverter"),
                                  _p("vigas.mover_face", "Mover face", "mover_face"),
                                  _p("vigas.ajustar_face", "Ajustar face", "ajustar_face"))),
        GrupoRibbon("Consolos", (_g("vigas.consolo", "Consolo", "consolo_lancar", palavras=("pré-moldado", "apoio", "dente Gerber")),
                                 _p("vigas.familias_consolo", "Famílias de consolos", "familias_consolo",
                                    palavras=("consolo", "medidas")))),
        GrupoRibbon("Ligações", (_p("vigas.viga_viga", "Viga × viga", "viga_viga"),
                                 _p("vigas.articular", "Articular extremos", "articular",
                                    palavras=("rótula",)),
                                 _p("vigas.articular_trecho", "Articular um trecho", "articular_trecho",
                                    palavras=("articulação em trecho", "vinculação de trecho", "engaste parcial",
                                              "flexão", "torção", "translação")),
                                 _p("vigas.ligacao_9062", "Ligação pré-moldada", "ligacao_9062",
                                    palavras=("NBR 9062", "αR", "semirrígida", "engaste parcial", "fator de engaste", "calculadora")),
                                 _p("vigas.ligacao_pilar", "Ligação forçada com pilar", "ligacao_pilar"),
                                 _p("vigas.cruzamentos", "Definir cruzamentos", "cruzamentos"))),
        _grupo_editar_elementos(),
    )),
    AbaRibbon("Lajes", (
        GrupoRibbon("Criar", (_g("modelagem.laje", "Laje", "laje"),
                              _p("modelagem.abertura", "Abertura", "abertura_laje", palavras=("furo", "shaft", "recorte")),
                              _p("lajes.furo_capa", "Furo em capa", "furo_capa"),
                              _p("lajes.bordo", "Fechamento de bordo", "bordo", palavras=("borda livre", "bordo")),
                              _p("lajes.escada", "Escada", "escada", palavras=("lance", "LANCE", "degraus")),   # K.9b3
                              _p("lajes.rampa", "Rampa", "rampa",                                    # VI.10e7
                                 palavras=("laje inclinada", "patamar", "garagem", "acessibilidade")),
                              _p("lajes.nivel", "Nível da laje", "nivel", palavras=("marca de nível", "cota")),
                              # D-2391 (20/12/2026): nome do vazio (fosso, shaft, duto) ou «Não é vazio» (sem X)
                              _p("lajes.tipo_vazio", "Tipo do vazio", "tipo_vazio",
                                 palavras=("fosso", "elevador", "shaft", "duto", "X", "contrapiso", "piso sobre o solo")))),
        GrupoRibbon("Dados", (_g("lajes.dados", "Dados da laje", "dados_laje", palavras=("espessura", "DFS", "seção")),
                              _p("lajes.carregamentos", "Carregamentos", "cargas_laje"),
                              _p("lajes.vinculacoes", "Vinculações", "vinculacoes", palavras=("engaste", "fechamento de bordo")))),
        # P.14 (pedido de 13/11/2026 16h27): catálogo de enchimentos, distribuir na laje e inserir uma cubeta
        GrupoRibbon("Enchimentos", (_g("lajes.enchimentos", "Catálogo de enchimentos", "enchimentos",
                                       palavras=("cubeta", "fôrma", "EPS", "lajota", "nervurada", "treliçada")),
                                    # CT.1 (22/12/2026): treliças e vigotas metálicas do catálogo
                                    _p("lajes.catalogo_vigotas", "Vigotas e treliças", "catalogo_vigotas",
                                       palavras=("treliça", "TR08645", "vigota metálica", "catálogo")),
                                    _p("lajes.distribuir_nervuras", "Distribuir enchimentos", "distribuir_nervuras",
                                       palavras=("distribuir formas", "cubetas", "nervurada", "treliçada")),
                                    _p("lajes.inserir_cubeta", "Inserir cubeta", "cubeta",
                                       palavras=("enchimento", "fôrma", "bloco")),
                                    _p("lajes.vigotas_justapostas", "Vigotas justapostas", "vigotas_justapostas",
                                       palavras=("treliçada", "alvenaria", "parede", "vigota dupla", "EPS")),
                                    _p("lajes.apagar_enchimentos", "Apagar enchimentos da laje", "apagar_enchimentos",
                                       palavras=("cubetas", "limpar")))),
        GrupoRibbon("Pré-moldados", (_g("lajes.alveolar", "Laje alveolar", "laje_alveolar", funcionalidade="pre_moldados",     # PRE.8
                                        palavras=("painel", "alvéolo", "laje protendida", "LP", "pré-moldado", "capa")),
                                     # PRE.8d: os encontros dos painéis
                                     _g("lajes.painel_no_elemento", "Recortar no elemento", "painel_no_elemento", funcionalidade="pre_moldados",
                                        palavras=("pilar", "folga", "encontro", "painel alveolar", "recorte")),
                                     _g("lajes.recortar_painel", "Recortar painel", "recortar_painel", funcionalidade="pre_moldados",
                                        palavras=("recorte", "contorno", "painel alveolar", "furo")),
                                     _p("lajes.pi", "Laje π", "laje_pi", funcionalidade="pre_moldados",                          # PRE.23
                                        palavras=("duplo T", "painel pi", "nervura", "TT", "pré-moldado", "capa")),
                                     _p("lajes.ajustar_ponta", "Ajustar ponta", "ajustar_ponta", funcionalidade="pre_moldados",
                                        palavras=("encurtar", "esticar", "comprimento do painel", "apoio")),
                                     _p("lajes.retirar_ajustes", "Retirar ajustes", "retirar_ajustes", funcionalidade="pre_moldados",
                                        palavras=("painel alveolar", "distribuição automática", "desfazer recortes")))),
        GrupoRibbon("Capitéis e nervuras", (_p("lajes.capiteis", "Capitéis", "capitel"),
                                            _p("lajes.capitel_poligonal", "Capitel poligonal", "capitel_poligonal",
                                               palavras=("capitel em L", "capitel em cruz", "região maciça")),
                                            _p("lajes.nervuras", "Inserir nervuras", "nervuras"),
                                            _p("lajes.copiar_nervuras", "Copiar formas de nervura", "copiar_nervuras"))),
        GrupoRibbon("Radier", (_p("lajes.radier", "Radier", "radier"),
                               # SE.5b: radier estaqueado
                               _p("lajes.estaca_radier", "Inserir estaca", "estacas", palavras=("radier estaqueado", "estacas do radier")),
                               _p("lajes.estacas_radier", "Estacas do radier", "radier_estacas",
                                  palavras=("radier estaqueado", "dados das estacas", "malha de estacas", "mola da estaca")))),
        _grupo_editar_elementos(),
    )),
    AbaRibbon("Fundações", (
        GrupoRibbon("Criar", (_g("modelagem.fundacao", "Fundação", "fundacoes", palavras=("sapata", "bloco", "tubulão")),
                              _p("fundacoes.sapata", "Sapata", "sapata",                 # P.6i2
                                 palavras=("sapata isolada", "sapata de divisa", "sapata associada")),
                              # sapatas especiais, fatia 3 (27/11/2026): corrida sob parede
                              _p("fundacoes.sapata_corrida", "Sapata corrida", "sapata_corrida",
                                 palavras=("corrida", "sapata sob parede", "parede")),
                              _p("fundacoes.tubulao", "Tubulão", "tubulao",              # SE.6b1
                                 palavras=("tubulão", "fuste", "base alargada")),
                              _p("fundacoes.viga_alavanca", "Viga alavanca", "viga_alavanca",  # P.6i2
                                 palavras=("viga de equilíbrio", "divisa")),
                              _p("fundacoes.vigas_rigidez", "Vigas de rigidez", "viga_rigidez",      # SE.3f2
                                 palavras=("sapata com vigas", "nervura da sapata", "enrijecer sapata")),
                              _p("fundacoes.estacas", "Inserir estacas", "estacas"),
                              # BR.2 (Eng. Rodrigo, 09/12/2026): broca escavada à mão sob a viga baldrame
                              _p("fundacoes.estaca_broca", "Estaca broca", "estaca_broca",
                                 palavras=("broca", "estaca escavada", "baldrame")),
                              # 13/11/2026 (Eng. Rodrigo): fundação associada sob vários pilares escolhidos na planta
                              _p("fundacoes.associar_pilares", "Associar pilares", "pilares_associados",
                                 palavras=("bloco associado", "sapata associada", "pilares associados")))),
        GrupoRibbon("Dados", (_g("fundacoes.dados", "Dados da fundação", "dados_fundacao", palavras=("bloco", "sapata", "tubulão")),
                              _p("fundacoes.cota", "Fixar cota de topo ou base", "cota_fundacao"),
                              _p("fundacoes.alterar", "Alterar fundação", "alterar_fundacao"))),
        GrupoRibbon("Calcular", (_g("fundacoes.calcular_bloco", "Calcular bloco", "calcular_bloco",
                                    palavras=("bielas", "reações", "estacas", "bloco selecionado")),
                                 _g("fundacoes.calcular_sapata", "Calcular sapata", "calcular_sapata",
                                    palavras=("sapata selecionada", "pressão no solo", "punção", "flexão")))),
        GrupoRibbon("Pré-dimensionar", (_p("fundacoes.predimensionar_selecao", "Seleção", "predim_selecao"),
                                        _p("fundacoes.predimensionar_todos", "Todos", "predim_todos"),
                                        _p("fundacoes.pilares_associados", "Pilares associados", "predim_associados"))),
        GrupoRibbon("Importar", (_p("fundacoes.importar", "Importar de outros programas", "importar_fundacao"),)),
        _grupo_editar_elementos(),
    )),
    AbaRibbon("Instalações", (
        GrupoRibbon("Instalações", (_g("modelagem.furos", "Furos e shafts", "furos_shafts"),
                                    _p("modelagem.interferencias", "Interferências", "interferencia"))),
    ), "instalacoes"),
    # J.3g (pedidos de 09/11/2026 22h38 e 22h42; aba nova por decisão do Eng. Rodrigo): desenho de construção,
    # temporário como a Linha (dá snap; some no zoom ou no fim do próximo comando)
    AbaRibbon("Desenho", (
        GrupoRibbon("Linhas", (_g("desenho.linha", "Linha", "linha",
                                  palavras=("linha de construção", "auxiliar", "desenho", "L")),
                               _p("desenho.polilinha", "Polilinha", "polilinha", palavras=("PL", "poligonal")),
                               _p("desenho.retangulo", "Retângulo", "retangulo", palavras=("REC", "retângulo")),
                               _p("desenho.poligono", "Polígono", "poligono",
                                  palavras=("POL", "polígono regular", "hexágono")))),
        GrupoRibbon("Curvas", (_p("desenho.circulo", "Círculo", "circulo", palavras=("C", "circunferência", "raio")),
                               _p("desenho.arco", "Arco", "arco", palavras=("ARC", "três pontos")),
                               _p("desenho.elipse", "Elipse", "elipse", palavras=("EL", "oval")))),
        # J.3h: gravados no pavimento (decisão de 22h39: o texto fica; também os símbolos e a nota)
        GrupoRibbon("Anotações", (_p("desenho.texto", "Texto", "texto", palavras=("TX", "escrever", "rótulo")),
                                  _p("desenho.nivel", "Nível em planta", "nivel", palavras=("NV", "cota", "símbolo")),
                                  _p("desenho.nivel_vista", "Nível em vista", "nivel_vista",
                                     palavras=("cota", "corte", "elevação")),
                                  _p("desenho.inclinacao", "Inclinação", "inclinacao",
                                     palavras=("IN", "caimento", "rampa", "seta", "i = %")),
                                  _p("desenho.nota", "Nota", "nota",
                                     palavras=("NT", "caixa de texto", "observação", "lembrete")),
                                  _p("desenho.titulo_planta", "Título da planta", "titulo_planta",
                                     palavras=("TP", "título", "escala", "nome da planta")),
                                  # G.16 (05/12/2026): o título de fôrma padrão em todas as plantas
                                  _p("desenho.titulo_automatico", "Título automático", "titulo_automatico",
                                     palavras=("TA", "título", "todos os pavimentos", "fôrmas")))),
        # pedidos de 11/11/2026 00h28 a 00h32: cotas na lista suspensa da Cota linear; paramétrica e estilo
        GrupoRibbon("Cotas", (_g("desenho.cota_linear", "Cota linear", "cota_linear",
                                 palavras=("CL", "dimension", "dim", "horizontal", "vertical", "cotagem")),
                              _l("desenho.cota_alinhada", "Cota alinhada", "cota_alinhada", "desenho.cota_linear",
                                 palavras=("CA", "inclinada", "aligned", "cotagem")),
                              _l("desenho.cota_continua", "Cota contínua", "cota_continua", "desenho.cota_linear",
                                 palavras=("CC", "encadeada", "continue", "cotagem")),
                              _l("desenho.cota_angular", "Cota angular", "cota_angular", "desenho.cota_linear",
                                 palavras=("CAN", "ângulo", "angular", "cotagem")),
                              _l("desenho.cota_arco", "Comprimento de arco", "cota_arco", "desenho.cota_linear",
                                 palavras=("CAR", "arc length", "cotagem")),
                              _l("desenho.cota_raio", "Cota de raio", "cota_raio", "desenho.cota_linear",
                                 palavras=("CR", "radius", "cotagem")),
                              _l("desenho.cota_diametro", "Cota de diâmetro", "cota_diametro", "desenho.cota_linear",
                                 palavras=("CD", "diameter", "cotagem")),
                              _p("desenho.cota_parametrica", "Cota paramétrica", "cota_parametrica",
                                 palavras=("associativa", "amarrada", "vértice", "cotagem")),
                              _p("desenho.estilo_cota", "Estilo de cota", "estilo_cota",
                                 palavras=("dimension style", "texto da cota", "seta", "tick", "precisão")),
                              # G.17 (05/12/2026): cotagem automática da planta de fôrmas
                              _p("desenho.cotar_automaticamente", "Cotar automaticamente", "cotar_automaticamente",
                                 palavras=("CTA", "cotagem automática", "eixos", "acumulada", "fôrmas")))),
        # pedidos de 10/11/2026 05h00 e 05h01
        GrupoRibbon("Chamadas", (_p("desenho.chamada", "Texto com chamada", "chamada",
                                    palavras=("TC", "leader", "seta", "multilinha", "linha de chamada")),
                                 _p("desenho.tag", "Tag", "tag", palavras=("TG", "etiqueta", "slot", "balão")),
                                 # CD.2 (05/12/2026): reconhece o pilar, a viga ou a laje clicado e põe a descrição
                                 _p("desenho.tag_inteligente", "Tag inteligente", "tag_inteligente",
                                    palavras=("TI", "etiqueta", "descrição", "nome do elemento", "tag")),
                                 _p("desenho.nuvem", "Nuvem de revisão", "nuvem",
                                    palavras=("NV", "revisão", "cloud", "alteração")),
                                 # pedido de 11/11/2026 19h27: só no modo fôrmas (Ctrl+P); 22/11/2026 20h48:
                                 # duas formas, retângulo (canto no cursor) e contorno (vértices)
                                 _p("desenho.hachura_retangulo", "Hachura retangular", "hachura_retangulo",
                                    palavras=("HR", "hatch", "retângulo", "preenchimento", "padrão", "concreto",
                                              "areia", "madeira")),
                                 _p("desenho.hachura", "Hachura por contorno", "hachura",
                                    palavras=("HC", "hatch", "preenchimento", "padrão", "transparência",
                                              "polígono", "concreto", "areia", "madeira")),
                                 # pedido de 11/11/2026 09h20
                                 _p("desenho.estilos_anotacao", "Estilos de anotação", "estilos_anotacao",
                                    palavras=("EA", "text style", "estilo de texto", "padrão", "tag", "nota",
                                              "chamada", "título")))),
        # J.20 (pedido de 11/11/2026 20h22): biblioteca de detalhes típicos, inseridos no modo fôrmas (Ctrl+P)
        GrupoRibbon("Detalhes", (_g("desenho.detalhes_tipicos", "Detalhes típicos", "detalhe_tipico",
                                    palavras=("DT", "detalhe típico", "biblioteca", "bloco", "DXF", "gancho",
                                              "categorias")),)),
        # J.3i (pedido de 22h42): eixos de locação do edifício
        GrupoRibbon("Eixos", (_p("desenho.malha_eixos", "Malha de eixos", "eixos",
                                 palavras=("ME", "grade", "grid", "locação", "espaçamentos")),
                              # pedido de 21/11/2026: malha sobre os pilares existentes, com cotagem
                              _p("desenho.eixos_pilares", "Eixos pelos pilares", "pilares_em_eixos",
                                 palavras=("EP", "eixos automáticos", "locação", "pilares", "cotagem acumulada")),
                              # pedido de 11/11/2026 09h04: três tipos de eixo
                              _p("desenho.eixo_horizontal", "Eixo horizontal", "eixo_horizontal",
                                 palavras=("EH", "eixo de locação", "horizontal")),
                              _p("desenho.eixo_vertical", "Eixo vertical", "eixo_vertical",
                                 palavras=("EV", "eixo de locação", "vertical")),
                              _p("desenho.eixo", "Eixo inclinado", "eixo_inclinado",
                                 palavras=("EI", "eixo de locação", "inclinado")))),
    )),
))

ETAPA = organizar(DECLARADA, e01_projeto.ETAPA)      # IU.RM1: o grupo «Aço» acima vira as abas da estrutura metálica (`ribbon_aco.ARRANJO`)
