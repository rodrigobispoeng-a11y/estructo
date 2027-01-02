"""Barras de edição do documento de desenho (P.2b, P.3d3, P.3g3), comuns ao editor de detalhe típico e à janela do
detalhe do elemento (P.3h): níveis, ferramentas de desenho e edição, ferros (reto, estribo, grampo, genérico, faixa,
tabela e resumo), opções e edição do ferro, linha em ferro, renumerar, conferência contínua ao lado do desenho e a
barra de pedido do comando. Toda mudança passa pelos comandos do documento (desfazer da vista)."""
from __future__ import annotations

import math

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QButtonGroup,
    QSizePolicy,
    QSplitter,
    QCheckBox,
    QComboBox,
    QDialog,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QToolButton,
    QVBoxLayout,
)

from estructo.desenho import comandos_documento as cd
from estructo.desenho import ferramentas_documento as fd
from estructo.desenho import ferros as fe

BOTOES_DESENHO = ("Linha", "Polilinha", "Retângulo", "Círculo", "Arco", "Texto")
BOTOES_EDICAO = ("Mover", "Copiar", "Rodar", "Espelhar", "Escalar")
# T.5N2b (pedido do Eng. Rodrigo, 24/11/2026): com a armadura importada do TQS, os botões que mudam ferros ficam travados
TRAVADOS_TQS = frozenset({"ferro_reto", "ferro_generico", "linha_em_ferro", "estribo", "grampo", "faixa", "editar_ferro",
                          "renumerar", "juntar_ferros", "agrupar_ferros", "duplicar_ferro", "furo_viga", "editar_furo",
                          "faixa_estribos", "editar_faixa_estribos", "mover_fronteira", "impor_bitola", "armadura_lateral", "grampo_manual",
                          "dividir_ferro", "quebrar_ferro", "alterar_dobra", "mover_ponta", "mover_ponta_traspasse", "mover_ferro", "unir_ferros", "escolher_alojamento", "adicionar_grampo", "estribo_pelas_barras",
                          "ferro_em_corte", "barras_em_circulo", "estribo_circular"})
# T.7 (29/11/2026): no detalhe do TQS levado ao editor (`tqs.editor`), as ferramentas só de desenho ficam livres; as
# que mudam o elemento do modelo e refazem o detalhe pelo cálculo (juntar, furo, faixa de estribos, alojamento...)
# continuam travadas, porque o refazer apagaria os ferros do TQS
LIVRES_TQS_NO_EDITOR = frozenset({"ferro_reto", "ferro_generico", "linha_em_ferro", "estribo", "grampo", "faixa",
                                  "editar_ferro", "renumerar", "duplicar_ferro", "dividir_ferro", "quebrar_ferro",
                                  "alterar_dobra", "mover_ponta", "mover_ponta_traspasse", "mover_ferro", "unir_ferros",
                                  "ferro_em_corte", "barras_em_circulo", "estribo_circular"})
BOTOES_FERRO = ("Ferro reto", "Estribo", "Estribo circular", "Grampo", "Ferro genérico", "Faixa",      # P.3d3
                "Tabela de ferros", "Resumo de aço")                                # P.3g2
# id do botão no ribbon → nome da ferramenta (`ferramentas_documento.FERRAMENTAS`)
# aba «Protensão» (W.7, 23/11/2026): id do botão → ferramenta de cabos (`protensao.editor.FERRAMENTAS`)
PROTENSAO_DO_ID = {"prot_eixo": "Eixo", "prot_secao": "Seção", "prot_cota": "Cota", "prot_ancoragem": "Ancoragem",
                   "prot_encontro": "Encontro", "prot_mover_eixo": "Mover eixo", "prot_mover_secao": "Mover seção",
                   "prot_camada": "Mover camada", "prot_curva": "Curva", "prot_apagar": "Apagar",
                   "prot_elevacao": "Elevação do cabo", "prot_trecho": "Trecho reto do cabo"}
FERRAMENTA_DO_ID = {**{k: "Protensão: " + v for k, v in PROTENSAO_DO_ID.items()},"linha": "Linha", "polilinha": "Polilinha", "retangulo": "Retângulo", "hachura": "Hachura", "furo_viga": "Furo na viga", "ler_ferro": "Ler ferro", "tag_ferro": "Tag do ferro", "tag_inteligente": "Tag inteligente", "adicionar_corte": "Adicionar corte", "faixa_estribos": "Faixa de estribos", "armadura_lateral": "Armadura lateral", "ferro_em_corte": "Ferro em corte", "barras_em_circulo": "Barras em círculo", "estribo_circular": "Estribo circular", "editar_faixa_estribos": "Editar faixa de estribos", "mover_fronteira": "Mover fronteira", "editar_furo": "Editar furo", "verificar_furo": "Verificar furo", "juntar_ferros": "Juntar ferros", "agrupar_ferros": "Agrupar ferros", "dividir_ferro": "Dividir ferro", "quebrar_ferro": "Quebrar ferro", "alterar_dobra": "Alterar dobra", "estribo_pelas_barras": "Estribo pelas barras", "mover_ponta": "Mover ponta", "mover_ponta_traspasse": "Mover ponta com traspasse", "mover_ferro": "Mover ferro", "unir_ferros": "Unir ferros", "circulo": "Círculo",
                    "arco": "Arco", "texto": "Texto", "mover": "Mover", "copiar": "Copiar", "rodar": "Rodar",
                    "espelhar": "Espelhar", "escalar": "Escalar", "estender": "Estender", "cotar_ponta": "Cotar ponta do ferro",
                    "ferro_reto": "Ferro reto", "estribo": "Estribo",
                    "grampo": "Grampo", "ferro_generico": "Ferro genérico", "faixa": "Faixa",
                    "tabela_ferros": "Tabela de ferros", "resumo_aco": "Resumo de aço",
                    # anotações do modelador no editor (pedido do Eng. Rodrigo, 23/11/2026)
                    "chamada": "Texto com chamada", "tag": "Tag", "nota": "Nota", "titulo": "Título",
                    "nuvem": "Nuvem de revisão", "nivel_planta": "Nível em planta", "nivel_vista": "Nível em vista",
                    "inclinacao": "Inclinação", "cota_linear": "Cota linear", "cota_alinhada": "Cota alinhada",
                    "cota_continua": "Cota contínua", "cota_angular": "Cota angular", "cota_arco": "Comprimento de arco",
                    "cota_raio": "Cota de raio", "cota_diametro": "Cota de diâmetro",
                    "hachura_contorno": "Hachura por contorno", "hachura_retangulo": "Hachura retangular",
                    "eixo_horizontal": "Eixo horizontal", "eixo_vertical": "Eixo vertical",
                    "eixo_inclinado": "Eixo inclinado", "elipse": "Elipse", "poligono": "Polígono"}
BOTOES_DO_TQS = frozenset({"editor.tornar_editavel_tqs", "editor.liberar_tqs"})
# as que perguntam o texto antes do primeiro clique
PEDEM_TEXTO = ("Nota", "Título")
# desenho à mão: no editor de armaduras vai ao nível «Desenho do usuário»
DESENHO_A_MAO = (*BOTOES_DESENHO, "Hachura", "Texto com chamada", "Tag", "Tag inteligente", "Nota", "Título", "Nuvem de revisão",
                 "Nível em planta", "Nível em vista", "Inclinação", "Cota linear", "Cota alinhada", "Cota contínua",
                 "Cota angular", "Comprimento de arco", "Cota de raio", "Cota de diâmetro", "Hachura por contorno",
                 "Hachura retangular", "Eixo horizontal", "Eixo vertical", "Eixo inclinado", "Elipse", "Polígono")


def ribbon_do_editor(extra=(), tipo_documento: str = "", protendida: bool = False):
    """O ribbon do editor de armaduras (pedido do Eng. Rodrigo, 22/11/2026): abas Armaduras, Desenhar e Modificar,
    e Exibir, com os ícones do app. `extra`: botões a mais da janela ((texto, nome, ação)), no grupo Histórico."""
    from estructo_ui.ribbon import GRANDE, PEQUENO, AbaRibbon, Etapa, GrupoRibbon, ItemRibbon, Ribbon

    def g(id_, rotulo, ic):
        return ItemRibbon(f"editor.{id_}", rotulo, ic, GRANDE)

    def p(id_, rotulo, ic):
        return ItemRibbon(f"editor.{id_}", rotulo, ic, PEQUENO)
    historico = GrupoRibbon("Histórico", (p("selecionar", "Selecionar", "selecionar"),
                                          p("desfazer", "Desfazer", "desfazer"), p("refazer", "Refazer", "refazer"),
                                          *(p(f"extra{k}", t, "ok") for k, (t, _n, _a) in enumerate(extra))))
    armaduras = AbaRibbon("Armaduras", (
        historico,
        GrupoRibbon("Ferros", (g("ferro_reto", "Ferro reto", "ferro_reto"),
                               g("ferro_generico", "Ferro genérico", "ferro_generico"),
                               g("linha_em_ferro", "Linha em ferro", "linha_em_ferro"))),
        GrupoRibbon("Estribos", (g("estribo", "Estribo", "estribo"), g("grampo", "Grampo", "grampo"))),
        GrupoRibbon("Distribuição", (g("faixa", "Faixa", "faixa_ferros"),)),
        GrupoRibbon("Posições", (g("editar_ferro", "Editar ferro", "editar_ferro"),
                                 g("renumerar", "Renumerar", "renumerar"),
                                 g("opcoes_ferro", "Opções do ferro", "opcoes_ferro"),
                                 g("ler_ferro", "Ler ferro", "ler_ferro"),         # Eng. Rodrigo, 23/11/2026
                                 # Eng. Rodrigo, 23/11/2026: juntar (soma as quantidades) e agrupar (a do 1º ferro)
                                 g("juntar_ferros", "Juntar ferros", "juntar_ferros"),
                                 g("agrupar_ferros", "Agrupar", "agrupar_ferros"),
                                 g("duplicar_ferro", "Duplicar ferro", "duplicar_ferro"),      # 23/11/2026
                                 # dois ferros com o traspasse automático (pedido do Eng. Rodrigo, 24/11/2026)
                                 g("quebrar_ferro", "Quebrar ferro", "dividir_ferro"),
                                 # como o grip (com o cobrimento) e até o ponto mais o traspasse (24/11/2026 22h50)
                                 g("mover_ponta", "Mover ponta", "estender"),
                                 g("mover_ponta_traspasse", "Ponta com traspasse", "estender"),
                                 # «Mover» do TQS V26 (VIFM): o ferro inteiro no alinhamento, valor ou ponto (28/11)
                                 g("mover_ferro", "Mover ferro", "mover_ferro"),
                                 # «Altera dobra» do TQS V26: extremidade, «Dobra ? [atual]», «Dobra dupla ? [0]»
                                 g("alterar_dobra", "Alterar dobra", "alterar_dobra"),
                                 # a descrição do ferro com linha de chamada nascendo nele (23/11/2026 19h47)
                                 g("tag_ferro", "TAG", "tag"))),
        GrupoRibbon("Tabelas", (g("tabela_ferros", "Tabela de ferros", "tabela_ferros"),
                                g("resumo_aco", "Resumo de aço", "resumo_aco"),
                                # «(x2)» ao lado do título e a tabela multiplicada (Eng. Rodrigo, 23/11/2026)
                                g("multiplicador", "Multiplicador", "multiplicador"))),
        # grupo do elemento: o pilar troca o alojamento das barras (pedido do Eng. Rodrigo, 23/11/2026)
        # navegar entre os lances e copiar a armadura de um lance para outro (pedido do Eng. Rodrigo, 24/11/2026)
        *((GrupoRibbon("Lances", (g("lance_anterior", "Lance abaixo", "seta_baixo"),
                                  g("proximo_lance", "Lance acima", "seta_cima"),
                                  g("copiar_lance", "Copiar lance", "copiar"))),)
          if tipo_documento == "armadura_pilar" else ()),
        *((GrupoRibbon("Pilar", (g("escolher_alojamento", "Escolher alojamento", "escolher_alojamento"),
                                 # grampo em todas as barras (menos os cantos) ou à mão (Eng. Rodrigo, 22/11/2026)
                                 g("adicionar_grampo", "Adicionar grampo", "adicionar_grampo"),
                                 # «Inserir estribo fechado» do TQS V26 (28/11/2026): escolhendo as barras na seção
                                 g("estribo_pelas_barras", "Estribo pelas barras", "estribo_pelas_barras"),
                                 # ferro em corte com o croqui no lance, distribuição polar e estribo circular (22/11)
                                 g("ferro_em_corte", "Ferro em corte", "ferro_em_corte"),
                                 g("barras_em_circulo", "Barras em círculo", "barras_em_circulo"),
                                 g("estribo_circular", "Estribo circular", "estribo_circular"),
                                 # verificação da seção como está no desenho e a interação N-Mx-My (22/11/2026)
                                 g("verificar_secao", "Verificar seção", "verificar_secao"),
                                 g("efeitos_locais", "Efeitos locais", "efeitos_locais"))),)
          if tipo_documento == "armadura_pilar" else ()),
        # T.5N3d (24/11/2026): pilar, bloco e lajes importados do TQS também ficam travados até serem liberados
        # T.7b (30/12/2026): «Tornar editável» solta os ferros do TQS neste detalhe, sem apagar a armadura importada
        *((GrupoRibbon("TQS", (g("tornar_editavel_tqs", "Tornar editável", "cadeado_aberto"),
                               g("liberar_tqs", "Liberar armadura do TQS", "editar_ferro"),)),)
          if tipo_documento in ("armadura_pilar", "armadura_fundacao", "armadura_laje") else ()),
        # grupo do elemento: a laje liga e desliga armaduras (vigotas na treliçada), faixas e diagramas da grelha, na
        # direção escolhida, e edita as faixas de esforços (pedidos do Eng. Rodrigo, 22/11/2026, editor de lajes do TQS)
        *((GrupoRibbon("Visualizar", (g("ver_armaduras", "Armaduras", "ver_armaduras"),
                                      g("ver_faixas", "Faixas", "ver_faixas"),
                                      g("ver_diagramas", "Diagramas", "ver_diagramas"),
                                      # só os extremos de cada alinhamento da grelha (23/11/2026)
                                      p("maximo_minimo", "Máximo/mínimo", "ver_diagramas"),
                                      g("momentos_positivos", "Momentos positivos", "momentos_positivos"),
                                      g("momentos_negativos", "Momentos negativos", "momentos_negativos"),
                                      p("direcao_x", "Barras em x", "direcao_x"),
                                      p("direcao_y", "Barras em y", "direcao_y"))),
           # ferramentas de armadura da planta de lajes (22/11/2026): dividir (com traspasse) e unir barras alinhadas
           GrupoRibbon("Barras", (g("cotar_ponta", "Cotar ponta", "cota_alinhada"),     # D-516 (24/11/2026)
                                  g("dividir_ferro", "Dividir ferro", "dividir_ferro"),
                                  g("unir_ferros", "Unir ferros", "unir_ferros"))),
           GrupoRibbon("Faixas", (g("explodir_faixa", "Explodir", "explodir_faixa"),
                                  g("juntar_faixas", "Juntar faixas", "juntar_faixas"),
                                  g("cortar_faixa", "Cortar faixa", "cortar_faixa"),
                                  g("restaurar_faixas", "Restaurar", "restaurar_faixas"),
                                  g("propriedades_faixa", "Propriedades", "propriedades_faixa"))),
           # P.6d3 (D-159, opção A): a punção do CalcPunc aberta pelo pilar sob a laje
           GrupoRibbon("Punção", (g("puncao_pilar", "Punção no pilar", "laje_ponto_interno"),)))
          if tipo_documento == "armadura_laje" else ()),
    ))
    # pedido do Eng. Rodrigo (23/11/2026): as ferramentas de texto, linhas, hachuras, cotas e eixos do modelador também
    # no editor de armaduras, com os mesmos ícones da aba Desenho do modelador
    desenhar = AbaRibbon("Desenhar", (
        historico,
        GrupoRibbon("Linhas", (g("linha", "Linha", "linha"), g("polilinha", "Polilinha", "polilinha"),
                               g("retangulo", "Retângulo", "retangulo"), p("poligono", "Polígono", "poligono"))),
        GrupoRibbon("Curvas", (g("circulo", "Círculo", "circulo"), g("arco", "Arco", "arco"),
                               p("elipse", "Elipse", "elipse"))),
        GrupoRibbon("Preencher", (g("hachura", "Hachura", "hachura"),
                                  p("hachura_contorno", "Por contorno", "hachura"),
                                  p("hachura_retangulo", "Retangular", "hachura_retangulo"))),
        GrupoRibbon("Anotações", (g("texto", "Texto", "texto"), g("chamada", "Texto com chamada", "chamada"),
                                  g("tag", "Tag", "tag"),
                                  # CD.2 (Eng. Rodrigo, 04/12/2026): reconhece o pilar, a viga, a laje ou o ferro clicado
                                  g("tag_inteligente", "Tag inteligente", "tag_inteligente"),
                                  p("nota", "Nota", "nota"), p("titulo", "Título", "titulo_planta"),
                                  p("nuvem", "Nuvem", "nuvem"))),
        GrupoRibbon("Símbolos", (p("nivel_planta", "Nível em planta", "nivel"),
                                 p("nivel_vista", "Nível em vista", "nivel_vista"),
                                 p("inclinacao", "Inclinação", "inclinacao"))),
        GrupoRibbon("Cotas", (g("cota_linear", "Linear", "cota_linear"), p("cota_alinhada", "Alinhada", "cota_alinhada"),
                              p("cota_continua", "Contínua", "cota_continua"),
                              p("cota_angular", "Angular", "cota_angular"), p("cota_arco", "Arco", "cota_arco"),
                              p("cota_raio", "Raio", "cota_raio"), p("cota_diametro", "Diâmetro", "cota_diametro"))),
        GrupoRibbon("Eixos", (p("eixo_horizontal", "Horizontal", "inserir_eixo"),
                              p("eixo_vertical", "Vertical", "inserir_eixo"),
                              p("eixo_inclinado", "Inclinado", "inserir_eixo"))),
    ))
    modificar = AbaRibbon("Modificar", (
        historico,
        GrupoRibbon("Posição", (g("mover", "Mover", "mover"), g("copiar", "Copiar", "copiar"),
                                g("rodar", "Rodar", "rodar"))),
        GrupoRibbon("Forma", (g("espelhar", "Espelhar", "espelhar"), g("escalar", "Escalar", "escalar"),
                              # do modelador no editor (pedido do Eng. Rodrigo, 24/11/2026)
                              g("estender", "Estender", "estender"))),
        GrupoRibbon("Seleção", (g("apagar", "Apagar", "apagar"),
                                g("semelhantes", "Selecionar semelhantes", "semelhantes"))),
        GrupoRibbon("Biblioteca", (g("detalhe_tipico", "Detalhe típico", "detalhe_tipico"),)),
    ))
    exibir = AbaRibbon("Exibir", (
        GrupoRibbon("Vista", (g("enquadrar", "Enquadrar", "enquadrar"),)),
        GrupoRibbon("Níveis", (g("quadro_niveis", "Níveis", "camadas"),
                               g("novo_nivel", "Novo nível", "nivel"), g("renomear_nivel", "Renomear", "texto"),
                               g("apagar_nivel", "Apagar nível", "apagar"),
                               p("levar_ao_nivel", "Levar ao nível", "camadas"))),
    ))
    # aba própria da viga (13/12/2026): o grupo «Viga» (furos, faixas, bitolas) saía recolhido no fim da aba Armaduras;
    # aqui ele e o grupo «Calculadoras» ficam abertos, de fácil acesso como as abas do editor de vigas do TQS
    viga = (AbaRibbon("Viga", (
        # V.8a (Eng. Rodrigo, 18/11/2026): os diagramas junto do detalhe; a protendida tem os dela na aba Protensão
        *(() if protendida else (GrupoRibbon("Esforços", (g("diagramas_viga", "Diagramas", "ver_diagramas"),)),)),
        # grupo do elemento: a viga insere e calcula furos (pedido do Eng. Rodrigo, 22/11/2026)
        GrupoRibbon("Viga", (g("furo_viga", "Inserir furo", "furo_viga"),
                             g("editar_furo", "Editar furo", "editar_furo"),
                             g("verificar_furo", "Verificar furo", "verificar_furo"),
                             g("adicionar_corte", "Adicionar corte", "adicionar_corte"),
                             # faixas de estribos (pedido do Eng. Rodrigo, 23/11/2026)
                             g("faixa_estribos", "Faixa de estribos", "faixa_estribos"),
                             g("editar_faixa_estribos", "Editar faixa", "editar_faixa_estribos"),
                             # VIEMF do TQS V26: a fronteira entre duas faixas (pedido do Eng. Rodrigo, 28/11/2026)
                             g("mover_fronteira", "Mover fronteira", "mover_fronteira"),
                             # janela «Imposição de bitolas» do TQS V26: φ por apoio e por vão, reprocessa (28/11)
                             g("impor_bitola", "Impor bitola", "impor_bitola"),
                             # pele no trecho escolhido (pedido do Eng. Rodrigo, 23/11/2026)
                             g("armadura_lateral", "Armadura lateral", "armadura_lateral"),
                             # T.5N2b: a armadura importada do TQS fica travada até ser liberada (24/11/2026)
                             g("tornar_editavel_tqs", "Tornar editável", "cadeado_aberto"),      # T.7b
                             g("liberar_tqs", "Liberar armadura do TQS", "editar_ferro"))),
        # atalhos às calculadoras com a seção da viga, de fácil acesso como no editor de vigas do TQS (grupo
        # «Calculadoras» da aba Geral do EAG; pedido do Eng. Rodrigo, 13/12/2026); as calculadoras são as nossas
        GrupoRibbon("Calculadoras", (g("calc_viga", "Flexão, cortante e torção", "viga"),
                                     g("calc_flexao_composta", "Flexão composta", "verificar_secao"),
                                     g("calc_furo", "Furo em viga", "furo_viga"),
                                     *((g("calc_protendida", "Viga protendida", "cabos"),) if protendida else ()))),
    )),) if tipo_documento == "armadura_viga" else ()
    abas = (armaduras, *viga, desenhar, modificar)
    if protendida:                     # viga protendida (pedido do Eng. Rodrigo, 23/11/2026): ferramentas de cabos
        abas += (AbaRibbon("Protensão", (
            historico,
            # pedido do Eng. Rodrigo (11/12/2026): gera na hora a elevação, o detalhe e o 3D dos cabos desta viga
            GrupoRibbon("Gerar", (g("prot_gerar_cabos", "Gerar elevação e detalhamento dos cabos",
                                    "gerar_cabos_detalhe"),)),
            GrupoRibbon("Cabo médio", (g("prot_elevacao", "Elevação do cabo", "prot_elevacao"),
                                       g("prot_trecho", "Trecho reto", "prot_trecho"),
                                       g("prot_restaurar_cabo", "Restaurar cabo", "restaurar"))),
            GrupoRibbon("Eixos e seções", (g("prot_eixo", "Eixo", "inserir_eixo"),
                                           g("prot_mover_eixo", "Mover eixo", "mover"),
                                           g("prot_secao", "Seção", "secoes"),
                                           g("prot_secoes_eixos", "Gerar seções nos eixos", "secoes"),
                                           g("prot_mover_secao", "Mover seção", "mover"),
                                           g("prot_cota", "Cota", "cota_alinhada"))),
            GrupoRibbon("Ancoragens", (g("prot_ancoragem", "Ativa/passiva", "prot_ancoragem"),
                                       g("prot_camada", "Mover camada", "prot_camada"),
                                       g("prot_encontro", "Encontro", "prot_encontro"),
                                       g("prot_curva", "Curva", "prot_curva"))),
            GrupoRibbon("Detalhe", (g("prot_apagar", "Apagar", "apagar"),
                                    g("prot_restaurar_detalhe", "Restaurar detalhe", "restaurar_faixas"),
                                    g("prot_diagramas", "Diagramas", "ver_diagramas"))),
        )),)
    return Ribbon((Etapa(1, "Editor", "armaduras", abas),), exibir, ())


