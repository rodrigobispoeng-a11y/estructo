"""Dicas dos botões: Cargas (I2 da revisão do código, 10/12/2026: um arquivo por
etapa; `dicas_botoes.DICAS_BOTOES` junta todos)."""
from __future__ import annotations

from estructo_ui.dicas_etapas.comum import CTRL_Z

DICAS = {
    # --- Cargas ---------------------------------------------------------------------------------------------------
    "modelagem.carga_distribuida": "Cargas por área da laje escolhida (ou lineares da viga escolhida). " + CTRL_Z,
    "cargas.ler": "Somatório das cargas do edifício por pavimento e por tipo, para conferência.",
    "cargas.casos": "Casos de carga do edifício (permanentes, variáveis, vento...) com os coeficientes de cada um.",
}
