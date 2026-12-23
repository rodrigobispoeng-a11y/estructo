"""Critérios do catálogo: Reservatórios (RS.1, 23/12/2026). Sem Qt.

Os padrões são os do programa de referência do escritório (regra 21 do projeto, D-2684): γf único de 1,4, fissura fixa
de 0,20 mm, cobrimento único e sem a armadura de deformação imposta. Quem quiser o rigor das piscinas (wk pela altura
d'água e armadura de retração) liga os dois critérios aqui.
"""
from __future__ import annotations

from estructo.criterios.base import _B_ESC, DefinicaoCriterio

_AFETA = ("análise global (esforços)", "dimensionamento de piscinas")
_G = "Reservatórios"
_8681 = "NBR 8681:2003, tab. 1; D-2684"

CRITERIOS: tuple[DefinicaoCriterio, ...] = (
    DefinicaoCriterio("reservatorios_gama_g", "Reservatórios: γf do peso próprio", _G, 1.4, 1.0, 1.6, "adimensional",
                      _8681, _B_ESC, _AFETA),
    DefinicaoCriterio("reservatorios_gama_agua", "Reservatórios: γf da água", _G, 1.4, 1.0, 1.6, "adimensional",
                      _8681, _B_ESC, _AFETA),
    DefinicaoCriterio("reservatorios_gama_empuxo", "Reservatórios: γf do empuxo de terra", _G, 1.4, 1.0, 2.0,
                      "adimensional", _8681, _B_ESC, _AFETA),
    DefinicaoCriterio("reservatorios_gama_na", "Reservatórios: γf do lençol e da subpressão", _G, 1.4, 1.0, 2.0,
                      "adimensional", _8681, _B_ESC, _AFETA),
    DefinicaoCriterio("reservatorios_gama_q", "Reservatórios: γf das sobrecargas (tampa, fundo e terreno)", _G, 1.4,
                      1.0, 2.0, "adimensional", _8681, _B_ESC, _AFETA),
    DefinicaoCriterio("reservatorios_fs_flutuacao", "Reservatórios: FS mínimo à flutuação (vazio, NA máximo)", _G, 1.2,
                      1.0, 3.0, "adimensional", "Hipótese conservadora, D-813", _B_ESC, _AFETA),
    DefinicaoCriterio("reservatorios_wk_limite", "Reservatórios: abertura de fissuras máxima", _G, 0.20, 0.02, 0.40,
                      "adimensional", "NBR 6118:2023, 13.4.2; valor: D-2684", _B_ESC, _AFETA),
    DefinicaoCriterio("reservatorios_wk_pela_altura", "Reservatórios: wk pela razão altura d'água/espessura", _G, False,
                      0.0, 0.0, "adimensional", "EN 1992-3, tab. 7.105; desligado, D-2684", _B_ESC, _AFETA,
                      tipo="sim/não"),
    DefinicaoCriterio("reservatorios_cobrimento", "Reservatórios: cobrimento nominal", _G, 0.045, 0.015, 0.10,
                      "comprimento", "NBR 6118:2023, tab. 7.2, nota c; D-2684", _B_ESC, _AFETA),
    DefinicaoCriterio("reservatorios_cobrimento_solo", "Reservatórios: cobrimento nas faces em contato com o solo", _G,
                      0.045, 0.015, 0.10, "comprimento", "NBR 6118:2023, tab. 7.2; D-2684", _B_ESC, _AFETA),
    DefinicaoCriterio("reservatorios_retracao", "Reservatórios: armadura mínima de deformação imposta", _G, False, 0.0,
                      0.0, "adimensional", "NBR 6118:2023, 17.3.5.2.2; desligado, D-2684", _B_ESC, _AFETA,
                      tipo="sim/não"),
    DefinicaoCriterio("reservatorios_espacamentos_padrao", "Reservatórios: só espaçamentos de 7,5, 10, 15 e 20 cm", _G,
                      True, 0.0, 0.0, "adimensional", "Tabela de alojamento usual; NBR 6118:2023, 20.1; D-2688", _B_ESC,
                      _AFETA, tipo="sim/não"),
    DefinicaoCriterio("reservatorios_momento_no_eixo", "Reservatórios: momento dos encontros no eixo das peças", _G, True,
                      0.0, 0.0, "adimensional", "NBR 6118:2023, 14.6.2.4, sem o arredondamento; D-2689", _B_ESC, _AFETA,
                      tipo="sim/não"),
    DefinicaoCriterio("reservatorios_fator_torcao", "Reservatórios: rigidez à torção das placas (fração da elástica)",
                      _G, 0.01, 0.001, 1.0, "adimensional", "NBR 6118:2023, 14.6.6.2 (grelha sem torção); D-2689",
                      _B_ESC, _AFETA),
    DefinicaoCriterio("reservatorios_solo_horizontal", "Reservatórios: reação horizontal do solo sob o fundo (fração da "
                      "vertical)", _G, 0.001, 0.0001, 1.0, "adimensional",
                      "Hipótese: base sem atrito, a tração do fundo fica no fundo; D-2689", _B_ESC, _AFETA),
)

ELEMENTOS: dict[str, tuple[str, ...]] = {c.chave: ("Reservatórios",) for c in CRITERIOS}