OPCOES_FERRO = ("bitola", "aco", "marca", "quantidade", "gancho_inicio", "gancho_fim", "lado", "gancho", "espacamento",
                "pino")


from estructo_ui.folha.capturas_editor import CapturasEditor  # noqa: E402
from estructo_ui.folha.edicao_laje import EdicaoLaje  # noqa: E402



LARGURA_BARRA_LATERAL = 300     # px: propriedades e conferência, fixa (23/11/2026)

# pedidos do editor que mudam o elemento do modelo e refazem o detalhe (aplicados sem fechar a janela, 24/11/2026)
SO_LONGITUDINAL = ("Na viga, só as barras longitudinais se duplicam ou se juntam assim; estribos e armadura lateral mudam nos "
                   "comandos deles")
PEDIDOS_AO_MODELO = ("tipo_estribo_pedido", "liberar_tqs_pedido", "tornar_editavel_tqs_pedido", "juntar_pedido", "edicao_do_pedido", "furo_pedido",
                     "alojamento_pedido", "copiar_lance_pedido", "grampo_pedido", "corte_pedido",
                     "protensao_pedido", "furo_editado_pedido", "bloco_armadura_pedido", "bitolas_pedido")


class EdicaoDocumento(CapturasEditor, EdicaoLaje):
    """Mixin de um QDialog com `self.vista` (VistaDocumento). `montar_edicao` põe as barras no layout da janela."""
    TITULO_CONFIRMAR = "Editor de detalhe"
    # o que outro editor troca (MET.30: o das peças metálicas): botão do ribbon → ferramenta, e o painel de propriedades
    ferramentas_do_ribbon = FERRAMENTA_DO_ID

    def criar_ribbon(self, extra):
        doc = getattr(self.vista, "doc", None)
        return ribbon_do_editor(extra, getattr(doc, "tipo", ""), protendida=isinstance(getattr(doc, "aplicacao", None), dict) and "protensao" in doc.aplicacao)

    def acoes_proprias(self) -> dict:
        return {}

    def criar_propriedades(self):
        from estructo_ui.folha.propriedades_editor import PainelPropriedades
        return PainelPropriedades(self.vista, self)

    def preparar_documento_no_editor(self) -> None:
        """O documento recém-posto na vista fica como o editor de armaduras abre: só os níveis dos ferros e o da
        distribuição destravados, o nível «Desenho do usuário» criado. Vale ao abrir e a cada troca de detalhe na
        mesma janela (revisão de 27/11/2026: depois da troca, contorno, cotas e título ficavam soltos)."""
        cd.aplicar(self.vista.doc, cd.travar_niveis_do_editor(self.vista.doc))
        self.vista.so_armaduras = any(o.ferro is not None for o in self.vista.doc.objetos)

    def montar_edicao(self, coluna: QVBoxLayout, topo: QHBoxLayout, extra_desfazer=()) -> None:
        """Níveis no fim de `topo`; depois, em `coluna`: ferramentas, ferros, o desenho com a conferência ao lado,
        o pedido do comando e a mensagem. `self.vista` já existe."""
        # pedido do Eng. Rodrigo (23/11/2026): ao abrir, só os níveis dos ferros e o da distribuição ficam destravados;
        # os travados mantêm as cores (não esmaecem), o editor de armaduras mostra o desenho como ele é
        self.preparar_documento_no_editor()
        self.vista.esmaecer_travados = False
        self.vista.ao_apagar = self.apagar_na_viga            # 24/11/2026: apagar e inserir mudam a seção da viga
        self.vista.ao_menu = self.acao_do_menu                # botão direito com ferros selecionados (24/11/2026)
        self.vista.ao_criar = self.inserir_na_viga
        self.vista.redesenhar()
        # pedido do Eng. Rodrigo (23/11/2026 19h43): no editor de armaduras o desenho à mão já vai sozinho ao nível
        # «Desenho do usuário», então a escolha do nível sai da linha de cima e fica no quadro «Níveis» (aba Exibir),
        # que mostra, esconde e trava um nível inteiro; o nível de um objeto se troca nas propriedades
        from PySide6.QtWidgets import QFrame as _QFrame
        self.quadro_niveis = _QFrame(self, Qt.WindowType.Popup) if self.vista.so_armaduras else None
        linha_niveis = QHBoxLayout(self.quadro_niveis) if self.quadro_niveis is not None else topo
        if self.quadro_niveis is not None:
            self.quadro_niveis.setObjectName("quadroNiveis")
            self.quadro_niveis.setFrameShape(_QFrame.Shape.StyledPanel)
        linha_niveis.addWidget(QLabel("Nível"))
        self.nivel = QComboBox()
        self.nivel.setObjectName("nivelCorrente")
        self.nivel.setToolTip("Nível em que as ferramentas desenham")
        self.nivel.setMinimumWidth(260)
        self.nivel.currentIndexChanged.connect(self._trocar_nivel)
        linha_niveis.addWidget(self.nivel)
        # P.2b2: níveis por comando de documento (desfazer)
        self.ver_nivel = QCheckBox("Visível")
        self.ver_nivel.setObjectName("nivelVisivel")
        self.ver_nivel.clicked.connect(lambda v: self._comando_nivel(cd.definir_nivel, visivel=v))
        self.travar_nivel = QCheckBox("Travado")
        self.travar_nivel.setObjectName("nivelTravado")
        self.travar_nivel.clicked.connect(lambda v: self._comando_nivel(cd.definir_nivel, travado=v))
        linha_niveis.addWidget(self.ver_nivel)
        linha_niveis.addWidget(self.travar_nivel)
        topo.addStretch(1)
        coluna.addLayout(topo)
        # pedido do Eng. Rodrigo (22/11/2026): grade de ferramentas em cima, em abas com ícones (o ribbon do app)
        self.opcoes_ferro = {"bitola": 10.0, "aco": "50A", "marca": None, "quantidade": 1, "gancho_inicio": None,
                             "gancho_fim": None, "lado": 1, "gancho": 135, "espacamento": 0.15, "pino": None,
                             "traspasse_cm": None}
        self.ribbon = self.criar_ribbon(extra_desfazer)
        self.ribbon.setObjectName("ribbonEditorArmaduras")
        if "Protensão" in self.ribbon.nomes_das_abas():      # a viga protendida abre na aba dos cabos (23/11/2026)
            self.ribbon.setCurrentIndex(self.ribbon.nomes_das_abas().index("Protensão"))
        self.mostrar_botoes_do_tqs()
        coluna.addWidget(self.ribbon)
        self.botoes: dict[str, QToolButton] = {}
        self.grupo = QButtonGroup(self)
        self.grupo.setExclusive(True)
        acoes = {"selecionar": lambda: self.vista.ativar_selecionar(),
                 "desfazer": lambda: self.vista.desfazer(), "refazer": lambda: self.vista.refazer(),
                 "enquadrar": lambda: self.vista.enquadrar(),
                 "novo_nivel": self.novo_nivel, "renomear_nivel": self.renomear_nivel,
                 "quadro_niveis": self.mostrar_quadro_niveis,
                 "apagar_nivel": lambda: self._comando_nivel(cd.apagar_nivel), "levar_ao_nivel": self.levar_ao_nivel,
                 "linha_em_ferro": self.linha_em_ferro, "renumerar": self.renumerar_ferros,
                 "opcoes_ferro": self.escolher_opcoes_ferro, "editar_ferro": self.editar_ferro_selecionado,
                 "escolher_alojamento": self.escolher_alojamento, "adicionar_grampo": self.adicionar_grampo,
                 "estribo_pelas_barras": self.inserir_estribo_pelas_barras,
                 "lance_anterior": lambda: self.navegar_lance(-1), "proximo_lance": lambda: self.navegar_lance(+1),
                 "copiar_lance": self.copiar_lance,
                 "apagar": self.apagar_selecao, "semelhantes": self.selecionar_semelhantes,
                 "detalhe_tipico": self.inserir_detalhe_tipico,
                 "verificar_secao": self.verificar_secao, "efeitos_locais": self.efeitos_locais,
                 "multiplicador": self.pedir_multiplicador, "duplicar_ferro": self.duplicar_ferro_selecionado,
                 "impor_bitola": self.impor_bitola, "diagramas_viga": self.alternar_diagramas_da_viga,
                 "calc_viga": lambda: self.abrir_calculadora_da_viga("viga"),
                 "calc_furo": lambda: self.abrir_calculadora_da_viga("furo"),
                 "calc_flexao_composta": lambda: self.abrir_calculadora_da_viga("flexao_composta"),
                 "calc_protendida": lambda: self.abrir_calculadora_da_viga("protendida"),
                 **self.acoes_laje(),
                 "prot_restaurar_cabo": lambda: self.pedir_protensao({"tipo": "restaurar_cabo"}),
                 "prot_restaurar_detalhe": lambda: self.pedir_protensao({"tipo": "restaurar_detalhe"}),
                 "prot_secoes_eixos": lambda: self.pedir_protensao({"tipo": "secoes_eixos"}),
                 "prot_gerar_cabos": self.gerar_cabos_da_viga,
                 "prot_diagramas": self.diagramas_da_protendida,
                 **{f"extra{k}": acao for k, (_t, _n, acao) in enumerate(extra_desfazer)}, **self.acoes_proprias()}
        nomes_antigos = {"desfazer": "desfazerDetalhe", "refazer": "refazerDetalhe", "enquadrar": "enquadrarDetalhe",
                         "novo_nivel": "novoNivel", "renomear_nivel": "renomearNivel", "apagar_nivel": "apagarNivel",
                         "levar_ao_nivel": "levarAoNivel", "linha_em_ferro": "linhaEmFerro",
                         "renumerar": "renumerarFerros", "opcoes_ferro": "opcoesFerro", "editar_ferro": "editarFerro",
                         **{f"extra{k}": n for k, (_t, n, _a) in enumerate(extra_desfazer)}}
        for chave, botao in self.ribbon.botoes.items():
            local = chave.split(".", 1)[1]
            if local == "diagramas_viga":
                botao.setCheckable(True)
                botao.setToolTip("Mostra embaixo do detalhe, no mesmo x, a As adotada × pedida e os esforços da viga")
            if local == "selecionar" or local in self.ferramentas_do_ribbon:
                botao.setCheckable(True)
                self.grupo.addButton(botao)
            if local == "selecionar":
                botao.setObjectName("ferramentaSelecionar")
                botao.setChecked(True)
                self.botao_selecionar = botao
            elif local in self.ferramentas_do_ribbon:
                nome = self.ferramentas_do_ribbon[local]
                botao.setObjectName("ferramenta" + nome.replace(" ", "").replace("é", "e"))
                self.botoes[nome] = botao
            elif local in nomes_antigos:
                botao.setObjectName(nomes_antigos[local])
        self.ribbon.comandoAcionado.connect(lambda chave: self._acionar(chave, acoes))
        if getattr(self.vista.doc, "tipo", "") == "armadura_laje":
            self._iniciar_laje()
        self._iniciar_painel_bloco()

        self.vista.documentoMudou.connect(self._listar_niveis)
        self.vista.ferroDuploClique.connect(
            lambda *a: self.avisar_trava_tqs() if self.trava_tqs("editar_ferro") else self.editar_forma_ferro(*a))
        self.vista.textoDuploClique.connect(self.editar_texto)
        self.vista.tituloDuploClique.connect(self.editar_titulo)
        self.vista.duplicarPedido.connect(
            lambda *a: self.avisar_trava_tqs() if self.trava_tqs("duplicar_ferro") else self.duplicar_ferro(*a))
        self.vista.pedidoMudou.connect(self._mostrar_pedido)
        self.vista.comandoRecusado.connect(lambda m: self.mensagem.setText(m))
        # P.3g3: conferência contínua dos ferros ao lado do desenho, refeita a cada mudança do documento
        meio = QHBoxLayout()
        self.diagramas = None
        if getattr(self.vista.doc, "tipo", "") == "armadura_viga":       # V.8a: o detalhe em cima, os diagramas embaixo
            self.divisao = QSplitter(Qt.Orientation.Vertical)
            self.divisao.setObjectName("divisaoDoDetalhe")
            self.divisao.setChildrenCollapsible(False)
            self.divisao.addWidget(self.vista)
            meio.addWidget(self.divisao, 1)
        else:
            meio.addWidget(self.vista, 1)
        # a barra lateral com largura constante, com ou sem algo selecionado (pedido do Eng. Rodrigo, 23/11/2026 19h39)
        from PySide6.QtWidgets import QWidget as _QWidget
        self.barra_lateral = _QWidget()
        self.barra_lateral.setObjectName("barraLateralEditor")
        self.barra_lateral.setFixedWidth(LARGURA_BARRA_LATERAL)
        lateral = QVBoxLayout(self.barra_lateral)
        lateral.setContentsMargins(0, 0, 0, 0)
        # pedido do Eng. Rodrigo (23/11/2026): as propriedades do selecionado na barra lateral, editáveis na hora
        self.propriedades = self.criar_propriedades()
        lateral.addWidget(self.propriedades)
        # P.15d2: armadura adotada × calculada por posição, refeita a cada edição; some sem exigência guardada
        from estructo_ui.janelas.conferencia_armadura import TabelaConferencia
        self.titulo_adotada = QLabel("Adotada × calculada")
        self.titulo_adotada.setObjectName("tituloAdotadaCalculada")
        self.titulo_adotada.setWordWrap(True)
        self.tabela_adotada = TabelaConferencia(compacta=True)
        lateral.addWidget(self.titulo_adotada)
        lateral.addWidget(self.tabela_adotada)
        self.titulo_conferencia = QLabel("Conferência")
        self.titulo_conferencia.setObjectName("tituloConferencia")
        lateral.addWidget(self.titulo_conferencia)
        self.conferencia = QListWidget()
        self.conferencia.setObjectName("conferenciaFerros")
        self.conferencia.setWordWrap(True)
        self.conferencia.itemClicked.connect(self._selecionar_aviso)
        lateral.addWidget(self.conferencia, 1)
        meio.addWidget(self.barra_lateral)
        coluna.addLayout(meio, 1)
        self.vista.documentoMudou.connect(self._conferir)

        self.pedido = QLabel("Selecionar")
        self.pedido.setObjectName("pedidoComando")
        # 06/12/2026 (Eng. Rodrigo): o pedido longo de um comando não alarga a janela; o que não cabe sai cortado
        self.pedido.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.pedido.setMinimumWidth(1)
        # pedido do comando à esquerda e as capturas do modelador à direita (Eng. Rodrigo, 23/11/2026)
        linha_pedido = QHBoxLayout()
        linha_pedido.addWidget(self.pedido, 1)
        self.montar_escala(linha_pedido)
        self.montar_capturas(linha_pedido)
        coluna.addLayout(linha_pedido)
        self.mensagem = QLabel("")
        self.mensagem.setObjectName("mensagemEditorDetalhe")
        self.mensagem.setWordWrap(True)
        coluna.addWidget(self.mensagem)
        self.liberar_tqs_pedido = False
        self.tornar_editavel_tqs_pedido = False
        self.avisar_tqs_ao_abrir()

    def avisar_tqs_ao_abrir(self) -> None:
        """Ao abrir o detalhe do TQS e depois de «Tornar editável»: o que ficou livre, o travado e o que conferir."""
        if not (self.armadura_tqs() and self.levado_ao_editor()):
            self.avisar_trava_tqs()
            return
        te = self.vista.doc.tqs_editor

        def lista(chave):
            return ", ".join(f"N{n}" for n in te.get(chave, []))
        texto = (f"Detalhe do TQS no editor: {lista('posicoes')} com origem «importado do TQS», ferros livres; o "
                 "Processar não refaz este detalhe")
        if te.get("travadas"):
            texto += f". Travadas (divergem da tabela do TQS): {lista('travadas')}"
        if te.get("divergentes"):
            texto += f". Conferir (divergem da tabela do TQS): {lista('divergentes')}"
        if te.get("sem_tabela"):
            texto += ". Sem a tabela de ferros do TQS para conferir"
        self.mensagem.setText(texto)

    def _iniciar_painel_bloco(self) -> None:
        """Aba «Armadura longitudinal» do bloco (TQS V26, 28/11/2026; D-723): só no detalhe que traz os campos do
        painel (`aplicacao["longitudinal"]`, arranjo de 2 estacas). Abre nela, como o editor de blocos do TQS."""
        self.painel_bloco = None
        app = getattr(self.vista.doc, "aplicacao", None)
        if not isinstance(app, dict) or not app.get("longitudinal") or not app.get("bloco_id"):
            return
        from estructo.fundacoes.blocos import painel_longitudinal as pl
        from estructo_ui.folha.painel_bloco import PainelLongitudinalBloco
        self.painel_bloco = PainelLongitudinalBloco([pl.de_dict(d) for d in app["longitudinal"]])
        self.painel_bloco.pedido.connect(self.armadura_longitudinal_bloco)
        indice = self.ribbon.addTab(self.painel_bloco, "Armadura longitudinal")
        self.ribbon.setCurrentIndex(indice)

    def armadura_longitudinal_bloco(self, impostas: dict) -> bool:
        """Campo do painel trocado: o pedido vai ao modelo (`BlocoEstacas.armadura_editor`) e o detalhe se refaz
        inteiro, nesta janela. A armadura importada do TQS fica travada."""
        if self.armadura_tqs():
            self.avisar_trava_tqs()
            return False
        self.bloco_armadura_pedido = (self.vista.doc.aplicacao["bloco_id"], impostas)
        self.pedir_ao_modelo()
        return True

    def armadura_tqs(self) -> dict:
        """A armadura importada do TQS do elemento do detalhe (viga T.5N2b; pilar, bloco e lajes T.5N3d); vazio se a
        armação é a do Estructo."""
        from estructo.tqs.trava import armadura_do_detalhe
        achada = armadura_do_detalhe(getattr(self, "edificio", None), self.vista.doc)
        return achada.dados if achada is not None else {}

    def mostrar_botoes_do_tqs(self) -> None:
        """MA.4: «Tornar editável» e «Liberar armadura do TQS» só à vista no detalhe importado; muda com o detalhe da janela."""
        if getattr(self.vista, "doc", None) is not None:
            self.ribbon.definir_fora_do_tipo(frozenset() if self.armadura_tqs() else BOTOES_DO_TQS)

    def levado_ao_editor(self) -> bool:
        """T.7: o detalhe do TQS foi levado ao editor (as posições conferidas são ferros livres)."""
        from estructo.tqs.editor import levado
        return levado(self.vista.doc)

    def trava_tqs(self, local: str | None = None) -> bool:
        """A ferramenta `local` (id do ribbon) recusa por causa da armadura do TQS: o detalhe importado travado inteiro
        (T.5N2b) ou, levado ao editor (T.7), a ferramenta que refaz o detalhe pelo cálculo."""
        if not self.armadura_tqs():
            return False
        return not (self.levado_ao_editor() and local in LIVRES_TQS_NO_EDITOR)

    def avisar_trava_tqs(self) -> None:
        tqs = self.armadura_tqs()
        if tqs and self.levado_ao_editor():
            travadas = ", ".join(f"N{n}" for n in self.vista.doc.tqs_editor.get("travadas", []))
            self.mensagem.setText("Detalhe do TQS no editor: esta ferramenta refaria o detalhe pelo cálculo e apagaria "
                                  "os ferros do TQS" + (f"; posições travadas (divergem da tabela do TQS): {travadas}"
                                                        if travadas else ""))
        elif tqs:
            self.mensagem.setText(f"Armadura importada do TQS ({tqs.get('arquivo') or 'DWG'}): travada. "
                                  "«Tornar editável» solta os ferros para editar neste detalhe; "
                                  "«Liberar armadura do TQS» volta à armação calculada pelo Estructo.")

    def tornar_editavel_tqs(self) -> bool:
        """«Tornar editável» (T.7b): os ferros do TQS deste detalhe viram ferros comuns do editor, todos, sem apagar a
        armadura importada nem refazer o desenho (`tqs.editor.preparar`, um desfazer)."""
        if not self.armadura_tqs():
            self.mensagem.setText("Este detalhe não tem armadura importada do TQS")
            return False
        if self.levado_ao_editor() and not self.vista.doc.tqs_editor.get("travadas"):
            self.avisar_tqs_ao_abrir()
            return False
        self.tornar_editavel_tqs_pedido = True
        self.pedir_ao_modelo()
        return True

    def liberar_tqs(self) -> bool:
        """«Liberar armadura do TQS»: quem abriu o editor apaga a armadura importada do elemento (com desfazer) e
        refaz o detalhe pelo cálculo."""
        if not self.armadura_tqs():
            self.mensagem.setText("Este detalhe não tem armadura importada do TQS")
            return False
        self.liberar_tqs_pedido = True
        self.pedir_ao_modelo()
        return True

    def _acionar(self, chave: str, acoes: dict) -> None:
        local = chave.split(".", 1)[1]
        if local in TRAVADOS_TQS and self.trava_tqs(local):
            self.avisar_trava_tqs()
            return
        if local == "tornar_editavel_tqs":
            self.tornar_editavel_tqs()
            return
        if local == "liberar_tqs":
            self.liberar_tqs()
            return
        if local in self.ferramentas_do_ribbon:
            self.usar(self.ferramentas_do_ribbon[local])
        elif local in acoes:
            acoes[local]()

    def pedir_multiplicador(self) -> bool:
        """«Multiplicador» do ribbon: quantas vezes o detalhe vale; «(xN)» ao lado do título e a tabela vezes N."""
        from PySide6.QtWidgets import QInputDialog
        n, ok = QInputDialog.getInt(self, "Multiplicador", "Quantas vezes o detalhe se repete (1 tira o texto):",
                                    int(getattr(self.vista.doc, "multiplicador", 1) or 1), 1, 999)
        return bool(ok) and self.vista.comando_documento(cd.definir_multiplicador, int(n))

    def editar_texto(self, ident: str) -> bool:
        """Duplo clique num texto: troca o texto (o multiplicador «(xN)» muda a tabela junto)."""
        o = next((x for x in self.vista.doc.objetos if x.id == ident), None)
        if o is None or o.anotacao is None:
            return False
        if fe.bitola_do_texto(o.anotacao.texto) is not None:
            return self.editar_bitola_do_texto(o)
        novo = self.perguntar_texto("Editar texto", o.anotacao.texto)
        if novo is None or not novo.strip() or novo == o.anotacao.texto:
            return False
        return self.vista.comando_documento(cd.editar_anotacao, ident, texto=novo)

    def editar_bitola_do_texto(self, o) -> bool:
        """Duplo clique na bitola de um ferro («ø 16», pedido do Eng. Rodrigo, 24/11/2026): só a lista das bitolas
        reais, nunca um valor digitado. O ferro do conjunto do texto troca de bitola (na viga calculada, a barra da
        armação, e o detalhe se refaz com os cortes) e o texto acompanha."""
        atual = fe.bitola_do_texto(o.anotacao.texto)
        ferro = self._ferro_do_texto(o)
        try:
            lista = sorted(set(fe.bitolas_disponiveis(getattr(self, "edificio", None))) | {float(atual)})
        except Exception:                                        # noqa: BLE001 - critério ausente: o catálogo
            lista = sorted(set(fe.BITOLAS["50A"]) | {5.0, float(atual)})
        nova = self.perguntar_bitola(lista, float(atual))
        if nova is None or abs(nova - atual) < 1e-9:
            return False
        if ferro is not None:
            aco = fe.aco_da_bitola(nova, ferro.ferro.aco)
            feito = self.vista.comando_documento(cd.editar_forma_ferro, ferro.id, bitola=nova, aco=aco)
            if not feito or getattr(self, "juntar_pedido", None):
                return feito                                     # a viga calculada se refaz pelo cálculo
        texto = fe.texto_com_bitola(o.anotacao.texto, nova)
        alvo = next((x for x in self.vista.doc.objetos if x.id == o.id), None)
        if alvo is None or alvo.anotacao is None or alvo.anotacao.texto == texto:
            return True
        return self.vista.comando_documento(cd.editar_anotacao, o.id, texto=texto)

    def _ferro_do_texto(self, o):
        """O ferro do conjunto do texto (o croqui da posição), ou None."""
        chaves = cd.chaves_do_conjunto(o)
        if not chaves:
            return None
        ferros = [x for x in self.vista.doc.objetos if x.ferro is not None and cd.chaves_do_conjunto(x) & chaves]
        return ferros[0] if len(ferros) == 1 else None

    def perguntar_bitola(self, lista, atual: float) -> float | None:
        rotulos = [f"ø {b:g}" for b in lista]
        k = min(range(len(lista)), key=lambda i: abs(lista[i] - atual))
        t, ok = QInputDialog.getItem(self, "Bitola", "Bitola (mm):", rotulos, k, False)
        return lista[rotulos.index(t)] if ok and t in rotulos else None

    def montar_escala(self, linha) -> None:
        """Escala do detalhe em edição, como a caixa 1:N do rodapé do modelador (pedido do Eng. Rodrigo, 23/11/2026):
        da lista ou digitada (1:N e Enter); muda a escala do documento (`definir_escala`, com desfazer), os textos
        acompanham e ela vai para a prancha."""
        from PySide6.QtWidgets import QComboBox
        from estructo import planta as pl
        self.combo_escala = QComboBox()
        self.combo_escala.setObjectName("editorEscala")
        self.combo_escala.setEditable(True)
        self.combo_escala.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        self.combo_escala.setToolTip("Escala do detalhe (do desenho impresso): os textos, as cotas e os símbolos "
                                     "acompanham, e a prancha recebe o detalhe nela. Escolha da lista ou digite 1:N "
                                     "e Enter.")
        self.combo_escala.addItems([pl.texto_da_escala(n) for n in pl.ESCALAS])
        self.combo_escala.setMinimumContentsLength(7)
        self.combo_escala.activated.connect(lambda i: self.trocar_escala(pl.ESCALAS[i]))
        self.combo_escala.lineEdit().returnPressed.connect(
            lambda: self.trocar_escala(pl.ler_escala(self.combo_escala.currentText())))
        self.vista.escalaMudou.connect(lambda _n: self._mostrar_escala_do_detalhe())
        self._mostrar_escala_do_detalhe()
        linha.addWidget(QLabel("Escala"))
        linha.addWidget(self.combo_escala)

    def _mostrar_escala_do_detalhe(self) -> None:
        from estructo import planta as pl
        self.combo_escala.blockSignals(True)
        self.combo_escala.setCurrentIndex(-1)
        self.combo_escala.setEditText(pl.texto_da_escala(self.vista.doc.escala))
        self.combo_escala.blockSignals(False)

    # MET.28b: `refazer_na_escala(doc, n) -> documento | None` da estrutura metálica: sem edição, o desenho é refeito, com os textos, as cotas, as
    # etiquetas e os símbolos do mesmo tamanho no papel. Com edição, a peça muda de tamanho e os textos acompanham (`definir_escala`)
    refazer_na_escala = None
    refeitos: tuple = ()

    def _refeito_na_escala(self, n: int):
        doc = self.vista.doc
        sem_edicao = doc.objetos == self.original.objetos or self.so_a_escala() is not None
        return self.refazer_na_escala(self.original, n) if sem_edicao and n != doc.escala else None

    def _com_a_edicao(self):
        from estructo.aplicacoes import metalica_escala as ms
        return ms.com_a_edicao if ms.tem_escala(self.vista.doc) else cd.definir_escala

    def _por_o_refeito(self, novo) -> bool:
        from estructo.aplicacoes import metalica_escala as ms
        if not self.vista.comando_documento(ms.no_editor, novo):
            return False
        self.refeitos += (novo,)
        self.vista.selecionar([])
        self.vista.enquadrar()
        return True

    def so_a_escala(self):
        """O desenho refeito noutra escala e sem edição nenhuma (continua «Gerada»); None nos demais."""
        doc = self.vista.doc
        return next((x for x in self.refeitos if x.escala == doc.escala and x.objetos == doc.objetos), None)

    def trocar_escala(self, n) -> bool:
        if n is None:
            self.mensagem.setText("Escala: digite 1:N")
            self._mostrar_escala_do_detalhe()
            return False
        novo = self._refeito_na_escala(int(n)) if self.refazer_na_escala is not None else None
        feito = self.vista.comando_documento(self._com_a_edicao(), n) if novo is None else self._por_o_refeito(novo)
        self._mostrar_escala_do_detalhe()
        if feito:
            self.mensagem.setText(f"Escala do detalhe: 1:{int(self.vista.doc.escala)}")
        return feito

    def editar_titulo(self, ident: str) -> bool:
        """Dois cliques no título do detalhe (pedido do Eng. Rodrigo, 23/11/2026): o texto novo do título."""
        o = next((x for x in self.vista.doc.objetos if x.id == ident), None)
        if o is None or o.anotacao is None:
            return False
        novo = self.perguntar_texto("Título do detalhe", o.anotacao.texto)
        if novo is None or not novo.strip() or novo.strip() == o.anotacao.texto:
            return False
        return self.vista.comando_documento(cd.editar_titulo, ident, novo)

    def editar_ferro_selecionado(self) -> bool:
        """«Editar ferro» do ribbon: a janela da forma real do ferro selecionado (a mesma do duplo clique)."""
        sel = [o for o in self.vista.doc.objetos if o.id in set(self.vista.selecionados) and o.ferro is not None]
        if not self.vista.selecionados:          # a ordem não importa (24/11/2026 22h39): o botão pede o ferro
            self.vista.escolher_antes("Editar ferro: clique no ferro", self.editar_ferro_selecionado, so_ferro=True)
            return True
        if len(self.vista.selecionados) != 1 or len(sel) != 1:
            self.mensagem.setText("Selecione um ferro só para editar")
            return False
        return self.editar_forma_ferro(sel[0].id)

    # --- conferência (P.3g3) --------------------------------------------------------------------------------------
    def _conferir_adotada(self) -> None:
        """A tabela da armadura adotada × calculada (`aplicacoes.conferencia_armadura`) do detalhe aberto."""
        from estructo.aplicacoes import conferencia_armadura as conf
        linhas = conf.conferir_documento(self.vista.doc)
        self.titulo_adotada.setVisible(bool(linhas))
        self.tabela_adotada.setVisible(bool(linhas))
        if not linhas:
            return
        self.tabela_adotada.mostrar(linhas)
        falhas = len(conf.avisos(linhas))
        self.titulo_adotada.setText("Adotada × calculada (cm²): todas atendem" if not falhas else
                                    f"✗ Adotada × calculada (cm²): {falhas} abaixo do cálculo")

    def _conferir(self) -> None:
        """Refaz a lista de avisos dos ferros (`relacao_ferros.conferir`); cada item guarda os objetos apontados."""
        self._conferir_adotada()
        from estructo.desenho.relacao_ferros import Aviso, conferir
        avisos = conferir(self.vista.doc)
        if self.vista.doc.tipo == "armadura_pilar":
            from estructo.aplicacoes.pilar_detalhe import N_BARRA_CORTE
            from estructo.pilares.redesenhar_corte import grampos_a_conferir, por_que_nao, secoes_que_nao_valem
            from estructo.pilares.verificar_secao import lances_que_nao_batem
            for lance, nivel, q, n, ids in lances_que_nao_batem(self.vista.doc, N_BARRA_CORTE):
                motivo = por_que_nao(self.vista.doc, lance)      # T.7i: por que o corte não se redesenhou sozinho
                avisos.append(Aviso("CORTE-DIVERGENTE", f"Lance até {nivel}: {q} barras na elevação e {n} no corte; ajuste o corte"
                                    + (f" ({motivo})" if motivo else ""), ids))
            for _lance, nivel, tem, pede, ids in grampos_a_conferir(self.vista.doc):
                avisos.append(Aviso("GRAMPOS-DA-BITOLA", f"Lance até {nivel}: com a bitola nova são precisos {pede} grampos por camada e há "
                                    f"{tem}; ajuste os grampos", ids))
            niveis = [x["nivel"] for x in (self.vista.doc.aplicacao or {}).get("lances") or ()]
            for a, b, ids in secoes_que_nao_valem(self.vista.doc):
                avisos.append(Aviso("SECAO-AGRUPADA", f"Lances até {niveis[a]} … {niveis[b]}: têm uma seção só e as barras deixaram de ser "
                                    "iguais; gere o detalhe com as seções repetidas em todos os lances", ids))
        self.conferencia.clear()
        for a in avisos:
            item = QListWidgetItem(a.mensagem)
            item.setData(Qt.ItemDataRole.UserRole, list(a.ids))
            item.setToolTip(a.codigo)
            self.conferencia.addItem(item)
        self.titulo_conferencia.setText(f"Conferência ({len(avisos)})" if avisos else "Conferência: sem avisos")

    def _selecionar_aviso(self, item: QListWidgetItem) -> None:
        ids = [k for k in item.data(Qt.ItemDataRole.UserRole) or [] if any(o.id == k for o in self.vista.doc.objetos)]
        self.vista.selecionar(ids)

    # --- ganchos dos testes --------------------------------------------------------------------------------------
    _texto_no_ponto = None

    def perguntar_texto(self, titulo: str, atual: str = "") -> str | None:
        """Texto de uma linha (gancho dos testes); com o ponto já clicado (Texto e Nota, 20/12/2026), digitado na
        própria tela, na caixa transparente presa ao ponto, com quebra de linha."""
        if self._texto_no_ponto is not None:
            from estructo_ui.desenho2d import texto_na_tela
            vista, ponto, altura, cor = self._texto_no_ponto
            return texto_na_tela.digitar(vista, ponto, altura, atual, cor)
        texto, ok = QInputDialog.getText(self, titulo, "Texto:", text=atual)
        return texto if ok and texto.strip() else None

    def digitar_no_ponto(self, titulo: str, ponto, altura_mm: float) -> str | None:
        """O texto do Texto ou da Nota no ponto clicado (`ponto`, coordenadas do documento): a caixa da tela com a letra
        da altura impressa (`altura_mm`, mm de papel) na escala da vista."""
        from estructo import planta as pl
        v = self.vista
        self._texto_no_ponto = (v.canvas, tuple(ponto), pl.altura_no_modelo(altura_mm, v.escala_vista),
                                getattr(v, "cores", {}).get("marcador", ""))
        try:
            return self.perguntar_texto(titulo)
        finally:
            self._texto_no_ponto = None

    def perguntar_ferro(self, valores: dict, edicao: bool = False, ganchos_no_eixo: bool = False) -> dict | None:
        from estructo_ui.janelas.ferro import JanelaFerro
        janela = JanelaFerro(valores, edicao, self, ganchos_no_eixo=ganchos_no_eixo)
        return janela.valores() if janela.exec() == QDialog.DialogCode.Accepted else None

    def perguntar_renumeracao(self, proposta, descricoes) -> list | None:
        from estructo_ui.janelas.renumerar_ferros import JanelaRenumerarFerros
        janela = JanelaRenumerarFerros(proposta, descricoes, self)
        return janela.escolhidos() if janela.exec() == QDialog.DialogCode.Accepted else None

    def confirmar(self, texto: str) -> bool:
        return QMessageBox.question(self, self.TITULO_CONFIRMAR, texto) == QMessageBox.StandardButton.Yes

    # --- pedido, níveis e ações ------------------------------------------------------------------------------
    def pedir_ao_modelo(self) -> None:
        """Pedido que muda o elemento do modelo (juntar, apagar, inserir ou editar barra da viga, estribos, grampo,
        alojamento, corte, furo, protensão...). Pedido do Eng. Rodrigo (24/11/2026 22h26 Cuiabá): o editor NÃO fecha
        e não pergunta se refaz o detalhe; quem abriu aplica o pedido no modelo e o detalhe refeito entra nesta mesma
        janela, com o mesmo zoom (`aplicar_no_modelo`). Sem quem aplique (editor solto), fecha como antes. Adiado
        para o laço de eventos: o pedido nasce dentro de um evento da vista, que não pode trocar de documento ali."""
        aplicar = getattr(self, "aplicar_no_modelo", None)
        if aplicar is not None:
            QTimer.singleShot(0, lambda: aplicar(self))
        elif hasattr(self, "accept"):
            self.accept()

    def limpar_pedidos_do_modelo(self) -> None:
        """Os pedidos ao modelo já aplicados na mesma janela (o OK depois não os repete)."""
        for nome in PEDIDOS_AO_MODELO:
            if hasattr(self, nome):
                setattr(self, nome, False if nome in ("liberar_tqs_pedido", "tornar_editavel_tqs_pedido") else None)

    def _mostrar_pedido(self, texto: str) -> None:
        nome = self.vista.ferramenta.nome if self.vista.ferramenta is not None else ""
        (self.botoes.get(nome) or self.botao_selecionar).setChecked(True)
        self.pedido.setText(f"{nome}: {texto}" if texto else "Selecionar")
        if texto:
            self.mensagem.clear()

    def _listar_niveis(self) -> None:
        escolhido = self.nivel.currentData()
        self.nivel.blockSignals(True)
        self.nivel.clear()
        for n in self.vista.doc.niveis:
            marcas = ("" if n.visivel else " (escondido)") + (" (travado)" if n.travado else "")
            self.nivel.addItem(f"{n.numero} — {n.nome}{marcas}", n.numero)
        k = self.nivel.findData(escolhido if self.vista.doc.nivel(escolhido or -1) else self.vista.nivel_corrente())
        self.nivel.setCurrentIndex(max(k, 0))
        self.nivel.blockSignals(False)
        self._trocar_nivel(self.nivel.currentIndex())

    def _trocar_nivel(self, _k: int) -> None:
        """O nível escolhido é o corrente das ferramentas; as caixas mostram se está visível e travado."""
        numero = self.nivel.currentData()
        n = self.vista.doc.nivel(numero) if numero is not None else None
        if n is None:
            return
        self.vista.nivel_atual = numero
        self.ver_nivel.setChecked(n.visivel)
        self.travar_nivel.setChecked(n.travado)

    def _comando_nivel(self, planejar, *args, **kwargs) -> bool:
        numero = self.nivel.currentData()
        if numero is None:
            return False
        feito = self.vista.comando_documento(planejar, numero, *args, **kwargs)
        if not feito:
            self._trocar_nivel(self.nivel.currentIndex())        # recusado: as caixas voltam ao estado do nível
        return feito

    def mostrar_quadro_niveis(self) -> bool:
        """O quadro «Níveis» (nível, Visível, Travado) aberto sob o cursor; sem quadro (fora do editor de armaduras),
        a escolha já está na linha de cima."""
        if getattr(self, "quadro_niveis", None) is None:
            return False
        from PySide6.QtGui import QCursor
        self.quadro_niveis.adjustSize()
        self.quadro_niveis.move(QCursor.pos())
        self.quadro_niveis.show()
        return True

    def novo_nivel(self) -> bool:
        nome = self.perguntar_texto("Nome do nível novo")
        if nome is None or not self.vista.comando_documento(cd.criar_nivel, nome):
            return False
        self.nivel.setCurrentIndex(self.nivel.count() - 1)        # o novo vira o corrente
        return True

    def renomear_nivel(self) -> bool:
        n = self.vista.doc.nivel(self.nivel.currentData() if self.nivel.currentData() is not None else -1)
        nome = self.perguntar_texto("Renomear nível", n.nome) if n is not None else None
        return nome is not None and self._comando_nivel(cd.renomear_nivel, nome)

    def levar_ao_nivel(self) -> bool:
        """A seleção vai para o nível escolhido (comando Levar ao nível, com desfazer)."""
        numero = self.nivel.currentData()
        return numero is not None and self.vista.comando(cd.trocar_nivel, numero)

    # --- ações -----------------------------------------------------------------------------------------------------
    def _opcoes_da_anotacao(self, nome: str) -> dict | None:
        """O que a planta pergunta numa janela, perguntado antes do primeiro clique (as anotações do modelador no
        editor, 23/11/2026); cancelado: None. Os campos do estilo de anotação padrão vêm junto."""
        from estructo.desenho import estilos_anotacao as ea
        tipo = {"Texto com chamada": "Chamada", "Tag": "Tag", "Nota": "Nota", "Título": "Título"}.get(nome)
        campos = dict(ea.campos_para_desenho(ea.ler(None), tipo)) if tipo in ea.TIPOS else {}
        from estructo.desenho import perspectivas_folha as pf
        doc = getattr(getattr(self, "vista", None), "doc", None)
        perspectiva = tipo == "Chamada" and doc is not None and pf.e_perspectiva(doc)
        if perspectiva:                     # 28/11/2026: a chamada nova igual às da folha (linha fina com ponto)
            campos.update(pf.campos_da_chamada(doc))
        if nome == "Nota":                  # 20/12/2026: o texto da nota é digitado na tela, depois do clique
            altura = float(campos.get("altura_texto") or 2.5)
            campos["pedir_texto"] = lambda ponto: self.digitar_no_ponto("Nota", ponto, altura)
        elif nome in PEDEM_TEXTO or tipo in ("Chamada", "Tag"):
            texto = self.perguntar_texto(nome)
            if texto is None:
                return None
            campos["texto"] = texto.upper() if perspectiva else texto
        elif nome == "Nuvem de revisão":
            texto = self.perguntar_linha("Nuvem de revisão", "Revisão (pode ficar vazio):")
            if texto is None:
                return None
            campos.update(texto=texto, altura_texto=3.0)
        elif nome == "Inclinação":
            texto = self.perguntar_linha("Inclinação", "Texto de cima (ex.: i = 1 %):")
            if texto is None:
                return None
            campos["texto"] = texto
        elif nome in ("Hachura por contorno", "Hachura retangular"):
            resposta = self.perguntar_hachura()
            if resposta is None:
                return None
            campos.update(resposta)
        return campos

    def perguntar_linha(self, titulo: str, rotulo: str, atual: str = "") -> str | None:
        """Uma linha de texto (pode ficar vazia); cancelado: None (gancho dos testes)."""
        from PySide6.QtWidgets import QInputDialog
        texto, ok = QInputDialog.getText(self, titulo, rotulo, text=atual)
        return texto.strip() if ok else None

    def perguntar_hachura(self) -> dict | None:
        """A janela da hachura do modelador (padrão, escala, ângulo, cores, transparências, fundo); cancelada: None."""
        from estructo_ui.janelas.hachura import JanelaHachura
        janela = JanelaHachura(getattr(self, "_ultima_hachura", None), (), self)
        if not janela.exec():
            return None
        self._ultima_hachura = janela.campos()
        return dict(self._ultima_hachura)

    def usar(self, nome: str) -> bool:
        """Liga a ferramenta (o Texto pergunta o texto antes do ponto)."""
        if any(FERRAMENTA_DO_ID.get(k) == nome and self.trava_tqs(k) for k in TRAVADOS_TQS):     # T.5N2b, T.7
            self.avisar_trava_tqs()
            self.botao_selecionar.setChecked(True)
            return False
        opcoes = {}
        if nome == "Texto":
            # 20/12/2026 (Eng. Rodrigo): como no AutoCAD, o clique primeiro e o texto digitado ali, na tela
            opcoes["pedir_texto"] = lambda ponto: self.digitar_no_ponto("Texto", ponto, 2.5)
        extra = self._opcoes_da_anotacao(nome)
        if extra is None:
            self.botao_selecionar.setChecked(True)
            return False
        opcoes.update(extra)
        usuario = cd.nivel_do_usuario(self.vista.doc) if getattr(self.vista, "so_armaduras", False) else None
        if usuario is not None and nome in DESENHO_A_MAO:          # o desenho à mão vai ao nível dele (23/11/2026)
            opcoes["nivel"] = usuario
        if nome in BOTOES_FERRO:
            opcoes.update({k: v for k, v in self.opcoes_ferro.items() if k in OPCOES_FERRO})
        if nome == "Furo na viga":
            opcoes["ao_concluir"] = self.furo_desenhado
        if nome == "Verificar furo":
            opcoes["ao_concluir"] = self.verificar_furo_em
        if nome == "Editar furo":
            opcoes["ao_concluir"] = self.editar_furo_em
        if nome == "Ler ferro":
            opcoes["ao_concluir"] = self.ferro_lido
        if nome == "Adicionar corte":
            opcoes["ao_concluir"] = self.corte_em
        if nome.startswith("Protensão: "):
            opcoes["ao_concluir"] = lambda pontos, n=nome[len("Protensão: "):]: self.protensao_em(n, pontos)
        if nome == "Barras em círculo":
            opcoes["ao_concluir"] = self.perguntar_quantidade_polar
        if nome == "Grampo manual":
            opcoes["ao_concluir"] = self.grampo_manual
        if nome == "Estribo pelas barras":
            opcoes["ao_concluir"] = self.estribo_pelas_barras
            opcoes["tipo"] = self._tipo_pelas_barras
        if nome == "Faixa de estribos":
            opcoes["ao_concluir"] = self.faixa_de_estribos_em
        if nome == "Editar faixa de estribos":
            opcoes["ao_concluir"] = self.editar_faixa_em
        if nome == "Mover fronteira":
            opcoes["ao_escolher"] = self.fronteira_perto
            opcoes["ao_concluir"] = self.mover_fronteira_em
        if nome == "Armadura lateral":
            opcoes["ao_concluir"] = self.armadura_lateral_em
        if nome in ("Ferro em corte", "Barras em círculo", "Estribo circular") and self.pilar_do_detalhe() is not None:
            opcoes["ao_registrar"] = self._registrar_secao        # gravadas no pilar ao sair (22/11/2026)
        if nome == "Quebrar ferro":
            opcoes["traspasse_cm"] = self.opcoes_ferro.get("traspasse_cm")
        if nome == "Mover ponta com traspasse":
            opcoes["fck"] = self.fck_do_detalhe()
            opcoes["ao_concluir"] = lambda tr: self.mensagem.setText("Ponta movida com " + tr.texto())
        if nome in ("Juntar ferros", "Agrupar ferros") and self._viga_do_detalhe()[1] is not None:
            opcoes["ao_concluir"] = self.ferros_juntados
        if nome not in fd.FERRAMENTAS:
            return False
        self.vista.setFocus()
        if not self.vista.iniciar_ferramenta(nome, **opcoes):
            self.botao_selecionar.setChecked(True)
            return False
        return True

    def fck_do_detalhe(self):
        """fck (MPa) do elemento do detalhe: o do pavimento do documento (o dos pilares no detalhe de pilar), senão o do
        edifício; None sem edifício (o traspasse usa então o do documento ou o menor fck, `mover_ponta`)."""
        ed = getattr(self, "edificio", None)
        if ed is None:
            return None
        doc = self.vista.doc
        pilares = doc.tipo == "armadura_pilar"
        pav = next((p for p in ed.pavimentos if p.id == getattr(doc, "pavimento_id", None)), None)
        if pav is not None:
            return float(ed.fck_do_pavimento(pav, pilares=pilares))
        return float(ed.fck_pilares if pilares else ed.fck)

    def ferro_lido(self, props: dict) -> None:
        """«Ler ferro»: bitola, aço e espaçamento do ferro clicado passam a ser as opções dos próximos ferros."""
        self.opcoes_ferro.update(props)
        esp = props.get("espacamento")
        txt = f"ø {props['bitola']:g}".replace(".", ",") + (f" c/{esp * 100:g}".replace(".", ",") if esp else "")
        self.mensagem.setText(f"Ferro lido: {txt} {props.get('aco', '')}; os próximos ferros saem com ele")

    def escolher_opcoes_ferro(self) -> bool:
        """Opções com que as ferramentas do ferro criam (valem até fechar a janela)."""
        novas = self.perguntar_ferro(dict(self.opcoes_ferro))
        if novas is None:
            return False
        self.opcoes_ferro.update(novas)
        return True

    def renumerar_ferros(self) -> bool:
        """P.3f: prévia da renumeração; os marcados mudam pelo comando (um Ctrl+Z volta)."""
        from estructo.desenho.ferro_desenho import texto_chamada
        prop = cd.proposta_renumeracao(self.vista.doc)
        if not any(p.atual != p.nova for p in prop):
            self.mensagem.setText("Os ferros já estão numerados" if prop else "Não há ferros para renumerar")
            return False
        descricoes = {o.id: texto_chamada(o.ferro) for o in self.vista.doc.objetos if o.ferro is not None}
        ids = self.perguntar_renumeracao(prop, descricoes)
        if not ids:
            return False
        return self.vista.comando_documento(cd.renumerar_ferros, ids)

    def linha_em_ferro(self) -> bool:
        """P.3e: as linhas e polilinhas selecionadas viram ferros com as opções do ferro (comando com desfazer)."""
        o = self.opcoes_ferro
        return self.vista.comando(cd.linha_em_ferro, bitola=o["bitola"], aco=o["aco"], quantidade=o["quantidade"],
                                  pino=o["pino"])

    def editar_ferro(self) -> bool:
        """O ferro selecionado (um só) na janela do ferro; as mudanças vão pelo comando `editar_ferro` (desfazer)."""
        sel = [o for o in self.vista.doc.objetos if o.id in set(self.vista.selecionados) and o.ferro is not None]
        if not self.vista.selecionados:          # a ordem não importa (24/11/2026 22h39): o botão pede o ferro
            self.vista.escolher_antes("Editar ferro: clique no ferro", self.editar_ferro, so_ferro=True)
            return True
        if len(self.vista.selecionados) != 1 or len(sel) != 1:
            self.mensagem.setText("Selecione um ferro só para editar")
            return False
        f = sel[0].ferro
        valores = {"bitola": f.bitola, "aco": f.aco, "marca": f.marca, "quantidade": f.quantidade, "pino": f.pino,
                   "espacamento": f.faixa[2] if f.faixa is not None else 0.15}
        novos = self.perguntar_ferro(valores, edicao=True, ganchos_no_eixo=f.ganchos_no_eixo)
        if novos is None:
            return False
        campos = {k: novos[k] for k in ("bitola", "aco", "quantidade", "pino")}
        campos["marca"] = novos["marca"] or f.marca
        # D-153: a faixa com quantidade fixa (4º elemento) só volta à conta teto(L/s) + 1 se o espaçamento mudar
        if f.faixa is not None and abs(novos["espacamento"] - f.faixa[2]) > 1e-9:
            campos["faixa"] = [f.faixa[0], f.faixa[1], novos["espacamento"]]
        return self.vista.comando_documento(cd.editar_ferro, sel[0].id, **campos)

    def perguntar_forma_ferro(self, ferro) -> dict | None:
        """A janela da forma real do ferro (duplo clique); None = cancelou. Gancho dos testes."""
        from estructo_ui.janelas.forma_ferro import JanelaFormaFerro
        tipos, atual = self.tipos_de_estribo()
        # ferro de laje: a mesma janela, com os campos do TQS a mais na barra lateral (Eng. Rodrigo, 22/11/2026)
        laje = getattr(self.vista.doc, "tipo", "") == "armadura_laje" and not ferro.esquematico
        j = JanelaFormaFerro(ferro, self, tipos_estribo=tipos, tipo_estribo=atual, niveis=self.niveis_do_ferro(ferro),
                             laje=laje)
        return j.valores() if j.exec() else None

    def niveis_do_ferro(self, ferro):
        """[(cota, nome)] dos pisos do pilar quando o ferro é longitudinal do detalhe de pilar (pedido do Eng. Rodrigo,
        22/11/2026); None nos demais. Na elevação do pilar a ordenada do desenho é a cota (m)."""
        ap = self.vista.doc.aplicacao if isinstance(self.vista.doc.aplicacao, dict) else {}
        if (not ap.get("niveis") or ferro.tipo in ("estribo", "grampo") or ferro.uso == "estribo" or ferro.fechada
                or abs((getattr(ferro, "ampliacao", 1.0) or 1.0) - 1.0) > 1e-9):
            return None
        ys = [y for _x, y in ferro.pontos]
        xs = [x for x, _y in ferro.pontos]
        if max(ys) - min(ys) <= max(xs) - min(xs):        # croqui deitado (seção, grampo): não é barra do lance
            return None
        return [(float(n["cota"]), str(n["nome"])) for n in ap["niveis"]]

    def perguntar_sim_nao(self, titulo: str, texto: str) -> bool:
        """Pergunta de sim ou não (gancho dos testes)."""
        from PySide6.QtWidgets import QMessageBox
        r = QMessageBox.question(self, titulo, texto, QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                                 QMessageBox.StandardButton.Yes)
        return r == QMessageBox.StandardButton.Yes

    def _viga_do_detalhe(self):
        """(pavimento, viga) do modelo de que o detalhe é a armadura; (None, None) se não é de viga."""
        edificio = getattr(self, "edificio", None)
        ap = self.vista.doc.aplicacao if isinstance(self.vista.doc.aplicacao, dict) else {}
        if edificio is None or not ap.get("viga_id") or ap.get("elevacao_topo") is None or self.levado_ao_editor():
            return None, None                   # T.7: o detalhe do TQS no editor é desenho livre, não refaz a viga
        for p in edificio.pavimentos:
            v = next((v for v in p.vigas if v.id == ap["viga_id"]), None)
            if v is not None:
                return p, v
        return None, None

    # (método da janela principal que abre a calculadora, atributo da janela aberta)
    CALCULADORAS_DA_VIGA = {"viga": ("abrir_calculadora_viga", "_calculadora_viga"),
                            "flexao_composta": ("abrir_secao_obliqua", "_secao_obliqua"),
                            "furo": ("abrir_calculadora_furo_viga", "_calculadora_furo_viga"),
                            "protendida": ("abrir_calculadora_vpro", "")}

    def abrir_calculadora_da_viga(self, qual: str) -> bool:
        """Grupo «Calculadoras» do editor de vigas (pedido do Eng. Rodrigo, 13/12/2026): abre a calculadora isolada
        pela janela principal e põe nela a seção da viga do detalhe (bw, h, fck, cobrimento); False sem a janela."""
        metodo, atributo = self.CALCULADORAS_DA_VIGA[qual]
        dono = self.parent()
        if dono is None or not hasattr(dono, metodo):
            self.mensagem.setText("Calculadoras: abrem pela janela principal")
            return False
        getattr(dono, metodo)()
        janela = getattr(dono, atributo, None) if atributo else None
        viga = self._viga_das_calculadoras()
        if viga is not None and janela is not None and hasattr(janela, "preencher_secao"):
            fck = self.fck_do_detalhe()
            if qual in ("viga", "furo"):
                janela.preencher_secao(viga.b, viga.h, fck, getattr(viga, "cobrimento", None))
            else:
                janela.preencher_secao(viga.b, viga.h, fck)
        return True

    def _viga_das_calculadoras(self):
        """A viga do modelo do detalhe (também a importada do TQS, que o `_viga_do_detalhe` deixa de fora)."""
        edificio = getattr(self, "edificio", None)
        ap = self.vista.doc.aplicacao if isinstance(self.vista.doc.aplicacao, dict) else {}
        if edificio is None or not ap.get("viga_id"):
            return None
        return next((v for p in edificio.pavimentos for v in p.vigas if v.id == ap["viga_id"]), None)

    def duplicar_ferro_selecionado(self) -> bool:
        sel = [o.id for o in self.vista.doc.objetos if o.id in set(self.vista.selecionados) and o.ferro is not None]
        if not self.vista.selecionados:          # a ordem não importa (24/11/2026 22h39): o botão pede o ferro
            self.vista.escolher_antes("Duplicar ferro: clique no ferro", self.duplicar_ferro_selecionado, so_ferro=True)
            return True
        if len(sel) != 1:
            self.mensagem.setText("Duplicar ferro: selecione um ferro só")
            return False
        return self.duplicar_ferro(sel[0])

    def acao_do_menu(self, acao: str, ids) -> bool:
        """Botão direito nos ferros selecionados (pedido do Eng. Rodrigo, 24/11/2026 22h41): Duplicar, Juntar, Agrupar,
        Apagar e Adicionar à faixa. Juntar e Agrupar usam os dois ferros já escolhidos (o comando conclui na hora)."""
        if acao != "faixa" and self.trava_tqs({"duplicar": "duplicar_ferro", "juntar": "juntar_ferros",
                                               "agrupar": "agrupar_ferros", "apagar": "editar_ferro"}.get(acao)):
            self.avisar_trava_tqs()
            return True
        if acao == "duplicar":
            return self.duplicar_ferros(list(ids)) or True
        if acao in ("juntar", "agrupar"):
            self.usar("Juntar ferros" if acao == "juntar" else "Agrupar ferros")
            return True
        if acao == "apagar":
            if not self.apagar_na_viga(list(ids)):
                self.vista.comando(cd.apagar_e_renumerar)
            return True
        return False

    def duplicar_ferros(self, ids) -> bool:
        """Duplicar vários ferros de uma vez: na viga, todas as cópias num pedido só ao modelo (um refazer)."""
        if len(ids) == 1:
            return self.duplicar_ferro(ids[0])
        _pav, viga = self._viga_do_detalhe()
        if viga is None:
            return all([self.duplicar_ferro(i) for i in ids])
        from estructo.vigas import juncao
        pedidos = []
        for i in ids:
            b = self._barra_longitudinal(next(o for o in self.vista.doc.objetos if o.id == i))
            if b is not None:
                pedidos.append(juncao.especificacao_duplicar(*b))
        if not pedidos:
            self.mensagem.setText(SO_LONGITUDINAL)
            return False
        self.juntar_pedido = pedidos
        self.pedir_ao_modelo()
        return True

    duplicar_na_camada = True       # um ferro: escolhe a camada e o x como no TQS; vários: cópias imediatas

    def duplicar_ferro(self, ident: str) -> bool:
        """«Duplicar» (pedido do Eng. Rodrigo, 23/11/2026 12h58–13h00): na viga, a cópia entra na armação (outra barra
        igual) e o detalhe se refaz pelo cálculo, com a cópia na fila de cima ou de baixo e na seção transversal; nos
        outros detalhes, a cópia vai uma fila para fora (0,9 cm de papel), com a posição nova."""
        from estructo.vigas import juncao
        o = next((x for x in self.vista.doc.objetos if x.id == ident and x.ferro is not None), None)
        if o is None:
            return False
        _pav, viga = self._viga_do_detalhe()
        if viga is not None:
            f = o.ferro
            barra = self._barra_longitudinal(o)
            if barra is None:                    # o estribo e a pele não são barra de cima nem de baixo
                self.mensagem.setText(SO_LONGITUDINAL)
                return False
            face, a = barra
            if not self.duplicar_na_camada:                  # o duplicar imediato (menu com vários ferros)
                self.juntar_pedido = juncao.especificacao_duplicar(face, a)
                self.pedir_ao_modelo()
                return True
            # ritual do TQS V26 (VIFD, 28/11/2026): «Selecione região para ferro» com a prévia na camada sob o cursor;
            # o clique grava a cópia começando no x clicado
            pts = [tuple(map(float, q)) for q in f.pontos]
            i = max(range(len(pts) - 1), key=lambda k: abs(pts[k + 1][0] - pts[k][0]))
            y = (pts[i][1] + pts[i + 1][1]) / 2
            passo = cd.PASSO_FILA_MM * float(self.vista.doc.escala) / 1000.0

            def gravar(ponto, face=face, a=a):
                self.juntar_pedido = juncao.especificacao_duplicar(face, a, x0=self._s(ponto[0]))
                self.pedir_ao_modelo()
                return True
            self.vista.setFocus()
            return bool(self.vista.iniciar_ferramenta("Duplicar na camada", ao_concluir=gravar,
                                                      trecho=(a[0], a[1], y), passo=passo))
        pts = [tuple(map(float, q)) for q in o.ferro.pontos]
        i = max(range(len(pts) - 1), key=lambda k: (pts[k + 1][0] - pts[k][0]) ** 2 + (pts[k + 1][1] - pts[k][1]) ** 2)
        (x0, y0), (x1, y1) = pts[i], pts[i + 1]
        lado = max(((x1 - x0) ** 2 + (y1 - y0) ** 2) ** 0.5, 1e-9)
        passo = cd.PASSO_FILA_MM * float(self.vista.doc.escala) / 1000.0
        dx, dy = (y1 - y0) / lado * passo, -(x1 - x0) / lado * passo       # uma fila abaixo do trecho reto
        return self.vista.comando_documento(cd.duplicar_ferros, [ident], dx, dy)

    def ferros_juntados(self, modo: str, ids) -> bool:
        """«Juntar ferros»/«Agrupar» num detalhe de viga (pedido do Eng. Rodrigo, 23/11/2026): a edição vai para a
        viga (face, trecho e bitola das duas barras) e quem abriu o editor refaz a armação e o desenho pelo cálculo
        (elevação, croquis e cortes com o arranjo pelas regras)."""
        from estructo.vigas import juncao
        # a face pelo trecho reto mais longo: a perna do negativo pode descer abaixo do topo (23/11/2026)
        barras = [self._barra_longitudinal(next(o for o in self.vista.doc.objetos if o.id == i)) for i in ids[:2]]
        if None in barras:
            self.mensagem.setText(SO_LONGITUDINAL)
            return False
        if barras[0][0] != barras[1][0]:
            self.mensagem.setText("Juntar ferros: só ferros da mesma face (em cima ou embaixo)")
            return False
        self.juntar_pedido = juncao.especificacao(modo, barras[0][0], barras[0][1], barras[1][1])
        self.pedir_ao_modelo()
        return True

    def _furo_no_ponto(self, ponto):
        from estructo.aplicacoes.viga_desenho import furo_no_ponto
        pav, viga = self._viga_do_detalhe()
        if viga is None:
            self.mensagem.setText("O detalhe não é de uma viga do modelo")
            return None, None
        furo = furo_no_ponto(self.vista.doc, viga, getattr(pav, "furos_viga", []), ponto)
        if furo is None:
            self.mensagem.setText("Clique dentro de um furo da viga")
        return viga, furo

    def _registrar_secao(self, lance_id: str, op: dict, ids) -> None:
        pilar = self.pilar_do_detalhe()
        if pilar is not None:
            self.__dict__.setdefault("_secao_registros", []).append((pilar.id, lance_id, op, list(ids)))

    def secao_pedido(self) -> dict:
        """{pilar: {lance: [operação]}} das ferramentas de seção que continuam no desenho (as desfeitas saem), para
        quem abriu o editor gravar no pilar (`Pilar.secao_editor`)."""
        vivos = {o.id for o in self.vista.doc.objetos}
        saida: dict = {}
        for pid, lance, op, ids in self.__dict__.get("_secao_registros", []):
            if ids and all(i in vivos for i in ids):
                saida.setdefault(pid, {}).setdefault(lance, []).append(op)
        return saida

    def pilar_do_detalhe(self):
        """O pilar do modelo de que o detalhe é a armadura («P1», «P1 Lance 2», «P1=P2»: o primeiro); None se não é."""
        edificio = getattr(self, "edificio", None)
        if edificio is None or getattr(self.vista.doc, "tipo", "") != "armadura_pilar" or self.levado_ao_editor():
            return None
        ap = self.vista.doc.aplicacao if isinstance(self.vista.doc.aplicacao, dict) else {}
        nome = (ap.get("pilar") or self.vista.doc.nome).split(" Lance")[0].split("=")[0].strip()
        return next((p for p in edificio.pilares if p.nome == nome), None)

    # --- do modelador no editor (pedido do Eng. Rodrigo, 24/11/2026) -----------------------------------------------
    def apagar_selecao(self) -> bool:
        """«Apagar» na ribbon: como o Delete, o ferro sai inteiro (o conjunto dele)."""
        if not self.vista.selecionados:          # a ordem não importa (24/11/2026 22h39): o botão pede o objeto
            self.vista.escolher_antes("Apagar: clique no que apagar", self.apagar_selecao)
            return True
        if self.apagar_na_viga(list(self.vista.selecionados)):
            return True
        return bool(self.vista.comando(cd.apagar_e_renumerar))

    # --- apagar e inserir ferros no detalhe calculado da viga (pedido do Eng. Rodrigo, 24/11/2026) --------------------
    # «Apagar ou inserir ferros na viga deve mudar a seção transversal correspondente»: como o «Duplicar», a edição vai
    # para a armação da viga (`vigas.juncao`, gravada em `Viga.edicoes_armadura`) e quem abriu o editor refaz o detalhe
    # pelo cálculo, com os cortes. Vale para as barras longitudinais de cima e de baixo; estribos, pele, textos e o que
    # não é de viga do modelo seguem o Delete de sempre.
    def _barra_longitudinal(self, o):
        """(face, (s0, s1, φ)) da barra longitudinal desenhada pelo ferro `o`, ou None."""
        from estructo.desenho import pecas_do_ferro as pf
        from estructo.desenho.ferramentas_ferro import categoria_do_ferro
        from estructo.vigas import armacao as am
        f = o.ferro
        if f is None or f.fechada or pf.e_faixa_de_estribos(f) or f.tipo == "estribo" or f.uso == "estribo":
            return None
        if self._pele_da_marca(f.marca) is not None or len(f.pontos) < 2:
            return None
        cat = categoria_do_ferro(self.vista.doc, f)
        if not cat.endswith(("negativo", "positivo")):
            return None
        xs = [float(p[0]) for p in f.pontos]
        face = am.SUPERIOR if cat.endswith("negativo") else am.INFERIOR
        return face, (min(xs), max(xs), float(f.bitola))

    def apagar_na_viga(self, ids) -> bool:
        """Delete no detalhe calculado da viga: as barras escolhidas saem da armação (True = tratado aqui)."""
        from estructo.vigas import juncao
        if self._viga_do_detalhe()[1] is None:
            return False
        por_id = {o.id: o for o in self.vista.doc.objetos}
        escolhidos = [por_id[k] for k in ids if k in por_id]
        if any(o.ferro is None for o in escolhidos):
            return False                                  # textos e linhas: o Delete de sempre
        barras = [self._barra_longitudinal(o) for o in escolhidos]
        if not barras or any(b is None for b in barras):
            return False
        self.juntar_pedido = [juncao.especificacao_apagar(face, a) for face, a in barras]
        self.pedir_ao_modelo()
        return True

    def _medidas_da_barra(self, o):
        """(s0, s1, gancho_e cm, gancho_d cm) do ferro `o` da elevação: o trecho reto mais longo e as pernas de cada
        lado dele; None se não há trecho reto."""
        from estructo.desenho import pecas_do_ferro as pf
        k = pf.trecho_do_corpo(o.ferro)
        if k is None:
            return None
        pts = [tuple(map(float, q)) for q in o.ferro.pontos]
        esq, dir_ = (k, k + 1) if pts[k][0] <= pts[k + 1][0] else (k + 1, k)

        def perna(i, passo):
            total, j = 0.0, i
            while 0 <= j + passo < len(pts):
                total += math.dist(pts[j], pts[j + passo])
                j += passo
            return total * 100.0
        s0, s1 = sorted((pts[k][0], pts[k + 1][0]))
        return s0, s1, perna(esq, -1 if esq == k else 1), perna(dir_, 1 if dir_ == k + 1 else -1)

    def inserir_na_viga(self, dif) -> bool:
        """Ferro novo ou editado no detalhe calculado da viga (desenhado, copiado, esticado pelo grip, com dobra nova,
        bitola ou quantidade trocadas, quebrado): a barra entra na armação ou muda nela, e quem abriu o editor refaz o
        detalhe, com os cortes e cada barra numa fila livre (pedidos do Eng. Rodrigo, 24/11/2026)."""
        from estructo.vigas import juncao
        if self._viga_do_detalhe()[1] is None:
            return False
        pedidos = []
        for e in dif.alterados:                  # antes as edições: a quebra encurta a barra e cria o pedaço novo
            antes, depois = e.antes, e.depois
            if antes is None or depois is None or antes.ferro is None or depois.ferro is None:
                continue
            barra = self._barra_longitudinal(antes)
            m0, m1 = self._medidas_da_barra(antes), self._medidas_da_barra(depois)
            if barra is None or m0 is None or m1 is None:
                continue
            fa, fd = antes.ferro, depois.ferro
            if max(abs(x - y) for x, y in zip(m0[:2], m1[:2])) < 1e-4 and all(abs(x - y) < 0.5 for x, y in
                                                                              zip(m0[2:], m1[2:])) \
                    and float(fa.bitola) == float(fd.bitola) and int(fa.quantidade) == int(fd.quantidade):
                continue                         # só andou (fila, texto): o desenho fica como está
            # a perna que não mudou fica a da armação (None): o desenho pode ter a perna fora de escala
            g_e = None if abs(m0[2] - m1[2]) < 0.5 else m1[2]
            g_d = None if abs(m0[3] - m1[3]) < 0.5 else m1[3]
            try:
                pedidos.append(juncao.especificacao_editar(barra[0], barra[1], m1[0], m1[1], float(fd.bitola),
                                                           int(fd.quantidade), g_e, g_d))
            except ValueError as erro:
                return self._voltar_desenho_recusado(f"Editar ferro: {erro}")
        for e in dif.criados:
            o = e.depois if getattr(e, "depois", None) is not None else e.antes
            if o is None or o.ferro is None:
                continue
            barra = self._barra_longitudinal(o)
            m = self._medidas_da_barra(o)
            if barra is None or m is None:
                continue
            try:
                pedidos.append(juncao.especificacao_inserir(barra[0], m[0], m[1], float(o.ferro.bitola),
                                                            int(o.ferro.quantidade), m[2], m[3]))
            except ValueError as erro:
                return self._voltar_desenho_recusado(f"Inserir ferro: {erro}")
        if not pedidos:
            return False
        self.juntar_pedido, self.edicao_do_pedido = pedidos, dif
        self.pedir_ao_modelo()
        return True

    def desfazer_desenho(self, dif) -> None:
        """Tira do desenho a edição `dif`, já gravada, sem novo pedido ao modelo."""
        ao_criar, self.vista.ao_criar = self.vista.ao_criar, None
        try:
            self.vista.executar(dif.inversa())
        finally:
            self.vista.ao_criar = ao_criar

    def _voltar_desenho_recusado(self, motivo: str) -> bool:
        """A barra que a armação da viga não aceita não fica no desenho: a última edição volta, sem ir ao refazer."""
        self.vista.desfazer()
        self.vista.historico.refazer_pilha.clear()
        self.mensagem.setText(motivo)
        return False

    def selecionar_semelhantes(self) -> bool:
        """«Selecionar semelhantes»: os ferros da mesma bitola e aço, ou os objetos do mesmo tipo no mesmo nível."""
        from estructo.desenho import editor_modificar as em
        try:
            ids = em.semelhantes(self.vista.doc, self.vista.selecionados)
        except cd.ComandoRecusado as erro:
            self.mensagem.setText(str(erro))
            return False
        self.vista.selecionar(ids)              # a vista deixa só o que se escolhe no editor
        self.mensagem.setText(f"Selecionar semelhantes: {len(self.vista.selecionados)} objeto(s)")
        return True

    def perguntar_detalhe_tipico(self):
        """A biblioteca de detalhes típicos do escritório (a mesma do modelador); devolve o escolhido ou None."""
        from estructo_ui.janelas.detalhes_tipicos import JanelaDetalhesTipicos
        dono = self.parent()
        if dono is None or not hasattr(dono, "caminho_detalhes_tipicos"):
            self.mensagem.setText("Detalhe típico: a biblioteca abre pela janela principal")
            return None
        janela = JanelaDetalhesTipicos(dono.caminho_detalhes_tipicos(), None, pode_inserir=True, parent=self)
        janela.exec()
        return janela.escolhido

    def inserir_detalhe_tipico(self) -> bool:
        """«Detalhe típico»: escolhido na biblioteca, entra no clique (canto de baixo à esquerda), solto, no nível do
        desenho do usuário."""
        detalhe = self.perguntar_detalhe_tipico()
        if detalhe is None:
            self.botao_selecionar.setChecked(True)
            return False
        opcoes = {"detalhe": detalhe}
        usuario = cd.nivel_do_usuario(self.vista.doc)
        if usuario is not None:
            opcoes["nivel"] = usuario
        return bool(self.vista.iniciar_ferramenta("Detalhe típico", **opcoes))

    # --- lances do pilar (pedido do Eng. Rodrigo, 24/11/2026) ------------------------------------------------------
    def lances_do_pilar_no_editor(self) -> list:
        """[(id do documento, lance)] do pilar do detalhe, de baixo para cima, em todos os documentos dele."""
        import copy

        from estructo.pilares import lances_editor as le
        if getattr(self.vista.doc, "tipo", "") != le.TIPO_DOCUMENTO:
            return []
        doc = self.vista.doc
        original = getattr(self, "original", None)
        if original is not None and original.id != doc.id:
            doc = copy.copy(doc)
            doc.id = original.id
        return le.lances_do_pilar(getattr(getattr(self, "edificio", None), "documentos", ()), doc)

    def _id_do_documento(self) -> str:
        original = getattr(self, "original", None)
        return original.id if original is not None else self.vista.doc.id

    def mostrar_lance(self, lance: dict) -> None:
        """Enquadra o lance no desenho e diz qual é."""
        from estructo.pilares import lances_editor as le
        self.lance_atual = lance["lance"]
        self.vista.enquadrar(caixa=le.caixa_do_lance(lance, self.vista._caixa_total()))
        lista = self.lances_do_pilar_no_editor()
        k = le.indice(lista, self._id_do_documento(), lance["lance"])
        self.mensagem.setText(f"Lance até {lance['nivel']} ({k + 1} de {len(lista)})")

    def navegar_lance(self, passo: int) -> bool:
        """«Lance abaixo» e «Lance acima»: o lance vizinho do pilar, nesta janela. No mesmo documento, o desenho
        enquadra o lance; em outro documento do pilar, a edição deste é gravada (como a troca de planta da laje) e o
        outro entra no lugar."""
        from estructo.pilares import lances_editor as le
        lista = self.lances_do_pilar_no_editor()
        if not lista:
            self.mensagem.setText("Lances: o detalhe não é de um pilar")
            return False
        alvo = le.vizinho(lista, self._id_do_documento(), getattr(self, "lance_atual", None), passo)
        if alvo is None:
            self.mensagem.setText("Já está no último lance" if passo > 0 else "Já está no primeiro lance")
            return False
        doc_id, lance = alvo
        if doc_id != self._id_do_documento():
            novo = next((d for d in getattr(self.edificio, "documentos", ()) if d.id == doc_id), None)
            gravar = getattr(self, "gravar_para_trocar", None)
            if novo is None or gravar is None or not hasattr(self, "trocar_documento"):
                self.mensagem.setText("Lances: o outro lance está em outro desenho; abra-o pela lista de detalhes")
                return False
            if not gravar(self):
                return False
            novo = next(d for d in self.edificio.documentos if d.id == doc_id)
            self.trocar_documento(novo)
        self.mostrar_lance(lance)
        return True

    def copiar_lance(self) -> bool:
        """«Copiar lance»: a armadura de um lance (alojamento, grampos e ferramentas de seção) vai para outro lance de
        seção igual; quem abriu o editor grava no pilar, dimensiona de novo e refaz o detalhe."""
        from estructo.pilares import alojamento as al
        from estructo.pilares import lances_editor as le
        pilar = self.pilar_do_detalhe()
        dono = self.parent()
        if pilar is None or not hasattr(dono, "lances_do_pilar"):
            self.mensagem.setText("Copiar lance: o detalhe não é de um pilar do modelo")
            return False
        lances = dono.lances_do_pilar(self.edificio, pilar)
        if len(lances) < 2:
            self.mensagem.setText(f"Copiar lance: {pilar.nome} precisa de dois lances dimensionados")
            return False
        itens = [(lid, rot) for lid, rot, _arr in lances]
        origem = self.perguntar_lance_grampo(itens, "Copiar lance: de qual lance")
        if origem is None:
            return False
        destinos = [(lid, rot) for lid, rot in itens if lid != origem and le.secoes_iguais(pilar, origem, lid)]
        if not destinos:
            self.mensagem.setText("Copiar lance: nenhum outro lance tem a mesma seção")
            return False
        destino = self.perguntar_lance_grampo(destinos, "Copiar lance: para qual lance")
        if destino is None:
            return False
        arr = next(a for lid, _r, a in lances if lid == origem)
        try:
            campos = le.campos_da_copia(pilar, origem, destino,
                                        al.como_dict(arr) if getattr(arr, "nx", None) is not None else None)
        except ValueError as erro:
            self.mensagem.setText(f"Copiar lance: {erro}")
            return False
        self.copiar_lance_pedido = (pilar.id, destino, campos)
        self.pedir_ao_modelo()
        return True

    def escolher_alojamento(self) -> bool:
        """«Escolher alojamento» (pedido do Eng. Rodrigo, 23/11/2026): para um lance do pilar, os arranjos de bitolas
        que atendem aos esforços solicitantes (verificação completa do dimensionamento, não só a área de aço); o
        escolhido fica no pilar e o detalhe é refeito."""
        pilar = self.pilar_do_detalhe()
        dono = self.parent()
        if pilar is None or not hasattr(dono, "lances_do_pilar"):
            self.mensagem.setText("Escolher alojamento: o detalhe não é de um pilar do modelo")
            return False
        lances = dono.lances_do_pilar(self.edificio, pilar)
        if not lances:
            self.mensagem.setText(f"Escolher alojamento: {pilar.nome} não foi dimensionado")
            return False
        escolha = self.perguntar_alojamento(pilar, lances, lambda lid: dono.alternativas_de_alojamento(
            self.edificio, pilar, lid))
        if not escolha:
            return False
        lance_id, arranjo = escolha
        self.alojamento_pedido = (pilar.id, lance_id, arranjo)
        self.pedir_ao_modelo()
        return True

    def adicionar_grampo(self) -> bool:
        """«Adicionar grampo» (pedido do Eng. Rodrigo, 22/11/2026): em todas as barras da seção menos as de canto (num
        lance escolhido) ou à mão, escolhendo as duas barras (ferramenta «Grampo manual», Enter confirma)."""
        pilar = self.pilar_do_detalhe()
        dono = self.parent()
        if pilar is None or not hasattr(dono, "lances_do_pilar"):
            self.mensagem.setText("Adicionar grampo: o detalhe não é de um pilar do modelo")
            return False
        modo = self.perguntar_modo_grampo()
        if modo == "manual":
            return self.usar("Grampo manual")
        if modo != "todas":
            return False
        lances = [(lid, rot) for lid, rot, arr in dono.lances_do_pilar(self.edificio, pilar)
                  if getattr(arr, "nx", None) is not None]
        if not lances:
            self.mensagem.setText(f"Adicionar grampo: {pilar.nome} sem lance retangular dimensionado")
            return False
        lance_id = lances[0][0] if len(lances) == 1 else self.perguntar_lance_grampo(lances)
        if lance_id is None:
            return False
        self.grampo_pedido = (pilar.id, lance_id, {"todas": True})
        self.pedir_ao_modelo()
        return True

    def secao_do_desenho(self, comando: str):
        """(título, seção com as barras do desenho, lance processado) do lance escolhido; None (com a mensagem) se não
        dá. As barras são as do desenho agora: as apagadas saem e as acrescentadas no editor entram."""
        from dataclasses import replace

        from estructo.aplicacoes import pilar_detalhe as pdt
        from estructo.concreto.secao.geometria import Barra
        from estructo.pilares import verificar_secao as vs
        pilar = self.pilar_do_detalhe()
        dono = self.parent()
        if pilar is None or not hasattr(dono, "lance_processado"):
            self.mensagem.setText(f"{comando}: o detalhe não é de um pilar do modelo")
            return None
        mapa = (self.vista.doc.aplicacao or {}).get("barras_secao") or {}
        lances = {}
        for v in sorted(mapa.values(), key=lambda v: v.get("base", 0.0)):
            lances.setdefault(v["lance"], f"Lance até {v['nivel']}")
        if not lances:
            self.mensagem.setText(f"{comando}: " + ("a seção vale para vários lances; gere o detalhe com as seções repetidas em todos os lances"
                                                    if (self.vista.doc.aplicacao or {}).get("secoes_agrupadas") else
                                                    "o detalhe não tem a seção desenhada"))
            return None
        itens = list(lances.items())
        lance_id = itens[0][0] if len(itens) == 1 else self.perguntar_lance_grampo(itens, comando)
        if lance_id is None:
            return None
        la = dono.lance_processado(self.edificio, pilar, lance_id)
        if la is None or getattr(la.resultado, "escolha", None) is None:
            self.mensagem.setText(f"{comando}: o lance de {pilar.nome} não foi dimensionado")
            return None
        try:
            barras = vs.barras_do_desenho(self.vista.doc, lance_id, pdt.N_BARRA_CORTE)
        except ValueError as erro:
            self.mensagem.setText(f"{comando}: {erro}")
            return None
        base = la.resultado.escolha.secao
        aco = base.barras[0].aco
        secao = replace(base, barras=[Barra(x, y, phi, aco) for x, y, phi in barras])
        return f"{pilar.nome} {lances[lance_id]}", secao, la

    def verificar_secao(self) -> bool:
        """«Verificar seção» (pedido do Eng. Rodrigo, 22/11/2026): as barras como estão no desenho contra as
        solicitações do lance (Md,tot), no formato do relatório do TQS (`pilares.verificar_secao`)."""
        from estructo.pilares import verificar_secao as vs
        achado = self.secao_do_desenho("Verificar seção")
        if achado is None:
            return False
        titulo, secao, la = achado
        taxa = self.parent().opcoes_do_pilar(self.edificio, self.pilar_do_detalhe(), la.lance_id).taxa_maxima   # D-2065
        r = vs.verificar(secao, [(b.x, b.y, b.bitola_mm) for b in secao.barras], la.resultado.solicitacoes, taxa)
        self.mensagem.setText(f"{titulo}: {'atende' if r.ok else 'NÃO atende'}")
        self.mostrar_verificacao_secao(f"Verificar seção · {titulo}", r.ok, vs.linhas(r))
        return True

    def mostrar_verificacao_secao(self, titulo: str, atende: bool, linhas) -> None:
        """O relatório numa janela de texto em fonte fixa (gancho dos testes)."""
        from PySide6.QtGui import QFontDatabase
        from PySide6.QtWidgets import QDialog, QDialogButtonBox, QPlainTextEdit, QVBoxLayout
        dlg = QDialog(self)
        dlg.setObjectName("verificacaoSecaoPilar")
        dlg.setWindowTitle(titulo)
        texto = QPlainTextEdit("\n".join(linhas))
        texto.setReadOnly(True)
        texto.setFont(QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont))
        botoes = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        botoes.button(QDialogButtonBox.StandardButton.Close).setText("Fechar")
        botoes.rejected.connect(dlg.reject)
        lay = QVBoxLayout(dlg)
        lay.addWidget(texto)
        lay.addWidget(botoes)
        dlg.resize(720, 640)
        dlg.exec()

    def efeitos_locais(self) -> bool:
        """«Efeitos locais» (pedido do Eng. Rodrigo, 22/11/2026): o visualizador de interação do lance (superfície
        resistente em 3D, curva Mx-My no N de cada caso, tensões na seção) com as barras como estão no desenho e as
        solicitações de 1ª e 2ª ordem."""
        achado = self.secao_do_desenho("Efeitos locais")
        if achado is None:
            return False
        titulo, secao, la = achado
        self.abrir_visualizador_pilar(titulo, secao, la.resultado.solicitacoes)
        return True

    def abrir_visualizador_pilar(self, titulo: str, secao, solicitacoes) -> None:
        """Gancho dos testes: abre o `VisualizadorInteracao` numa janela própria."""
        from PySide6.QtCore import Qt

        from estructo_ui.pilares.visualizador import VisualizadorInteracao
        v = VisualizadorInteracao(secao, solicitacoes, titulo=titulo, parent=self)
        v.setWindowFlag(Qt.WindowType.Window, True)
        v.resize(1200, 760)
        v.show()
        self._visualizador_pilar = v

    def perguntar_quantidade_polar(self) -> int | None:
        """Quantas barras na distribuição polar (gancho dos testes)."""
        from PySide6.QtWidgets import QInputDialog
        n, ok = QInputDialog.getInt(self, "Barras em círculo", "Quantidade de barras:", 6, 1, 99)
        return n if ok else None

    def perguntar_modo_grampo(self) -> str | None:
        """«todas», «manual» ou None (gancho dos testes)."""
        from PySide6.QtWidgets import QMessageBox
        caixa = QMessageBox(QMessageBox.Icon.Question, "Adicionar grampo", "Onde adicionar os grampos?",
                            QMessageBox.StandardButton.Cancel, self)
        todas = caixa.addButton("Em todas as barras (exceto as de canto)", QMessageBox.ButtonRole.AcceptRole)
        manual = caixa.addButton("Manual: escolher as duas barras", QMessageBox.ButtonRole.AcceptRole)
        caixa.exec()
        return "todas" if caixa.clickedButton() is todas else "manual" if caixa.clickedButton() is manual else None

    def perguntar_lance_grampo(self, lances, titulo: str = "Adicionar grampo") -> str | None:
        from PySide6.QtWidgets import QInputDialog
        rotulos = [r for _l, r in lances]
        t, ok = QInputDialog.getItem(self, titulo, "Lance:", rotulos, 0, False)
        return lances[rotulos.index(t)][0] if ok else None

    _tipo_pelas_barras = "fechado"

    def inserir_estribo_pelas_barras(self) -> bool:
        """Botão «Estribo pelas barras» (TQS V26, «Inserir estribo fechado»): escolhe as barras e Enter."""
        if self.pilar_do_detalhe() is None:
            self.mensagem.setText("Estribo pelas barras: o detalhe não é de um pilar do modelo")
            return False
        self._tipo_pelas_barras = "fechado"
        return self.usar("Estribo pelas barras")

    def estribo_pelas_barras(self, ids, tipo: str) -> bool | str:
        """As barras escolhidas na seção (TQS V26, 28/11/2026). Duas barras numa linha: o grampo entre elas, como o
        «Grampo manual». Senão o estribo fechado em volta do retângulo de índices das barras escolhidas, no referencial
        do lance; recusa o que repete o estribo do lance (todas as barras) e barras de lances diferentes. Devolve o
        motivo quando recusa."""
        if tipo == "grampo":
            if len(ids) != 2:
                return "o grampo liga duas barras: escolha duas e Enter"
            self._tipo_pelas_barras = "fechado"
            return self.grampo_manual(ids)
        mapa = (self.vista.doc.aplicacao or {}).get("barras_secao") or {}
        barras = [mapa.get(i) for i in ids]
        if len(barras) < 2 or any(b is None for b in barras):
            return "escolha ao menos duas barras da seção"
        if len({b["lance"] for b in barras}) != 1:
            return "as barras precisam ser da mesma seção (do mesmo lance)"
        a = barras[0]
        i0, i1 = min(b["i"] for b in barras), max(b["i"] for b in barras)
        j0, j1 = min(b["j"] for b in barras), max(b["j"] for b in barras)
        if i0 == i1 or j0 == j1:            # duas barras numa linha: o grampo entre elas, como no «Inserir grampo»
            if len(ids) != 2:
                return "barras numa linha só: escolha duas (o grampo) ou barras de duas linhas (o estribo)"
            return self.grampo_manual(ids)
        if (i0, j0, i1, j1) == (0, 0, a["nx"] - 1, a["ny"] - 1):
            return "essas barras já estão no estribo do lance"
        if a["girada"]:                                         # índices no referencial do lance
            i0, j0, i1, j1 = j0, i0, j1, i1
        pilar = self.pilar_do_detalhe()
        self.grampo_pedido = (pilar.id, a["lance"], {"estribo": ["fechado", i0, j0, i1, j1]})
        self.pedir_ao_modelo()
        return True

    def grampo_manual(self, ids) -> bool | str:
        """As duas barras escolhidas na seção, de faces diferentes: alinhadas em faces opostas, o grampo reto (em pé ou
        deitado); senão, inclinado (pedido de 22/11/2026). Grava no pilar e quem abriu o editor refaz o detalhe. Devolve
        o motivo quando recusa."""
        mapa = (self.vista.doc.aplicacao or {}).get("barras_secao") or {}
        a, b = (mapa.get(i) for i in ids)
        if a is None or b is None:
            return "clique nas barras da seção do pilar"
        if a["lance"] != b["lance"]:
            return "as duas barras precisam ser da mesma seção (do mesmo lance)"
        nx, ny = a["nx"], a["ny"]

        def faces(q):
            return ({"baixo"} if q["j"] == 0 else set()) | ({"cima"} if q["j"] == ny - 1 else set()) | \
                ({"esquerda"} if q["i"] == 0 else set()) | ({"direita"} if q["i"] == nx - 1 else set())
        if faces(a) & faces(b):
            return "as duas barras estão na mesma face; o grampo liga barras de faces opostas"
        if a["i"] == b["i"] and 0 < a["i"] < nx - 1 and {a["j"], b["j"]} == {0, ny - 1}:
            par = ("y" if a["girada"] else "x", a["i"])               # em pé no desenho
        elif a["j"] == b["j"] and 0 < a["j"] < ny - 1 and {a["i"], b["i"]} == {0, nx - 1}:
            par = ("x" if a["girada"] else "y", a["j"])               # deitado no desenho
        else:                                                         # inclinado (Eng. Rodrigo, 22/11/2026)
            ia, ja, ib, jb = a["i"], a["j"], b["i"], b["j"]
            if a["girada"]:                                           # índices no referencial do lance
                ia, ja, ib, jb = ja, ia, jb, ib
            par = ("d", ia, ja, ib, jb)
        pilar = self.pilar_do_detalhe()
        if pilar is None:
            return "o detalhe não é de um pilar do modelo"
        self.grampo_pedido = (pilar.id, a["lance"], {"par": list(par)})
        self.pedir_ao_modelo()
        return True

    def perguntar_alojamento(self, pilar, lances, alternativas):
        """Janela: o lance e, nele, os alojamentos que atendem (o atual marcado); (lance, dict do arranjo) ou None.
        `lances`: [(lance_id, rótulo, arranjo atual)]; `alternativas(lance_id)`: [`alojamento.Alternativa`]."""
        from PySide6.QtWidgets import (QComboBox, QDialog, QDialogButtonBox, QLabel, QListWidget, QListWidgetItem,
                                       QVBoxLayout)

        from estructo.pilares import alojamento as al
        dlg = QDialog(self)
        dlg.setWindowTitle(f"Escolher alojamento — {pilar.nome}")
        dlg.resize(620, 420)
        col = QVBoxLayout(dlg)
        combo = QComboBox()
        for lid, rotulo, _atual in lances:
            combo.addItem(rotulo, lid)
        lista = QListWidget()
        info = QLabel("Arranjos que atendem aos esforços solicitantes do lance (flexo-compressão com 2ª ordem, "
                      "espaçamentos, armadura mínima e máxima, estribo), na ordem de preferência do dimensionamento.")
        info.setWordWrap(True)
        col.addWidget(QLabel("Lance"))
        col.addWidget(combo)
        col.addWidget(info)
        col.addWidget(lista, 1)
        dados: dict = {}

        def carregar():
            lid = combo.currentData()
            atual = next((a for k, _r, a in lances if k == lid), None)
            lista.clear()
            alts = alternativas(lid) or []
            dados[lid] = alts
            for a in alts:
                marca = "  (atual)" if atual is not None and a.arranjo == atual else ""
                it = QListWidgetItem(a.texto + marca)
                it.setData(256, al.como_dict(a.arranjo))
                lista.addItem(it)
            if not alts:
                lista.addItem("Nenhum outro arranjo atende a este lance.")
        combo.currentIndexChanged.connect(lambda _i: carregar())
        carregar()
        botoes = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        botoes.accepted.connect(dlg.accept)
        botoes.rejected.connect(dlg.reject)
        col.addWidget(botoes)
        if not dlg.exec() or lista.currentItem() is None or lista.currentItem().data(256) is None:
            return None
        return combo.currentData(), lista.currentItem().data(256)

    def proxima_letra_de_corte(self) -> str:
        """A letra seguinte às dos cortes do detalhe («Corte A» → «B»)."""
        usadas = set()
        for o in self.vista.doc.objetos:
            t = getattr(o.anotacao, "texto", "") if o.anotacao is not None else ""
            if t and t.startswith("Corte "):
                usadas.add(t[6:].strip())
        k = 0
        while True:
            letra = chr(ord("A") + k % 26) * (1 + k // 26)
            if letra not in usadas:
                return letra
            k += 1

    def corte_em(self, ponto) -> bool | None:
        """«Adicionar corte» (pedido do Eng. Rodrigo, 23/11/2026): a posição clicada ao longo da viga e o nome (a letra
        seguinte sugerida; Enter confirma); quem abriu o editor grava na viga e refaz o detalhe."""
        _pav, viga = self._viga_do_detalhe()
        if viga is None:
            self.mensagem.setText("O detalhe não é de uma viga do modelo")
            return False
        topo = self.vista.doc.aplicacao["elevacao_topo"]
        if not (topo - viga.h - 0.6 <= ponto[1] <= topo + 0.6):
            return None
        nome = self.perguntar_nome_corte(self.proxima_letra_de_corte())
        if not nome:
            return False
        self.corte_pedido = {"s": round(float(ponto[0]), 3), "nome": nome.strip()}
        self.pedir_ao_modelo()
        return True

    # --- aba «Protensão» (W.7, 23/11/2026) -------------------------------------------------------------------------
    def protensao_em(self, ferramenta: str, pontos) -> bool:
        """Os cliques da ferramenta de cabos viram a ação do editor de cabos do VigaCalc (`protensao.editor.acao`);
        quem abriu o editor grava na viga (comando `alterar`) e refaz o detalhe pelo cálculo."""
        from estructo.protensao import editor as ped
        info = ped.info_do_documento(self.vista.doc)
        if info is None:
            prot = (self.vista.doc.aplicacao or {}).get("protensao", {})
            if prot.get("cabos_gerados") is False:          # tarja «CABOS NÃO GERADOS» (11/12/2026)
                raise cd.ComandoRecusado("Cabos não gerados: use «Gerar elevação e detalhamento dos cabos»")
            erro = prot.get("erro")
            raise cd.ComandoRecusado(f"Cabos sem detalhe: {erro}" if erro else "O detalhe não tem cabos")
        try:
            acao = ped.acao(ferramenta, pontos, info)
        except ped.ForaDoAlvo as fora:
            raise cd.ComandoRecusado(str(fora)) from None
        return self.pedir_protensao(acao)

    def pedir_protensao(self, acao: dict) -> bool:
        self.protensao_pedido = acao
        self.pedir_ao_modelo()
        return True

    def gerar_cabos_da_viga(self, preservar: bool | None = None) -> bool:
        """«Gerar elevação e detalhamento dos cabos» (pedido do Eng. Rodrigo, 11/12/2026): pergunta se preserva as
        edições manuais dos cabos (`protensao.gerar_cabos.PERGUNTA`); quem abriu o editor refaz o detalhe desta viga
        (passiva, elevação e detalhe dos cabos) pelo cálculo de agora e, com o detalhe novo, abre a armadura e os cabos
        em 3D («Ferros em 3D»)."""
        from estructo.protensao import gerar_cabos as gc
        if preservar is None:
            r = QMessageBox.question(self, gc.TITULO, gc.PERGUNTA, QMessageBox.StandardButton.Yes
                                     | QMessageBox.StandardButton.No | QMessageBox.StandardButton.Cancel,
                                     QMessageBox.StandardButton.Yes)
            if r == QMessageBox.StandardButton.Cancel:
                return False
            preservar = r == QMessageBox.StandardButton.Yes
        self.abrir_3d_depois = True
        return self.pedir_protensao({"tipo": "gerar_cabos", "preservar": bool(preservar)})

    def alternar_diagramas_da_viga(self) -> bool:
        """V.8a: liga e desliga os diagramas embaixo do detalhe da viga, alinhados com a elevação."""
        from estructo_ui.janelas.diagramas_do_detalhe import DiagramasDoDetalhe
        if self.diagramas is None:
            self.diagramas = DiagramasDoDetalhe(self.vista, lambda viga: self.esforcos_da_viga(viga))
            self.diagramas.hide()
            self.divisao.addWidget(self.diagramas)
        ligar = self.diagramas.isHidden()
        self.diagramas.setVisible(ligar)
        if ligar:
            self.diagramas.atualizar()
            altura = self.divisao.height()
            self.divisao.setSizes([altura * 11 // 20, altura * 9 // 20])
            QTimer.singleShot(0, self.diagramas.painel.alinhar_a_viga)
        botao = self.ribbon.botoes.get("editor.diagramas_viga")
        if botao is not None:
            botao.setChecked(ligar)
        return True

    def esforcos_da_viga(self, _viga_id):
        """(DiagramasViga ou None, aviso); quem abriu o editor troca por uma que lê o processamento."""
        return None, "Sem os esforços: abra o detalhe pelo projeto processado."

    def diagramas_da_protendida(self) -> bool:
        """«Diagramas» da aba Protensão: a tela «Diagramas da viga» com a elevação dos cabos (quem abriu o editor)."""
        self.diagramas_pedido = True
        if hasattr(self, "accept"):
            self.accept()
        return True

    def _na_viga(self, ponto) -> bool | None:
        """True se o ponto está na altura da elevação da viga do detalhe; False (com mensagem) sem viga do modelo."""
        _pav, viga = self._viga_do_detalhe()
        if viga is None:
            self.mensagem.setText("O detalhe não é de uma viga do modelo")
            return False
        topo = self.vista.doc.aplicacao["elevacao_topo"]
        return topo - viga.h - 0.6 <= ponto[1] <= topo + 0.6

    def _s(self, x: float) -> float:
        """Posição ao longo da viga (m): o x da elevação no documento."""
        return round(float(x), 3)

    def _estribo_em(self, x: float):
        """A faixa de estribos (da armação de cálculo) que contém x; None se não há."""
        from estructo.aplicacoes.viga_desenho import ESTRIBOS_DA_APLICACAO
        faixas = (self.vista.doc.aplicacao or {}).get(ESTRIBOS_DA_APLICACAO) or []
        return next((f for f in faixas if f["s0"] - 1e-6 <= x <= f["s1"] + 1e-6), None)

    def faixa_de_estribos_em(self, xs) -> bool | None:
        """«Adicionar faixa de estribos» (pedido do Eng. Rodrigo, 23/11/2026): dois pontos segmentam a faixa existente
        e criam uma faixa entre eles; um ponto e Enter dividem a faixa ali. A edição fica na viga e o detalhe se refaz."""
        if self._viga_do_detalhe()[1] is None:
            self.mensagem.setText("O detalhe não é de uma viga do modelo")
            return False
        if len(xs) == 2 and abs(xs[1] - xs[0]) < 0.05:
            self.mensagem.setText("Faixa de estribos: os dois pontos precisam estar a pelo menos 5 cm um do outro")
            return False
        if self._estribo_em(xs[0]) is None and self._estribo_em(xs[-1]) is None:
            return None
        if len(xs) == 2:
            self.juntar_pedido = {"modo": "faixa_estribo", "s0": self._s(xs[0]), "s1": self._s(xs[1])}
        else:
            self.juntar_pedido = {"modo": "dividir_estribo", "s": self._s(xs[0])}
        self.pedir_ao_modelo()
        return True

    def editar_faixa_em(self, ponto) -> bool | None:
        """«Editar faixa de estribos» (pedido do Eng. Rodrigo, 23/11/2026): bitola e espaçamento da faixa clicada."""
        if self._viga_do_detalhe()[1] is None:
            self.mensagem.setText("O detalhe não é de uma viga do modelo")
            return False
        if not self._na_viga(ponto):
            return None
        faixa = self._estribo_em(float(ponto[0]))
        if faixa is None:
            return None
        r = self.perguntar_faixa(faixa)
        if r is None:
            return False
        if isinstance(r, dict):
            phi, s_cm, extra = r["phi"], r["s"], {k: r[k] for k in ("ramos", "tipo") if r.get(k)}
        else:
            (phi, s_cm), extra = r, {}
        self.juntar_pedido = {"modo": "editar_estribo", "s": self._s(ponto[0]), "phi": float(phi),
                              "espacamento": float(s_cm), **extra}
        self.pedir_ao_modelo()
        return True

    def _faixas_de_estribos(self) -> list:
        from estructo.aplicacoes.viga_desenho import ESTRIBOS_DA_APLICACAO
        return [f for f in (self.vista.doc.aplicacao or {}).get(ESTRIBOS_DA_APLICACAO) or [] if not f.get("suspensao")]

    def _fronteiras(self) -> list[float]:
        fs = self._faixas_de_estribos()
        return sorted({round(f["s1"], 4) for f in fs if any(abs(o["s0"] - f["s1"]) <= 1e-6 for o in fs)})

    def fronteira_perto(self, x: float) -> float | None:
        """«Mover fronteira» (VIEMF do TQS V26, 28/11/2026): a fronteira da faixa clicada mais perto do clique (a de uma
        das duas pontas dela onde começa outra faixa); None fora das faixas ou sem fronteira."""
        if self._viga_do_detalhe()[1] is None:
            self.mensagem.setText("O detalhe não é de uma viga do modelo")
            return None
        faixa = self._estribo_em(float(x))
        if faixa is None:
            return None
        pontas = [s for s in self._fronteiras() if abs(s - faixa["s0"]) <= 1e-6 or abs(s - faixa["s1"]) <= 1e-6]
        return min(pontas, key=lambda s: abs(s - x)) if pontas else None

    def mover_fronteira_em(self, s: float, para: float) -> bool | None:
        """A fronteira `s` vai a `para` (m); None se uma das faixas ficaria com menos de 5 cm. A edição fica na viga e o
        detalhe se refaz pelo cálculo (`juncao._mover_fronteira`)."""
        from estructo.vigas.juncao import FAIXA_MINIMA
        fs = self._faixas_de_estribos()
        esq = [f["s0"] for f in fs if abs(f["s1"] - s) <= 1e-6]
        dir_ = [f["s1"] for f in fs if abs(f["s0"] - s) <= 1e-6]
        if not esq or not dir_ or not (max(esq) + FAIXA_MINIMA - 1e-9 <= para <= min(dir_) - FAIXA_MINIMA + 1e-9):
            return None
        self.juntar_pedido = {"modo": "mover_fronteira_estribo", "s": self._s(s), "para": self._s(para)}
        self.pedir_ao_modelo()
        return True

    def impor_bitola(self) -> bool:
        """«Impor bitola» (janela «Imposição de bitolas» do TQS V26, 28/11/2026; D-726): a φ por seção da flexão vai à
        viga (`Viga.bitolas_impostas`) e a viga se reprocessa; «Cálculo» devolve a seção à bitola do dimensionamento."""
        from estructo.aplicacoes.viga_desenho import SECOES_DA_APLICACAO
        viga = self._viga_do_detalhe()[1]
        secoes = (self.vista.doc.aplicacao or {}).get(SECOES_DA_APLICACAO) if viga is not None else None
        if not secoes:
            self.mensagem.setText("Impor bitola: o detalhe não é de uma viga calculada do modelo")
            return False
        r = self.perguntar_bitolas(viga.nome, secoes, dict(viga.bitolas_impostas or {}))
        if r is None or r == dict(viga.bitolas_impostas or {}):
            return False
        self.bitolas_pedido = r
        self.pedir_ao_modelo()
        return True

    def perguntar_bitolas(self, nome: str, secoes: list, impostas: dict) -> dict | None:
        from PySide6.QtWidgets import QDialog

        from estructo_ui.janelas.impor_bitolas import JanelaImporBitolas
        janela = JanelaImporBitolas(nome, secoes, impostas, self)
        return janela.valores() if janela.exec() == QDialog.DialogCode.Accepted else None

    def _pele_da_marca(self, marca: int):
        from estructo.aplicacoes.viga_desenho import PELE_DA_APLICACAO
        return next((p for p in (self.vista.doc.aplicacao or {}).get(PELE_DA_APLICACAO) or []
                     if p["marca"] == marca), None)

    def armadura_lateral_em(self, xs) -> bool | None:
        """«Armadura lateral» (pedido do Eng. Rodrigo, 23/11/2026): o trecho entre os dois pontos; a janela pede bitola,
        espaçamento acima e abaixo do CG e dobra em cada ponta. A edição fica na viga e o detalhe se refaz."""
        if self._viga_do_detalhe()[1] is None:
            self.mensagem.setText("O detalhe não é de uma viga do modelo")
            return False
        if abs(xs[1] - xs[0]) < 0.05:
            self.mensagem.setText("Armadura lateral: os dois pontos precisam estar a pelo menos 5 cm um do outro")
            return False
        dados = self.perguntar_lateral({"phi": 8.0, "s_acima": 10.0, "s_abaixo": 10.0, "dobra_e": False,
                                        "dobra_d": False})
        if not dados:
            return False
        self.juntar_pedido = {"modo": "armadura_lateral", "s0": self._s(xs[0]), "s1": self._s(xs[1]),
                              **{k: dados[k] for k in ("phi", "s_acima", "s_abaixo", "dobra_e", "dobra_d")}}
        self.pedir_ao_modelo()
        return True

    def editar_armadura_lateral(self, pele: dict) -> bool:
        """Duplo clique na barra da pele: os mesmos dados da «Armadura lateral», no trecho da barra."""
        atual = {"phi": pele["phi"], "s_acima": pele["s_acima"] or 10.0, "s_abaixo": pele["s_abaixo"] or 10.0,
                 "dobra_e": pele["dobra_e"], "dobra_d": pele["dobra_d"]}
        dados = self.perguntar_lateral(atual)
        if not dados:
            return False
        self.juntar_pedido = {"modo": "armadura_lateral", "s0": self._s(pele["s0"]), "s1": self._s(pele["s1"]),
                              **{k: dados[k] for k in ("phi", "s_acima", "s_abaixo", "dobra_e", "dobra_d")}}
        self.pedir_ao_modelo()
        return True

    def perguntar_lateral(self, atual: dict) -> dict | None:
        """Janela da armadura lateral: bitola (CA-50 nominais), espaçamentos (cm) e dobras; None = cancelou."""
        from PySide6.QtWidgets import QCheckBox, QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox, QFormLayout

        from estructo.desenho.ferros import BITOLAS
        dlg = QDialog(self)
        dlg.setWindowTitle("Armadura lateral")
        form = QFormLayout(dlg)
        bit = QComboBox()
        for b in BITOLAS["50A"]:
            if b <= 16:
                bit.addItem(f"{b:g}".replace(".", ","), b)
        bit.setCurrentIndex(max(0, bit.findData(atual["phi"])))
        campos = {}
        for k, rot in (("s_acima", "Espaçamento acima do CG"), ("s_abaixo", "Espaçamento abaixo do CG")):
            c = QDoubleSpinBox()
            c.setRange(5.0, 35.0)
            c.setDecimals(1)
            c.setSuffix(" cm")
            c.setValue(float(atual[k]))
            campos[k] = c
        dobras = {k: QCheckBox(rot) for k, rot in (("dobra_e", "Dobra na ponta inicial"),
                                                   ("dobra_d", "Dobra na ponta final"))}
        for k, cx in dobras.items():
            cx.setChecked(bool(atual[k]))
        form.addRow("Bitola (mm)", bit)
        form.addRow("Espaçamento acima do CG", campos["s_acima"])
        form.addRow("Espaçamento abaixo do CG", campos["s_abaixo"])
        form.addRow(dobras["dobra_e"])
        form.addRow(dobras["dobra_d"])
        botoes = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        botoes.accepted.connect(dlg.accept)
        botoes.rejected.connect(dlg.reject)
        form.addRow(botoes)
        if not dlg.exec():
            return None
        return {"phi": bit.currentData(), "s_acima": campos["s_acima"].value(), "s_abaixo": campos["s_abaixo"].value(),
                "dobra_e": dobras["dobra_e"].isChecked(), "dobra_d": dobras["dobra_d"].isChecked()}

    def perguntar_faixa(self, faixa: dict):
        """Janela da faixa como a do TQS V26: {phi, s, ramos, tipo} ou None (`janelas.faixa_estribos`)."""
        from PySide6.QtWidgets import QDialog

        from estructo_ui.janelas.faixa_estribos import JanelaFaixaEstribos
        janela = JanelaFaixaEstribos(faixa, self)
        return janela.valores() if janela.exec() == QDialog.DialogCode.Accepted else None

    def perguntar_nome_corte(self, sugestao: str) -> str | None:
        from PySide6.QtWidgets import QInputDialog
        t, ok = QInputDialog.getText(self, "Adicionar corte", "Nome do corte (Enter confirma a letra sugerida):",
                                     text=sugestao)
        return t if ok and t.strip() else None

    def verificar_furo_em(self, ponto) -> bool | None:
        """«Verificar furo» (pedido do Eng. Rodrigo, 23/11/2026): a seção remanescente contra os esforços solicitantes
        (13.2.5.1 e modelo de dois banzos), pelo processamento global das vigas."""
        viga, furo = self._furo_no_ponto(ponto)
        if furo is None:
            return None
        dono = self.parent()
        if not hasattr(dono, "verificacao_do_furo"):
            self.mensagem.setText("Verificar furo: só com o projeto aberto")
            return False
        r = dono.verificacao_do_furo(self.edificio, viga.id, furo.nome)
        if r is None:
            self.mensagem.setText(f"Verificar furo: a {viga.nome} não foi dimensionada")
            return False
        atende, linhas = r
        self.mensagem.setText(f"Furo {furo.nome}: {'atende' if atende else 'NÃO atende'}")
        self.mostrar_verificacao_furo(f"Verificar furo {furo.nome}", atende, linhas)
        return True

    def mostrar_verificacao_furo(self, titulo: str, atende: bool, linhas) -> None:
        """A verificação numa janela (gancho dos testes)."""
        from PySide6.QtWidgets import QMessageBox
        caixa = QMessageBox(QMessageBox.Icon.Information if atende else QMessageBox.Icon.Warning, titulo,
                            "\n".join(linhas), QMessageBox.StandardButton.Ok, self)
        caixa.exec()

    def editar_furo_em(self, ponto) -> bool | None:
        """«Editar furo» (pedido do Eng. Rodrigo, 23/11/2026): geometria, posição, formato e distância à face superior
        ou inferior; o editor fecha e quem o abriu altera o furo e refaz o detalhe pelo cálculo."""
        viga, furo = self._furo_no_ponto(ponto)
        if furo is None:
            return None
        campos = self.perguntar_furo(furo)
        if not campos:
            return False
        self.furo_editado_pedido = (furo.id, campos)
        self.pedir_ao_modelo()
        return True

    def perguntar_furo(self, furo) -> dict | None:
        """Janela do furo: formato, posição (m), largura e altura (cm), referência e distância à face (cm)."""
        from PySide6.QtWidgets import (QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox, QFormLayout)

        from estructo.modelo.elementos import FORMATOS_FURO, REFERENCIAS_FURO
        dlg = QDialog(self)
        dlg.setWindowTitle(f"Editar furo {furo.nome}")
        f = QFormLayout(dlg)
        formato = QComboBox()
        formato.addItems(list(FORMATOS_FURO))
        formato.setCurrentText(furo.formato)

        def caixa(valor, mini, maxi, casas=1, sufixo=" cm"):
            c = QDoubleSpinBox()
            c.setRange(mini, maxi)
            c.setDecimals(casas)
            c.setSuffix(sufixo)
            c.setValue(valor)
            return c
        posicao = caixa(furo.posicao, -1000, 1000, 3, " m")
        largura = caixa(furo.largura * 100, 1, 500)
        altura = caixa(furo.altura * 100, 1, 500)
        referencia = QComboBox()
        referencia.addItems(list(REFERENCIAS_FURO))
        referencia.setCurrentText(furo.referencia)
        distancia = caixa(furo.distancia * 100, -500, 500)
        formato.currentTextChanged.connect(lambda t: altura.setEnabled(t != "Circular"))
        altura.setEnabled(furo.formato != "Circular")
        for rotulo, w in (("Formato", formato), ("Posição do centro ao longo da viga", posicao),
                          ("Largura (diâmetro no circular)", largura), ("Altura", altura),
                          ("Distância medida a partir de", referencia), ("Distância à face", distancia)):
            f.addRow(rotulo, w)
        botoes = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        botoes.accepted.connect(dlg.accept)
        botoes.rejected.connect(dlg.reject)
        f.addRow(botoes)
        if not dlg.exec():
            return None
        return {"formato": formato.currentText(), "posicao": round(posicao.value(), 4),
                "largura": round(largura.value() / 100, 4), "altura": round(altura.value() / 100, 4),
                "referencia": referencia.currentText(), "distancia": round(distancia.value() / 100, 4)}

    def furo_desenhado(self, a, b) -> bool:
        """Furo desenhado na elevação da viga (pedido do Eng. Rodrigo, 22/11/2026): pergunta se o furo também entra na
        planta do modelador; o editor fecha e quem o abriu cria o furo na viga e refaz o detalhe pelo cálculo."""
        from estructo.aplicacoes.viga_desenho import furo_do_retangulo
        edificio = getattr(self, "edificio", None)
        ap = self.vista.doc.aplicacao if isinstance(self.vista.doc.aplicacao, dict) else {}
        pav, viga = None, None
        if edificio is not None:
            for p in edificio.pavimentos:
                viga = next((v for v in p.vigas if v.id == ap.get("viga_id")), None)
                if viga is not None:
                    pav = p
                    break
        if viga is None:
            self.mensagem.setText("Inserir furo: o detalhe não é de uma viga do modelo")
            return False
        try:
            furo = furo_do_retangulo(self.vista.doc, viga, getattr(pav, "furos_viga", []), a, b)
        except ValueError as erro:
            self.mensagem.setText(f"Inserir furo: {erro}")
            return False
        furo.em_planta = self.perguntar_sim_nao(
            "Inserir furo", f"{furo.titulo()} na {viga.nome}.\n\nAdicionar o furo também na planta do modelador?")
        self.furo_pedido = (furo, pav.id)
        self.pedir_ao_modelo()
        return True

    def tipos_de_estribo(self):
        """(opções, tipo atual) do estribo do elemento do documento; (None, None) quando o elemento não tem a escolha.
        Viga do modelo: `Viga.tipo_estribo` entre os `TIPOS_ESTRIBO_VIGA` (D-413)."""
        from estructo.modelo.elementos import TIPOS_ESTRIBO_VIGA
        edificio = getattr(self, "edificio", None)
        ap = self.vista.doc.aplicacao if isinstance(self.vista.doc.aplicacao, dict) else {}
        viga_id = ap.get("viga_id")
        if edificio is None or not viga_id:
            return None, None
        viga = next((v for p in edificio.pavimentos for v in p.vigas if v.id == viga_id), None)
        return (TIPOS_ESTRIBO_VIGA, viga.tipo_estribo) if viga is not None else (None, None)

    def editar_forma_ferro(self, ident: str) -> bool:
        """Duplo clique no ferro (pedido do Eng. Rodrigo, 22/11/2026): desenho real, medidas, dobras e bitola numa
        janela; o que mudar vai pelo comando `editar_forma_ferro` (um desfazer)."""
        o = next((x for x in self.vista.doc.objetos if x.id == ident and x.ferro is not None), None)
        if o is None:
            return False
        if self._viga_do_detalhe()[1] is not None and (pele := self._pele_da_marca(o.ferro.marca)) is not None:
            return self.editar_armadura_lateral(pele)        # pele: a janela da armadura lateral (23/11/2026)
        valores = self.perguntar_forma_ferro(o.ferro)
        if valores is None:
            return False
        tipo = valores.pop("tipo_estribo", None)
        if tipo is not None:
            # o tipo do estribo é do elemento: a janela fecha e quem abriu o editor troca e refaz o detalhe
            self.tipo_estribo_pedido = tipo
            self.pedir_ao_modelo()
            return True
        feito = self.vista.comando_documento(cd.editar_forma_ferro, ident, **valores)
        if feito and valores.get("cotar_ponta") is False and cd.cotas_da_ponta(self.vista.doc, ident):
            # «Cotar ponta do ferro» desmarcado: as cotas da ponta saem (D-516; ligar é pela ferramenta, como o TQS)
            self.vista.comando_documento(cd.descotar_ponta, ident)
        if feito:
            self.mensagem.setText(f"N{valores.get('marca', o.ferro.marca)}: ferro alterado")
        return feito
