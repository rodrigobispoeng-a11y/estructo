"""Critérios do catálogo: Modelagem, formas e aparência.

Item 8 da revisão de otimização (24/11/2026): o catálogo de `estructo.criterios` fica em um arquivo por
categoria; o pacote soma os arquivos na ordem de `catalogo.ARQUIVOS`. Sem Qt.
"""
from __future__ import annotations

from estructo.criterios.base import DefinicaoCriterio

# G.17: o que a cotagem automática pode cotar (estructo.desenho.cotagem_automatica.ESPECIES)
# CA.1 (10/12/2026, D-1480..D-1483): 4 lados, cadeias internas corridas e linhas além dos títulos no padrão; as
# cadeias de cada viga interna (G.17d) e os alinhamentos dos centros sem eixos de locação ficam como opção
COTAR_PADRAO = ("Faces dos pilares", "Eixos dos pilares", "Acumulada", "Total", "Aberturas", "Quatro lados",
                "Cadeias internas", "Linhas além dos títulos")
COTAR_OPCOES = (*COTAR_PADRAO[:5], "Vigas internas", "Alinhamentos sem eixos", *COTAR_PADRAO[5:])

CRITERIOS: tuple[DefinicaoCriterio, ...] = (
    DefinicaoCriterio("pilares_mapa_cores_superficie",
                      "Visualizador do pilar: mapa de cores da superfície de interação 3D (por N)", "Aparência",
                      "Turbo", 0.0, 0.0, "adimensional", "critério de aparência (pedido do Eng. Rodrigo, 13/11/2026)",
                      ("escritório", "edifício"), (), tipo="escolha",
                      opcoes=("Estructo", "Viridis", "Turbo", "Inferno", "Cividis", "Magma")),
    DefinicaoCriterio("pilares_opacidade_superficie",
                      "Visualizador do pilar: opacidade da superfície de interação 3D na envoltória (1 = opaca)",
                      "Aparência", 0.6, 0.1, 1.0, "adimensional",
                      "critério de aparência (pedido do Eng. Rodrigo, 14/11/2026)", ("escritório", "edifício"), ()),
    DefinicaoCriterio("pilares_mapa_cores_tensoes",
                      "Visualizador do pilar: mapa de cores das tensões", "Aparência", "Estructo", 0.0, 0.0,
                      "adimensional", "critério de aparência (pedido do Eng. Rodrigo, 12/11/2026)",
                      ("escritório", "edifício"), (), tipo="escolha",
                      opcoes=("Estructo", "Viridis", "Turbo", "Inferno", "Cividis", "Magma")),
    # cubo de navegação de todas as janelas 3D (Eng. Rodrigo, 26/11/2026: modelo único, 70 % de transparência)
    DefinicaoCriterio("vista3d_cubo_transparencia",
                      "Cubo de navegação das vistas 3D: transparência (0 = opaco; 0,70 = 70 % transparente)",
                      "Aparência", 0.70, 0.0, 0.95, "adimensional",
                      "critério de aparência (pedido do Eng. Rodrigo, 26/11/2026)", ("escritório", "edifício"), ()),
    DefinicaoCriterio("vista3d_cubo_tamanho",
                      "Cubo de navegação das vistas 3D: lado do quadro com as setas, em pixels da tela",
                      "Aparência", 150.0, 90.0, 300.0, "adimensional",
                      "critério de aparência (hipótese: tamanho da referência, 26/11/2026)",
                      ("escritório", "edifício"), ()),
    DefinicaoCriterio("vista3d_cubo_passo_giro",
                      "Cubo de navegação das vistas 3D: giro de cada clique nas setas, em graus",
                      "Aparência", 15.0, 1.0, 90.0, "adimensional",
                      "critério de aparência (hipótese: passo de 15°, 26/11/2026)", ("escritório", "edifício"), ()),
    DefinicaoCriterio("formas_viga_viga_distancia_maxima", "Viga × viga: distância máxima da ponta ao cruzamento",
                      "Formas", 0.50, 0.0, 5.0, "comprimento",
                      "critério de desenho de fôrmas (comando Viga x viga: 50 cm)",
                      ("escritório", "edifício"), ()),
    # thread «Interface e funções» (15/11/2026): Vigas › Retificar pelos eixos (hipótese D-392, item 1)
    DefinicaoCriterio("modelagem_retificar_tolerancia", "Retificar pelos eixos: distância máxima do vértice ao eixo",
                      "Modelagem", 0.10, 0.0, 1.0, "comprimento", "critério de modelagem (hipótese D-392)",
                      ("escritório", "edifício"), ()),
    # Lajes › Radier: espessura inicial da laje do radier (hipótese D-392, item 8; o usuário ajusta no painel)
    DefinicaoCriterio("modelagem_radier_espessura", "Radier: espessura inicial da laje", "Modelagem", 0.40, 0.10,
                      3.0, "comprimento", "critério de modelagem (hipótese D-392)", ("escritório", "edifício"), ()),
    # G.17 (pedido do Eng. Rodrigo, 05/12/2026): cotagem automática das plantas de fôrmas (hipótese D-1123)
    DefinicaoCriterio("formas_cotagem_cotar", "Cotagem automática: o que cotar", "Formas", COTAR_PADRAO, 0.0, 0.0,
                      "adimensional", "critério de desenho de fôrmas (hipótese D-1123)", ("escritório", "edifício"), (),
                      tipo="lista", opcoes=COTAR_OPCOES),
    DefinicaoCriterio("formas_cotagem_afastamento",
                      "Cotagem automática: da 1ª linha de cota ao desenho, em mm de papel", "Formas", 12.0, 2.0, 40.0,
                      "adimensional", "critério de desenho de fôrmas (hipótese D-1123)", ("escritório", "edifício"),
                      ()),
    DefinicaoCriterio("formas_cotagem_passo", "Cotagem automática: entre as linhas de cota, em mm de papel", "Formas",
                      7.0, 3.0, 30.0, "adimensional", "critério de desenho de fôrmas (hipótese D-1123)",
                      ("escritório", "edifício"), ()),
    # CA.1 (10/12/2026): envoltória das cadeias externas, medida nas fôrmas do TQS da OBRA-1 (hipótese D-1484)
    DefinicaoCriterio("formas_cotagem_degrau", "Cotagem automática: degrau do contorno que entra na cadeia externa",
                      "Formas", 0.10, 0.0, 1.0, "comprimento", "critério de desenho de fôrmas (hipótese D-1484)",
                      ("escritório", "edifício"), ()),
    DefinicaoCriterio("formas_cotagem_profundidade",
                      "Cotagem automática: profundidade máxima do elemento cotado de fora", "Formas", 5.0, 0.5, 50.0,
                      "comprimento", "critério de desenho de fôrmas (hipótese D-1484)", ("escritório", "edifício"),
                      ()),
    DefinicaoCriterio("formas_cotagem_profundidade_pontas",
                      "Cotagem automática: profundidade máxima nas pontas da cadeia externa", "Formas", 8.0, 0.5,
                      50.0, "comprimento", "critério de desenho de fôrmas (hipótese D-1484)",
                      ("escritório", "edifício"), ()),
)

# Categorias da Central em que cada critério aparece (sem entrada: só «Gerais»).
ELEMENTOS: dict[str, tuple[str, ...]] = {
    "formas_viga_viga_distancia_maxima": ("Formas", "Vigas"),   # J.15o
    "formas_cotagem_cotar": ("Formas",),                        # G.17
    "formas_cotagem_afastamento": ("Formas",),
    "formas_cotagem_passo": ("Formas",),
    "formas_cotagem_degrau": ("Formas",),                       # CA.1
    "formas_cotagem_profundidade": ("Formas",),
    "formas_cotagem_profundidade_pontas": ("Formas",),
    "modelagem_retificar_tolerancia": ("Modelagem", "Vigas"),
    "modelagem_radier_espessura": ("Modelagem", "Lajes"),
    "pilares_mapa_cores_tensoes": ("Pilares", "Aparência"),
    "pilares_mapa_cores_superficie": ("Pilares", "Aparência"),
    "pilares_opacidade_superficie": ("Pilares", "Aparência"),
    "vista3d_cubo_transparencia": ("Aparência",),
    "vista3d_cubo_tamanho": ("Aparência",),
    "vista3d_cubo_passo_giro": ("Aparência",),
}
