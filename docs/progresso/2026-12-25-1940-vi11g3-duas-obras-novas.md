## 25/12/2026 — VI.11g3: duas obras-padrão novas no TQS, com cinco correções (D-3375 a D-3379)

Item: VI.11g3 (`docs/roadmap/23-vi.md`). Pedido do Eng. Rodrigo de 25/12/2026: continuar a validação das obras-padrão.

**O que mudou**
- `tools/obra_padrao_niveis_tqs.py`: vigas invertidas e rebaixadas, balanços, furos em viga, seção variável, desnível de laje e torção.
- `tools/obra_padrao_nucleo_tqs.py`: núcleo em U com a viga na porta, pilares-parede 20 × 200 e pilares com λ = 96, em Modelo VI.
- As duas foram montadas pela ponte, processadas do zero no TQS V26.8 e comparadas linha a linha.
- D-3375: negativo do balanço por lado do pilar em toda viga.
- D-3376: o estribo da viga entre lajes de topos diferentes deixa de somar o negativo da laje. O critério existe e pode ser ligado.
- D-3377: viga que cruza as duas paredes do U tem um nó e uma reação em cada uma.
- D-3378: mesa da viga na porta do núcleo. A viga lançada reta, sem vértice nas paredes, também apoia nas duas.
- D-3379: a faixa de laje que chega à parede com o poço atrás não tem a ponta plastificada.

**Placar**

| Obra | Linhas | Fora da meta antes | Depois |
|---|---|---|---|
| EST-OP-NIVEIS | 1.149 | 6 | 0 |
| EST-OP-NUCLEO | 1.562 | 133 | 22 |

As 22 do NUCLEO: nove momentos de pilar com diferença de até 3,5 kN·m; cinco pontos de vigas junto dos pilares-parede (1 a 1,5 kN·m, com os
momentos de apoio e de vão iguais a 0,5 %); o aço do térreo do P2 e do P3 (método da 2ª ordem); e o do núcleo, em que a mínima governa e o arranjo de barras do TQS dá mais.

As quatorze obras anteriores, rodadas de novo com o código final, não mudaram em nenhuma linha.

**Testes:** `test_vigas_negativo_junto_a_balanco_d3375`, `test_portico_viga_em_duas_paredes_d3377`, `test_comparar_vigas_reacao_por_parede_d3377`,
`test_mesa_viga_na_porta_do_nucleo_d3378`, `test_ponta_da_faixa_com_poco_atras_d3379`, `test_obra_padrao_niveis_nucleo_vi11g3`.

**Pendências:** VI.11g4.
