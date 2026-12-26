"""Dicas dos botões: Dimensionamento (I2 da revisão do código, 10/12/2026: um arquivo por
etapa; `dicas_botoes.DICAS_BOTOES` junta todos)."""
from __future__ import annotations

DICAS = {
    # --- Dimensionamento ------------------------------------------------------------------------------------------
    "dimensionamento.vigas.processar": "Dimensiona as vigas pela grelha de cada pavimento (flexão, cisalhamento, "
                                       "flecha). O andamento aparece numa janela; os avisos vão para a Central.",
    "dimensionamento.vigas.resultados": "Tabela de resultados das vigas: armaduras, verificações e avisos, por "
                                        "trecho.",
    "dimensionamento.pilares.processar": "Dimensiona os pilares pelo pórtico, lance a lance. O andamento aparece "
                                         "numa janela; os avisos vão para a Central.",
    "dimensionamento.pilares.resultados": "Tabela de resultados dos pilares: armaduras e verificações por lance.",
    "dimensionamento.fundacoes.processar": "Dimensiona sapatas e blocos sobre estacas pelo pórtico. O andamento "
                                           "aparece numa janela; os avisos vão para a Central.",
    "dimensionamento.fundacoes.resultados": "Resultados das sapatas e dos blocos: dimensões, tensões, armaduras e "
                                            "verificações.",
}
