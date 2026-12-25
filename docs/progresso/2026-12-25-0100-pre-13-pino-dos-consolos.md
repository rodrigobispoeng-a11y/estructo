## 25/12/2026 — PRE.13: o pino nos consolos do pilar pré-moldado

- **Pedido do Eng. Rodrigo:** faltava o pino nos consolos da fôrma do pilar.
- **Desenho:** pino nas duas vistas (tracejado atrás do pilar), no corte, cotado, e na vista 3D, com o diâmetro e a altura numa nota.
- **Dados:** diâmetro, altura acima do topo e distância à face na família do consolo, com os campos nas duas janelas. Padrão: ø20, 35 cm, no meio do apoio da viga.
- **Projetos antigos:** o processamento gravado continua valendo; o pino padrão passa a sair na fôrma.
- **Testes:** `tests/test_pino_consolo_pre13.py`, com contas à mão.
- **Revisão:** reprovada na 1ª rodada: o detalhamento gravado perdia a validade, o pino acima do topo do pilar saía tracejado, a tela arredondava o diâmetro e havia nomes sobrepostos. Corrigido, com testes.
- **Dúvidas:** D-2972; próxima D-2973.
- **Pendências:** cálculo do pino, barra dele na armadura do consolo e furo na viga.
