## 22/12/2026 — VI.11e3a: eixo menor dos pilares internos na laje lisa × TQS (D-2461)

Continuação da frente das lajes especiais (VI.11e, #1913). Placar refeito na nuvem com o mesmo zip do EST-OP-LAJES
(TQS V25 do notebook, 21/12): o de partida bate com o do notebook (1639 dentro, 81 fora).

**Diagnóstico.** O P7 do Tipo tinha o momento do eixo menor 3 a 6 vezes o do TQS (lance 4: 0,59 × 3,34 kN·m). Na grelha
do Tipo isolada o momento de reação do P7 em torno de x saía −0,149 tf·m (TQS −0,005); o solver independente do .GRE do
TQS com as cargas do Estructo dá −0,004, logo a diferença era a malha. Comparação barra a barra com o FOR0005M.GRE:

- a linha a mais do capitel (D-2460) criada pelo capitel do P6 ficava limitada a ele e o capitel do P7, na mesma faixa,
  não ganhava o trecho: a malha do P7 só era dividida numa direção (correção, sem critério);
- dentro do capitel o TQS guarda o nó a 5 cm da face do pilar (y = 5,25 com a face em 5,20), como na nervurada (D-2420);
  o Estructo o tirava (D-1071) e a face de cima do pilar ficava mais mole que a de baixo. A regra da D-2420 passa a
  valer também no capitel da maciça (`grelha_cruzamento_ponta_capitel`);
- a linha sobre a borda do furo não tem barra no TQS: critério novo `grelha_furo_sem_linha_na_borda`, DESLIGADO (efeito
  de 0,006 tf·m no placar e muda os reforços dos furos do CT-25d).

**Placar (nuvem, `validar_obra.py`, sem a folga de 3 casas, critérios de fábrica):** fora da meta 81 → 38; esforços
799 → 831 de 846 (94 → 98 %; apertada 88 → 96 %); reações 172/172 (apertada 100 %); P7 lance 4 eixo menor
3,34 → 0,85 kN·m (TQS 0,59); P6/P8 lance 4 eixo maior dentro de 3 %. Com o critério do furo ligado: 35 fora. Restam ~0,2 kN·m no eixo menor do P6/P7 (o TQS tem barras da malha dentro do
pilar sem viga, além das barras ao centro).

**Roteiros:** `tools/bench/reacoes_grelha_pilares.py --momentos` (momentos de reação dos apoios do pilar) e
`tools/bench/gre_tqs_solver.py --caixa` (agora também os momentos dos apoios na caixa).

**Testes:** `tests/test_capitel_macica_ponte_d2460.py` (malha do capitel do P7, nó a 5 cm da face e linha na borda do
furo, com o .GRE do TQS de oráculo).

**Pendências:** VI.11e3b, aço das maciças pelas faixas FAP/FAN (as faixas existem no zip; 1º placar das maciças 7
dentro, 21 fora: negativo sobre o pilar na laje lisa e negativos da Cobertura); malha dentro do pilar sem viga.
