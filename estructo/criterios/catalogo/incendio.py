"""Critérios do catálogo: situação de incêndio (NBR 15200). Os nomes acompanham os critérios de incêndio do TQS; os
padrões também, salvo o método dos pilares comuns (D-2772). `estructo.incendio.verificacao.Criterios` lê cada chave
`incendio_<campo>`."""
from __future__ import annotations

from estructo.criterios.base import DefinicaoCriterio

_ESC = ("escritório", "edifício")
_AFETA = ("verificação em situação de incêndio",)
_MATERIAIS = ("Cal e areia", "Cimento e areia")
_G = "Incêndio"

CRITERIOS: tuple[DefinicaoCriterio, ...] = (
    DefinicaoCriterio("incendio_multiplicador", "Incêndio: esforço em incêndio ÷ esforço último sem vento", _G, 0.70, 0.30,
                      1.00, "adimensional", "NBR 15200, 8.1", _ESC, _AFETA),
    DefinicaoCriterio("incendio_metodo_pilares", "Incêndio: método dos pilares com mais de uma face exposta", _G,
                      "Método analítico (TRF)", 0, 0, "", "NBR 15200, 8.3", _ESC, _AFETA, tipo="escolha",
                      opcoes=("Método analítico (TRF)", "Tabelas por μfi (NBR 15200:2004)")),
    DefinicaoCriterio("incendio_limites_metodo_analitico",
                      "Incêndio: não dar como verificado o pilar fora dos limites do método analítico", _G, True, 0, 0, "",
                      "NBR 15200, 8.3", _ESC, _AFETA, tipo="sim/não"),
    DefinicaoCriterio("incendio_pilares_uma_face", "Incêndio: pilares com uma só face exposta ao fogo", _G, False, 0, 0, "",
                      "NBR 15200, tabela 12", _ESC, _AFETA, tipo="sim/não"),
    DefinicaoCriterio("incendio_paredes_uma_face", "Incêndio: pilares-parede com uma só face exposta ao fogo", _G, False, 0,
                      0, "", "NBR 15200, tabela 13", _ESC, _AFETA, tipo="sim/não"),
    DefinicaoCriterio("incendio_le_intermediario", "Incêndio: ℓe,fi ÷ ℓe dos lances intermediários (γz ≤ 1,1)", _G, 0.5, 0.3,
                      2.0, "adimensional", "NBR 15200, 8.3", _ESC, _AFETA),
    DefinicaoCriterio("incendio_le_ultimo", "Incêndio: ℓe,fi ÷ ℓe do último lance (γz ≤ 1,1)", _G, 0.7, 0.3, 2.0,
                      "adimensional", "NBR 15200, 8.3", _ESC, _AFETA),
    DefinicaoCriterio("incendio_le_nos_moveis", "Incêndio: ℓe,fi ÷ ℓe com nós móveis (γz > 1,1)", _G, 1.0, 0.3, 2.0,
                      "adimensional", "NBR 15200, 8.3", _ESC, _AFETA),
    DefinicaoCriterio("incendio_vao_unico_continuo", "Incêndio: viga de vão único como contínua ou de pórtico", _G, False, 0,
                      0, "", "NBR 15200, tabelas 4 e 5", _ESC, _AFETA, tipo="sim/não"),
    DefinicaoCriterio("incendio_corta_fogo", "Incêndio: exigir das lajes a espessura da função corta-fogo", _G, True, 0, 0,
                      "", "NBR 15200, 8.2.2", _ESC, _AFETA, tipo="sim/não"),
    *(d for nome, texto in (("vigas", "vigas"), ("lajes", "lajes"), ("pilares", "pilares")) for d in (
        DefinicaoCriterio(f"incendio_revestimento_{nome}", f"Incêndio: espessura do revestimento das {texto}".replace(
                          "das pilares", "dos pilares"), _G, 0.0, 0.0, 100.0, "comprimento_armadura", "NBR 15200, 8.2", _ESC,
                          _AFETA),
        DefinicaoCriterio(f"incendio_material_{nome}", f"Incêndio: argamassa do revestimento das {texto}".replace(
                          "das pilares", "dos pilares"), _G, "Cal e areia", 0, 0, "", "NBR 15200, 8.2", _ESC, _AFETA,
                          tipo="escolha", opcoes=_MATERIAIS))),
)

ELEMENTOS: dict[str, tuple[str, ...]] = {
    d.chave: tuple(e for e, partes in (("Vigas", ("vigas", "multiplicador", "vao_unico")),
                                       ("Pilares", ("pilares", "paredes", "multiplicador", "_le_", "analitico")),
                                       ("Lajes", ("lajes", "multiplicador", "corta_fogo")))
                   if any(x in d.chave for x in partes)) for d in CRITERIOS}
