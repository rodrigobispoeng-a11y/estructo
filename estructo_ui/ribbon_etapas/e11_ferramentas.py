"""Etapa 11 da ribbon, «Ferramentas» (I2 da revisão do código, 10/12/2026: um arquivo por etapa, para os
botões novos de uma frente não colidirem com os das outras em `ribbon.py`). Sem Qt."""
from __future__ import annotations

from estructo_ui.ribbon_dados import (
    GRUPO_INTERFACE,
    AbaRibbon,
    Etapa,
    GrupoRibbon,
    _g,
    _p,
)

# Ferramentas (FER-01): era um menu na barra superior; virou etapa da ribbon junto das demais (pedido do
# Eng. Rodrigo, 09/11/2026). Sem atalho Ctrl+número (Ctrl+1 a Ctrl+0 ficam com as 10 etapas de projeto).
ETAPA = Etapa(11, "Ferramentas", "ferramentas", (
    AbaRibbon("Ferramentas", (
        GRUPO_INTERFACE,
        GrupoRibbon("Modelo", (_g("ferramentas.compactar", "Compactar modelo", "compactar",
                                  palavras=("backup", "zip", "arquivar")),
                               _g("ferramentas.restaurar", "Restaurar modelo", "restaurar",
                                  palavras=("backup", "descompactar")),
                               # pedido de 22/11/2026 (D-459): apagar processamento, desenhos e relatórios
                               _g("ferramentas.limpar_edificio", "Limpar edifício", "limpar_edificio",
                                  palavras=("limpar", "apagar resultados", "processamento", "desenhos",
                                            "relatórios", "listagens", "limpeza")))),
        # estabilidade (28/11/2026): versões guardadas pelo salvamento automático. Grupo próprio porque o grupo
        # Modelo já tem 3 botões grandes (limite da ribbon) com o «Limpar edifício».
        GrupoRibbon("Versões", (_g("ferramentas.versoes", "Versões anteriores", "versoes",
                                   palavras=("backup", "versão", "histórico", "voltar", "salvamento automático",
                                             "cópia de segurança")),)),
        GrupoRibbon("Editores", (_g("ferramentas.folhas", "Editor de folhas", "pranchas",
                                    palavras=("pranchas", "formato", "folha")),
                                 _g("ferramentas.listagens", "Editor de listagens", "listagem",
                                    palavras=("relatório", "tabela")))),
        # pedido de 10/11/2026 05h01: botão para medir distâncias (na planta de trabalho; sem planta, no 3D)
        GrupoRibbon("Medir", (_g("ferramentas.medir", "Medir distância", "distancia",
                                 palavras=("distância", "medida", "régua", "cota")),)),
        # 10/11/2026 05h11: primeira página da Central de estilos do modelador
        GrupoRibbon("Estilos", (_g("ferramentas.estilos_planta", "Estilos da planta", "estilos_planta",
                                   palavras=("eixo", "bolha", "tipo de linha", "cor", "letra",
                                             "central de estilos")),)),
        GrupoRibbon("Modelos de desenho", (_g("ferramentas.carimbos", "Carimbos", "carimbo",
                                              palavras=("selo", "legenda", "prancha")),
                                           _g("ferramentas.notas", "Notas", "notas",
                                              palavras=("observações", "texto padrão")),
                                           _g("ferramentas.blocos", "Blocos de detalhes", "blocos",
                                              palavras=("biblioteca", "catálogo", "detalhe típico")))),
    )),
    # P.12 (pedido do Eng. Rodrigo, 13/11/2026): calculadoras de dimensionamento isolado de elementos, fora do fluxo
    # do modelo, como os apps da família. Cada frente liga a sua com `definir_acao`; até lá o botão fica bloqueado
    # (P.10).
    AbaRibbon("Calculadora", (
        # MF (pedido do Eng. Rodrigo, 23/12/2026): análise por elementos finitos 2D e 3D, isolada como as demais
        GrupoRibbon("Análise", (_g("calculadora.mef", "Elementos finitos", "mef",
                                   palavras=("MEF", "tensões", "SAP2000", "casca", "pórtico", "viga-parede")),)),
        GrupoRibbon("Concreto armado", (_g("calculadora.viga", "Viga", "viga", palavras=("VigaCalc", "isolada")),
                                        _g("calculadora.pilar", "Pilar", "pilar", palavras=("isolado", "flexão")),
                                        _p("calculadora.secao_obliqua", "Seção oblíqua", "verificar_secao",
                                           palavras=("flexão composta oblíqua", "interação", "seção avulsa")),
                                        _g("calculadora.laje", "Laje", "laje", palavras=("isolada",)))),
        # P.12e2 e FR.8 (procedimento França 9406, D-1243) no mesmo grupo: a aba tem no máximo 8 grupos, e o Concreto
        # armado já tem 3 botões grandes
        GrupoRibbon("Vigas e ligações", (_g("calculadora.furo_viga", "Furo em viga", "furo_viga",
                                            palavras=("abertura", "tubo", "passagem", "shaft", "banzo")),
                                         _g("calculadora.chumbamento", "Chumbamento", "chumbamento",
                                            palavras=("concreto existente", "resina", "barra colada", "França")),
                                         _g("calculadora.consolo", "Consolo", "consolo",
                                            palavras=("console", "neoprene", "almofada", "elastômero", "pré-moldado")),
                                         _p("calculadora.dente", "Dente Gerber", "dente_gerber",
                                            palavras=("pré-moldado", "apoio", "ponta da viga", "extremidade", "recorte", "NBR 9062")),
                                         _p("calculadora.ligacao", "Ligação viga-pilar", "ligacao_9062",
                                            palavras=("pré-moldado", "semirrígida", "fator de engaste", "NBR 9062", "αR", "rigidez")),
                                         _p("calculadora.calice", "Cálice", "calice",
                                            palavras=("pré-moldado", "colarinho", "embutimento", "fundação", "NBR 9062")))),
        # Escada junto da punção: a aba tem no máximo 8 grupos
        GrupoRibbon("Lajes e escadas", (_g("calculadora.puncao", "Punção", "laje_ponto_interno",
                                           palavras=("CalcPunc", "pilar", "laje lisa")),
                                        _g("calculadora.escada", "Escada", "escada", palavras=("lance",)),
                                        _g("calculadora.escada_especial", "Escada especial", "escada_especial",
                                           palavras=("helicoidal", "caracol", "patamar", "balanço", "viga central",
                                                     "cascas")))),
        GrupoRibbon("Fundações", (_g("calculadora.sapata", "Sapata", "sapata", palavras=("SapataCalc",)),
                                  _g("calculadora.alavanca", "Viga alavanca", "viga_alavanca",
                                     palavras=("divisa", "SapataCalc")),
                                  _g("calculadora.bloco", "Bloco sobre estacas", "bloco_estacas",
                                     palavras=("FundaCalc", "Nokkentved", "estacas")),
                                  _p("calculadora.estaca", "Estaca", "estacas",
                                     palavras=("FundaCalc", "SPT", "Aoki", "Décourt", "capacidade de carga")),
                                  _p("calculadora.molas", "Molas de fundação", "vinculos_molas",
                                     palavras=("Winkler", "Steinbrenner", "Mindlin", "rigidez", "recalque", "ISE")))),
        GrupoRibbon("Contenções", (_g("calculadora.muro", "Muro de arrimo", "muro_arrimo",
                                      palavras=("MuroCalc", "empuxo")),
                                   _g("calculadora.reservatorio", "Reservatório", "reservatorio",
                                      palavras=("caixa d'água", "cisterna", "enterrado", "suspenso", "células")))),
        GrupoRibbon("Protensão", (_g("calculadora.viga_protendida", "Viga protendida", "cabos",
                                     palavras=("FNSvigas", "cabos")),
                                  _g("calculadora.laje_protendida", "Laje protendida", "laje_protendida",
                                     palavras=("cordoalhas", "cabos")))),
        # MET.5: o conversor divide o grupo com o aço porque a aba tem no máximo 8 grupos
        GrupoRibbon("Aço e unidades", (_g("calculadora.perfil_metalico", "Perfil metálico", "perfil_metalico",
                                          palavras=("aço", "NBR 8800", "viga I", "tubo", "terça", "W", "MetalCheck", "dobrado",
                                                    "formado a frio", "NBR 14762", "cartola", "linha de corrente")),
                                       _g("calculadora.ligacao_metalica", "Ligação metálica", "ligacao_metalica",
                                          palavras=("aço", "chapa de topo", "chapa simples", "emenda", "tala", "parafuso", "solda", "NBR 8800")),
                                       _p("calculadora.travessas", "Travessas", "travessas",
                                          palavras=("aço", "perfil duplo", "dois U", "dois I", "chapa espaçadora", "barra composta", "dupla cantoneira", "NBR 8800")),
                                       _p("calculadora.vento", "Vento", "vento",            # VN.1: só no edifício metálico
                                          palavras=("NBR 6123", "Notus", "galpão", "cobertura isolada", "shed", "telhado múltiplo", "muro",
                                                    "pressão", "sucção", "isopletas", "reservatório", "silo", "tanque", "chaminé", "cúpula", "torre",
                                                    "treliça", "cabo", "barra")),
                                       _g("calculadora.unidades", "Conversor", "unidades",
                                          palavras=("converter unidades", "tf", "kN", "kgf", "MPa", "pressão", "força")))),
    )),
))
