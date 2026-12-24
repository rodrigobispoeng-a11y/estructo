## 24/12/2026 — VI.11f1: placares refeitos depois da PRE.6a e treliçada com blocos desalinhados em micrômetros

**Engaste parcial na viga dividida pelos nós da laje (PRE.6a, Modelo VI): correção legítima, igual ao TQS**
- O fator de engaste da ponta («ARE ENG 0.85») repetia-se em cada pedaço da viga. No TQS (`FOR*MSE.GRE` da OBRA-7) ele está só no
  pedaço do apoio: 2 barras por planta, uma em cada viga, de 16 a 36 pedaços. Vale também para a obra moldada no local.
- Das obras de validação, só a OBRA-7 (Modelo VI, 12 vigas com engaste parcial) muda. As outras com engaste parcial são Modelo IV.
- Teste novo com conta à mão: o giro da ponta não depende de quantos nós da laje dividem a viga.

**Corrigido: pontas de blocos com erro de micrômetros duplicavam barras da grelha treliçada (D-2334)**
- Blocos importados com pontas que diferem de 4 a 26 µm viravam faixas sem bloco de micrômetros. O TQS não as tem.
  Duas a menos do passo dos nós caíam nos mesmos nós, com barras de mesmo nome, e a grelha não fechava o equilíbrio.
- OBRA-2: desde a CT.9 a cobertura ficava fora do pórtico. Peso próprio de 1.967 kN em vez de 2.918 (TQS 2.904).
- OBRA-11: o defeito é anterior à CT.9. Carga total de 4.755 para 5.511 kN (TQS 5.439).
- Pontas a menos de 1 mm são a mesma; a tolerância vale na folga mínima e nas nervuras da calha encostadas.
- Obra com treliçada importada já processada precisa ser processada de novo.

**Placares (linhas na meta, placar de 23/12 → agora)**

| Obra | Reações | Esforços | Aço necessário |
|---|---|---|---|
| Obra-padrão | 268 → 268 de 268 | 1596 → 1596 de 1596 | 536 → 536 de 536 |
| Geometria especial | 124 → 124 de 124 | 744 → 744 de 744 | 260 → 260 de 260 |
| Transição, 5 pavimentos (Modelo VI) | 276 → 276 de 276 | 1625 → 1625 de 1626 | 535 → 536 de 536 |
| OBRA-1 | 197 → 201 de 350 | 853 → 854 de 1203 | 183 → 183 de 271 |
| OBRA-2 | 413 → 413 de 590 | 1610 → 1604 de 1717 | 19 → 20 de 108 |
| OBRA-3 | 239 → 238 de 448 | 1021 → 1028 de 1562 | 66 → 66 de 124 |
| OBRA-9 (Modelo VI) | 221 → 219 de 392 | 987 → 994 de 1405 | 65 → 64 de 136 |
| OBRA-11 | 25 → 59 de 186 | 330 → 565 de 803 | 47 → 49 de 108 |
| OBRA-12 | 228 → 235 de 392 | 629 → 629 de 847 | — |
| OBRA-13 | 135 → 134 de 242 | 441 → 442 de 735 | 207 → 208 de 275 |

O peso próprio da OBRA-13 passa de 1.094 para 1.090 kN (TQS 1.115): a soma de antes tinha 15 barras repetidas, e duas linhas de
equilíbrio saem da meta de 1 %. A falta de 2 % já existia. A obra de cinco pavimentos com protendidas (Modelo VI) tem 689 de 692
esforços na meta; as três fora são momentos do P7 abaixo de 0,5 kN·m.

**Revisão independente:** reprovou a primeira versão por dois casos de borda (a faixa com a folga mínima sumia; a nervura da calha só
encostada tirava a transversal do maciço). Corrigidos com testes. Conferido: a grelha das 7 obras com treliçada é a mesma nas duas versões.

**Roteiros:** `tools/bench/pontas_vigas_modelo_vi.py` (pontas com engaste, articulação ou mola) e `tools/bench/engaste_ponta_tqs.py`
(barras com fator de engaste no .POR e no .GRE).

**Pendências:** OBRA-7 com e sem a PRE.6a, OBRA-10 e transição de 16 pavimentos (contas em andamento). Não refeitas: OBRA-4, OBRA-8 e
as tipologias de protendidas de Modelo IV, que a PRE.6a não alcança.
