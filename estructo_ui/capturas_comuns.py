"""Modos de captura (snaps) e Ortogonal comuns ao modelador e ao editor de armaduras (J.19; editor: pedido do Eng.
Rodrigo, 23/11/2026, «ortogonal e snaps iguais ao modelador»). Ícone de cada modo, os que têm botão na barra de estado
(os demais ficam na lista e na caixa de configuração) e os ligados de fábrica."""
from __future__ import annotations

ICONES_CAPTURA = {"Extremidade": "snap_extremo", "Ponto médio": "snap_medio", "Centro": "snap_centro",
                  "Centro geométrico": "snap_centro_geometrico", "Nó": "snap_no", "Quadrante": "snap_quadrante",
                  "Interseção": "snap_intersecao", "Extensão": "snap_extensao", "Inserção": "snap_insercao",
                  "Perpendicular": "snap_perpendicular", "Tangente": "snap_tangente", "Mais próximo": "snap_proximo",
                  "Interseção aparente": "snap_intersecao_aparente", "Paralelo": "snap_paralelo",
                  "No eixo": "snap_eixo", "Ortogonal": "ortogonal"}
NOMES_CAPTURA = {t: ("Ortogonal (F10)" if t == "Ortogonal" else t) for t in ICONES_CAPTURA}   # F8: janela (TQS)
CAPTURAS_NA_BARRA = ("Extremidade", "Ponto médio", "Interseção", "Perpendicular", "Mais próximo", "No eixo",
                     "Ortogonal")
CAPTURAS_PADRAO = ("Extremidade", "Inserção", "Centro", "Centro geométrico", "Quadrante", "Nó", "Interseção",
                   "No eixo")
