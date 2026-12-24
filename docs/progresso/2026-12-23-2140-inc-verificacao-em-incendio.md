## 23/12/2026 — INC.1 a INC.4: verificação em situação de incêndio (NBR 15200)

**O que mudou**
- `estructo/normas/incendio_15200.py`: tabelas de vigas, lajes, nervuras, pilares-parede e pilares, método analítico dos pilares (8.3).
- `estructo/incendio/`: verificação de cada vão de viga, laje e lance de pilar com o TRRF do projeto, como último passo do
  processamento global (0,04 s no edifício de teste, 2 a 4 s na obra-padrão). Página «Situação de incêndio» nos Relatórios, linha no resumo
  estrutural e avisos INC-01 (não atende) e INC-02 (não verificado) na Central. Sem TRRF, o passo não entra.
- 22 critérios `incendio_*`, com os padrões do TQS (D-2770 a D-2777).
- `tools/bench/incendio_tqs.py`: placar contra o FIRE.HTM do TQS.

**Placar** (obra-padrão, TQS V26.8 reprocessado do zero): com 90 min, vigas 98 de 98, lajes 39 de 39 e pilares 63 de 63 com a mesma
situação; com 60 min, vigas 97 de 98, lajes 39 de 39 e pilares 63 de 63. NRd dos pilares a 1,1 % em média (desvio de 1,5 %).

**Testes:** `test_incendio_15200.py` e `test_incendio_verificacao.py`, com oráculos à mão.

**Pendências:** aumento da armadura negativa nas contínuas com TRRF de 90 min ou mais, vigas aquecidas nas quatro faces, seções I e
armaduras ativas ficam fora; escadas, fundações e ligações também. Leitura da edição de 2024 (D-2770).
