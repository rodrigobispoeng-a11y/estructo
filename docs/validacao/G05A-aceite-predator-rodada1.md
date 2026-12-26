# Aceite do G05A: ensaio do cenário da 5.3 (J.7)

Máquina: Windows-11-10.0.26300-SP0 · Intel64 Family 6 Model 141 Stepping 1, GenuineIntel · Python 3.13.2
3 vistas 3D abertas (Estrutura 3D, 3D e Elevação do modelador) em 1600 × 900, com a planta. Memória: psutil ausente.

## Divergências entre planta, 3D, árvore e inspector

| Passo | Pilares | Vigas | Lajes | Repetições | Prismas | Ações no Ctrl+Z | Divergências |
|---|---|---|---|---|---|---|---|
| Edifício vazio aberto | 0 | 0 | 0 | 1 | 0 | 0 | nenhuma |
| Tipo lançado (20 pilares, 30 vigas, 12 lajes) | 20 | 30 | 12 | 1 | 82 | 62 | nenhuma |
| Tipo replicado em 10 pavimentos | 20 | 30 | 12 | 10 | 640 | 0 | nenhuma |
| Pilar P8 editado no tipo (b = 25 ou 26 cm) | 20 | 30 | 12 | 10 | 640 | 1 | nenhuma |
| Pilar P8 editado só na ocorrência 5 | 20 | 30 | 12 | 10 | 640 | 2 | nenhuma |
| Ctrl+Z do modelo até o fim | 20 | 30 | 12 | 10 | 640 | 2 | nenhuma |
| Ctrl+Z das configurações até o fim | 20 | 30 | 12 | 1 | 82 | 2 | nenhuma |

Tabelas: o programa ainda não tem tabelas de elementos; não há o que comparar.

## Latências

| Cenário | n | mediana (ms) | p95 (ms) | máx. (ms) | limite p95 (ms) | dentro |
|---|---|---|---|---|---|---|
| Pilar editado no tipo (painel Propriedades) → vistas | 20 | 299.189 | 327.62 | 335.106 | 100 | NÃO |
| Pilar editado numa ocorrência (comando de domínio) → vistas | 20 | 342.526 | 360.163 | 360.349 | 100 | NÃO |
| Tipo replicado em 10 pavimentos (configurações) → vistas | 20 | 550.061 | 684.479 | 687.351 | 500 | NÃO |
| Ctrl+Z de uma edição → vistas | 20 | 302.752 | 332.92 | 342.475 | 100 | NÃO |

Limites provisórios do PLANEJAMENTO (O2), julgados pelo p95. Cada medida inclui o comando, a atualização de todas as vistas abertas e o fim do quadro na GPU. Uma rodada de aquecimento descartada por cenário. Os tempos só valem no hardware de referência.
