"""Critérios do catálogo: Piscinas (PS.1 e PS.2, 28/11/2026). Sem Qt.

Os padrões são os de `piscinas.analise.FatoresPiscina` e `piscinas.dimensionamento.CriteriosDimensionamento`; a
fonte de cada um está no rótulo de origem (o item da norma ou a dúvida que registra a hipótese).
"""
from __future__ import annotations

from estructo.criterios.base import _B_ESC, DefinicaoCriterio

_PISCINAS = ("análise global (esforços)", "dimensionamento de piscinas")
_G = "Piscinas"

CRITERIOS: tuple[DefinicaoCriterio, ...] = (
    DefinicaoCriterio("piscinas_gama_agua", "Piscinas: γf da água interna (nível do extravasor)", _G, 1.2, 1.0, 1.6,
                      "adimensional", "NBR 6118:2023, 11.4.1.3", _B_ESC, _PISCINAS),
    DefinicaoCriterio("piscinas_gama_empuxo", "Piscinas: γf do empuxo de terra (desfavorável)", _G, 1.4, 1.0, 2.0,
                      "adimensional", "NBR 8681:2003, tab. 1", _B_ESC, _PISCINAS),
    DefinicaoCriterio("piscinas_gama_na", "Piscinas: γf do lençol externo e da subpressão", _G, 1.4, 1.0, 2.0,
                      "adimensional", "Hipótese conservadora, D-812", _B_ESC, _PISCINAS),
    DefinicaoCriterio("piscinas_fs_flutuacao", "Piscinas: FS mínimo à flutuação (vazia, NA máximo)", _G, 1.2, 1.0,
                      3.0, "adimensional", "Hipótese conservadora, D-813", _B_ESC, _PISCINAS),
    DefinicaoCriterio("piscinas_wk_pela_altura", "Piscinas: wk da estanqueidade pela razão altura d'água/espessura",
                      _G, True, 0.0, 0.0, "adimensional", "EN 1992-3, tab. 7.105 (NBR 6118:2023, 13.4.2); D-817",
                      _B_ESC, _PISCINAS, tipo="sim/não"),
    DefinicaoCriterio("piscinas_wk_limite", "Piscinas: abertura de fissuras máxima fixa (sem a razão da altura)", _G, 0.10, 0.02,
                      0.40, "adimensional", "NBR 6118:2023, 13.4.2 e 17.3.3; valor: D-817", _B_ESC, _PISCINAS),
    DefinicaoCriterio("piscinas_cobrimento", "Piscinas: cobrimento nominal", _G, 0.045, 0.015, 0.10, "comprimento",
                      "NBR 6118:2023, tab. 7.2, nota c (reservatórios: CAA IV); D-817", _B_ESC, _PISCINAS),
    DefinicaoCriterio("piscinas_cobrimento_solo", "Piscinas: cobrimento nas faces em contato com o solo", _G, 0.050,
                      0.015, 0.10, "comprimento", "NBR 6118:2023, tab. 7.2 (CAA IV, contato com o solo); D-817",
                      _B_ESC, _PISCINAS),
    DefinicaoCriterio("piscinas_retracao", "Piscinas: armadura mínima de deformação imposta (estanqueidade)", _G,
                      True, 0.0, 0.0, "adimensional", "NBR 6118:2023, 17.3.5.2.2; D-818", _B_ESC, _PISCINAS,
                      tipo="sim/não"),
    DefinicaoCriterio("piscinas_lamina_borda", "Piscinas: lâmina d'água sobre a borda infinita (vertimento)", _G, 0.03,
                      0.0, 0.20, "comprimento", "Hipótese conservadora, D-832", _B_ESC, _PISCINAS),
    DefinicaoCriterio("piscinas_malha", "Piscinas: tamanho da malha de cascas", _G, 0.25, 0.05, 1.0, "comprimento",
                      "ADR-0012 (malha de cascas)", _B_ESC, _PISCINAS),
)

ELEMENTOS: dict[str, tuple[str, ...]] = {c.chave: ("Piscinas",) for c in CRITERIOS}
