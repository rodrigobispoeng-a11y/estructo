"""Etapa 1 da ribbon, «Projeto» (I2 da revisão do código, 10/12/2026: um arquivo por etapa, para os
botões novos de uma frente não colidirem com os das outras em `ribbon.py`). Sem Qt."""
from __future__ import annotations

from estructo_ui.ribbon_dados import (
    COEFICIENTES,
    RIGIDEZ,
    AbaRibbon,
    Etapa,
    GrupoRibbon,
    _g,
    _p,
)

# R.13 (24/12/2026): «Critérios» (2 comandos) e «Bibliotecas» (6) entram na aba Projeto; tudo à vista sem trocar de aba
ETAPA = Etapa(1, "Projeto", "edificio", (
    AbaRibbon("Projeto", (
        GrupoRibbon("Dados", (_g("projeto.edificio", "Edifício", "edificio", palavras=("obra", "dados")),
                              _p("projeto.novo_edificio", "Novo edifício", "novo_edificio",
                                 palavras=("template", "criar edifício", "duplicar")),
                              _p("projeto.unidades", "Unidades", "unidades",
                                 palavras=("unidades", "tf", "kN", "SI", "casas decimais")),
                              _p("projeto.pavimentos", "Pavimentos", "pavimentos", palavras=("níveis", "pé-direito")))),
        # 22/11/2026 (Eng. Rodrigo): sem o botão Seções; a seção é do elemento, a lista da barra vem do modelo
        GrupoRibbon("Materiais e durabilidade", (_g("projeto.materiais", "Materiais", "materiais",
                                                    palavras=("concreto", "aço", "fck")),
                                                 _g("projeto.perfis_e_materiais", "Perfis e materiais", "perfis_e_materiais",
                                                    palavras=("perfil", "biblioteca de perfis", "catálogo", "laminado", "soldado", "dobrado",
                                                              "tubo", "aço estrutural", "parafuso", "eletrodo", "chumbador", "categoria")),
                                                 _p("projeto.durabilidade", "Durabilidade", "durabilidade",
                                                    palavras=("cobrimento", "agressividade")),
                                                 _p("projeto.incendio", "Incêndio", "incendio",
                                                    palavras=("TRRF", "fogo"), funcionalidade="incendio"))),
        GrupoRibbon("Funcionalidades", (_p("projeto.funcionalidades", "Funcionalidades", "funcionalidades",
                                           palavras=("protensão", "ligar", "desligar")),)),
        GrupoRibbon("Critérios", (_g("projeto.criterios", "Central de critérios", "criterios",
                                   palavras=("coeficientes", "parâmetros")),
                                _p("projeto.criterios_alterados", "Alterados do padrão", "criterios_alterados",
                                   palavras=("sobrescritas",))),
                    COEFICIENTES + RIGIDEZ + ("gama_z_nos_fixos", "flecha_denominador")),
        GrupoRibbon("Biblioteca do escritório", (_p("projeto.biblioteca_aplicar", "Aplicar biblioteca", "aplicar_biblioteca"),
                                                 _p("projeto.biblioteca_salvar", "Salvar como biblioteca", "salvar_biblioteca"))),
        GrupoRibbon("Tabela de cargas", (_g("projeto.tabela_cargas", "Tabela de cargas", "tabela_cargas",
                                            palavras=("NBR 6120", "biblioteca de cargas", "peso específico",
                                                      "revestimento", "sobrecarga")),)),
        GrupoRibbon("Camadas CAD", (_g("programa.camadas", "Camadas CAD", "camadas",
                                       palavras=("LAYERST", "layer", "DXF")),
                                    # J.14c: níveis, hachuras, linhas e penas dos três estados
                                    _p("projeto.esquema_plotagem", "Esquema de plotagem", "plotagem",
                                       palavras=(".LAYER", "penas", "níveis", "cores", "plotagem", "CTB")),
                                    # J.14d: layer, cor, tipo de linha e espessura no DWG
                                    _p("projeto.config_dwg", "Configuração do DWG", "config_dwg",
                                       palavras=("DWG", "DXF", "layer", "lineweight", "exportar")))),
    )),
))
