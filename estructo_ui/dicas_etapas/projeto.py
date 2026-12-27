"""Dicas dos botões: Projeto (I2 da revisão do código, 10/12/2026: um arquivo por
etapa; `dicas_botoes.DICAS_BOTOES` junta todos)."""
from __future__ import annotations

from estructo_ui.dicas_etapas.comum import CTRL_Z, SEM_PROJETO

DICAS = {
    # --- Projeto --------------------------------------------------------------------------------------------------
    "projeto.edificio": "Abre os dados do edifício e a lista de pavimentos. Sem edifício no projeto, cria o primeiro.",
    "projeto.novo_edificio": "Cria um edifício novo no projeto: primeiro escolha o modelo de partida (template), "
                             "depois preencha os dados do edifício.",
    "projeto.unidades": "Unidades de cada grandeza do projeto (força, comprimento, tensão...) e as casas decimais "
                        "mostradas nas telas. O cálculo interno não muda.",
    "projeto.pavimentos": "Abre os dados do edifício na lista de pavimentos: nomes, níveis, pés-direitos, "
                          "repetições e tipos.",
    "projeto.materiais": "Concretos, aços e demais materiais do projeto, com as propriedades usadas no cálculo. "
                         + SEM_PROJETO,
    "projeto.perfis_e_materiais": "Central de perfis e materiais de aço: a biblioteca padrão por categorias, com as propriedades de cada "
                                  "perfil, e os perfis e aços do escritório, para criar, copiar e editar.",
    "projeto.durabilidade": "Classe de agressividade e cobrimentos do edifício (NBR 6118, item 7.4), por tipo de "
                            "elemento.",
    "projeto.incendio": "Requisitos de resistência ao fogo do edifício (NBR 15200): TRRF que o processamento "
                        "global confere em vigas, lajes e pilares.",
    "projeto.funcionalidades": "Liga e desliga as frentes do programa neste projeto (protensão, geotecnia, "
                               "volumetria...). As desligadas somem do ribbon.",
    "projeto.criterios": "Abre a Central de critérios: todas as opções de cálculo e de desenho do projeto, por "
                         "categoria, com o valor padrão ao lado.",
    "projeto.criterios_alterados": "Abre a Central de critérios mostrando só o que foi alterado em relação ao "
                                   "padrão.",
    "projeto.biblioteca_aplicar": "Aplica uma biblioteca do escritório (materiais e critérios) ao projeto, "
                                  "mostrando o antes e o depois. " + CTRL_Z,
    "projeto.biblioteca_salvar": "Grava os materiais e os critérios deste projeto como biblioteca do escritório, "
                                 "para usar em outros projetos.",
    "projeto.tabela_cargas": "Biblioteca de cargas do escritório (revestimentos, paredes, sobrecargas), usada nos "
                             "lançamentos de carga.",
    "programa.camadas": "Tabelas de conversão de camadas (layers) do escritório para DXF.",
    "projeto.esquema_plotagem": "Esquema de plotagem do edifício: cor, espessura e estado de cada elemento nas "
                                "plantas; exporta e importa o esquema.",
    "projeto.config_dwg": "Layers do DWG/DXF do edifício: começam iguais às da fôrma no esquema de plotagem e "
                          "podem ser trocadas.",
}
