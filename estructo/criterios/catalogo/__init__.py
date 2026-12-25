"""Catálogo de critérios em um arquivo por categoria (item 8 da revisão de otimização, 24/11/2026). Sem Qt.

Cada arquivo define `CRITERIOS` (as definições, na ordem em que a Central as lista) e `ELEMENTOS` (as categorias
da Central em que cada critério aparece). Critério novo vai no arquivo da sua categoria; `ARQUIVOS` dá a ordem da
soma. `estructo.criterios` confere que nenhuma chave se repete.
"""
from __future__ import annotations

from estructo.criterios.catalogo import (analise, detalhamento, emissao, escadas, fundacoes, gerais, incendio, lajes, metalicas,
                                         modelagem, muros, pilares, piscinas, pre_moldados,
                                         reservatorios, vigas)

ARQUIVOS = (gerais, analise, vigas, pilares, lajes, fundacoes, muros, piscinas, reservatorios, escadas, incendio, modelagem, detalhamento,
            emissao, pre_moldados, metalicas)
