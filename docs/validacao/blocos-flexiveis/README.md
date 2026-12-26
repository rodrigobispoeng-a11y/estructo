# Casos de validação do bloco flexível (modelo sólido, Q.7)

Pedido do Eng. Rodrigo (22/11/2026): «crie testes de validação para que possamos rodar em outros programas». Os
arquivos desta pasta saem de `python tools/validacao_blocos_flexiveis.py` e servem para refazer os mesmos blocos em
outro programa (SAP2000, ANSYS, Abaqus, Code_Aster, All-Block, TQS grelha) e comparar.

- `casos.json`: dados de cada caso em kN e m (contorno, altura, estacas com seção e molas, pilares, esforços, peso
  próprio, E, ν, passo da malha usado aqui) e o texto `modelagem` com as hipóteses (D-438).
- `resultados.json` e `resultados.csv`: reações, seções (N, V, M, tração e compressão com os centroides), σ1 máximo
  no fundo, σ3 mínimo e, nos casos VF-04, VF-07 e VF-08, o dimensionamento do bloco flexível (D-439).

| Caso | O que verifica | Referência independente | Diferença |
|---|---|---|---|
| VF-01 | 4 estacas, pilar centrado, simetria e estática da seção na face | (N + W)/4; V = 2R − W; M | exata |
| VF-02 | molas flexíveis: tende a Nokkentved com N, Mx, My | Ri = N/4 + My·xi/Σx² − Mx·yi/Σy² | < 0,5 % |
| VF-03a/b/c | 6 estacas e 1 pilar com estacas rígidas, k = 3·10⁵ e 1·10⁵ kN/m | qualitativa: a rigidez das estacas manda nas reações | — |
| VF-04 | 2 pilares, momento negativo entre eles | estática do corte com as reações (teste) | 0,1 % |
| VF-05 | Bavaresco 2016, B05P01 (SAP2000 sólido) | reações publicadas (tab. 4.1) | 1,4 % |
| VF-06 | Bavaresco 2016, B09P01 | reações publicadas (tab. 4.3) | 2,2 % |
| VF-07 | 9 estacas, 2 pilares fora do centro com momentos | caso geral para comparar entre programas | — |
| VF-08 | 2-1-2 do escritório (D-437) com momento | caso geral | — |
| VF-09 | 3 pilares em linha, 8 estacas 4 × 2, bloco de 0,70 m (flexível) | caso geral (Q.7c) | — |
| VF-10 | 4 pilares em retângulo, 12 estacas 4 × 3, vento em x | caso geral (Q.7c) | — |

Q.7c (27/11/2026): em cada caso com a rigidez das estacas informada, `resultados.json` traz também as reações da
grelha (R3) e da placa (R4) sobre molas (`outros_modelos`, malha mais fina da convergência h/2, h/4, h/8) e a maior
diferença para o sólido, em % da maior reação do sólido. O limite rígido à mão (Nokkentved) está em
`tests/test_blocos_flexivel_modelos.py`.

| Caso | R3 × sólido | R4 × sólido |
|---|---|---|
| VF-02 | 0,0 % | 0,0 % |
| VF-03b | 1,45 % | 0,51 % |
| VF-03c | 0,54 % | 0,20 % |
| VF-04 | 0,49 % | 0,38 % |
| VF-07 | 1,01 % | 0,71 % |
| VF-08 | 0,90 % | 0,69 % |
| VF-09 | 0,56 % | 0,37 % |
| VF-10 | 0,89 % | 0,27 % |

VF-05 e VF-06 têm estacas engastadas no bloco, fora do domínio da grelha e da placa (só articuladas).

Cuidados ao comparar:
- As tensões de pico na borda da placa rígida do pilar e no disco da estaca são singulares (crescem com o refino da
  malha); compare reações, resultantes de seção e tensões longe dessas bordas.
- Sinais: reação positiva comprime a estaca; M positivo traciona o fundo; V = (Σ reações − Σ cargas e peso) da parte
  do lado + do corte; N positivo de tração.
- O caso de van de Graaf (2006, 2 pilares e 6 estacas, painéis e longarinas) ficou de fora: o tamanho dos pilares não
  é dado e o modelo de origem não é sólido; com pilares de 25 × 25 as reações diferem até 17 % das publicadas.
