## 27/12/2026 — MET.20k a MET.20t: a pilha das placas de base sobre a main

- Os oito PRs das placas de base (#2486, #2492, #2507, #2515, #2524, #2533, #2539 e #2562) entram juntos pelo #2562, reaplicados sobre a main, que já tinha a altura
  variável, o nó de treliça e a chapa de nó menor (MET.22b11).
- Reação do pé: fica a leitura da main (no nó do pé, na mesma combinação), e as forças do contraventamento saem dela. A base do pilar treliçado, do U e da cantoneira
  segue o mesmo caminho.
- Chapa de nó no pé: segue a regra da chapa menor (D-3751) e o ponto de trabalho no topo da placa de base (D-3752), agora o da placa do detalhe quando ele não é o dos
  critérios. Com seis chumbadores, a chapa do exemplo passou de 522 × 163 para 380 × 150 mm.
- Testes: a geometria esperada em `test_no_na_base_met20r.py` foi refeita à mão para a chapa menor (conta no próprio teste). As duas diagonais do mesmo pé ficaram mais
  abertas, porque com a de 2,5 m a chapa menor já não chega à placa de base e se solda só no pilar.
- Pendências: chapa de nó lançada à mão soldada na placa; pé espelhado dividindo o detalhe; associada de divisa afastada sob pilar metálico.
