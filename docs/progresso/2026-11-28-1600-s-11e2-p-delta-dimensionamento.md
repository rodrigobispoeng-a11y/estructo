## 28/11/2026 — S.11e2 P-Δ no dimensionamento dos pilares

### O que mudou

- `estructo/analitico/p_delta.py`: `segunda_ordem` (mapa da 2ª ordem global com o P-Δ pelo critério
  `p_delta_aplicar`: «γz > 1,3» usa o P-Δ onde o 0,95·γz não vale; «sempre» troca o 0,95·γz pelo P-Δ; «nunca» é o
  comportamento anterior); `resolver_combinacao` devolve os casos horizontais com K + KG (chave por combinação) e a
  combinação que os soma às verticais.
- `estructo/aplicacoes/pilares_do_modelo.dimensionar`: usa `p_delta.segunda_ordem`; os esforços dos pilares das
  combinações com P-Δ saem marcados com 2ª ordem global e o RM2M1 no lugar do γz. P-Δ instável continua recusado.
- Critério `p_delta_aplicar` vale para o relatório e para o dimensionamento.
- `combinacoes.esforcos_na_estacao`: nos casos resolvidos com a matriz geométrica (`ResultadoSnapshot.normais`), o
  binário N·Δ entra linear em x até bater com a ponta j (achado do revisor: sem ele o topo do lance saía com N·u a
  mais).

### Oráculos

- Pilar 20 × 60, M = +5 (γz 1,337): momento na base = 1,4·M + 0,84·F·L + N·u_h com u_h = 8,4/(3EI/L³ − 560/L).
- M = −5 com «sempre»: 0,84·F·L + N·u_h − 1,4·5, sem o 0,95·γz.
- Pórtico de dois pilares bi-engastados com viga rígida: u = H/(2·12EI/h³ − 2P/h).

### Pendências

- D-373 aberta (P-Δ do deslocamento das verticais), pergunta ao Eng. Rodrigo.
- S.11e3: comparação com o PORALF (CT-11), com o critério do vento ligado (D-368).
- S.11e4: P-Δ nas ações na fundação e nas lâminas.
