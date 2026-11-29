## 28/11/2026 — PS.3b: piscina no modelador (e 2ª revisão do PS.2/PS.3a)

2ª revisão independente (agente `revisor`): REPROVADO por dois erros de cálculo, corrigidos com teste:
- B1: o nível d'água interno saía do topo da parede mais baixa, inclusive a parede interna de desnível (prainha), o que
  baixava a água (contra a segurança). Agora vale o topo mais baixo das paredes do contorno, as que têm água de um
  lado só (`piscinas.modelo.paredes_do_contorno`). Teste: prainha 0,50 m abaixo, o nível fica em 1,20 m.
- B2: `gama_sat_do_criterio` era chamado com os argumentos trocados e ignorava o critério `muros_gama_sat` do
  projeto. `entrada_da_piscina` recebe o `projeto`; teste com o critério alterado chegando ao solo.
- A9: os critérios da categoria Piscinas da Central chegam ao cálculo (`fatores_do_projeto`,
  `criterios_de_dimensionamento`, `fs_flutuacao`, malha). Teste com valores alterados e os padrões sem projeto.
- Da lista: B3 (`_wood_armer` duplicado; teste do caminho vetorizado contra o escalar), B4 (sem convergir, a escolha
  final é refeita com o φt da última volta), B5 (d do cortante com o Ø da própria direção no centro).

PS.3b, modelador:
- Geotecnia › Piscinas › Parede de concreto: lançada como a viga (cliques na linha média, Enter conclui, U desfaz);
  fechar no primeiro ponto dá o anel com o vazio da piscina. Criar piscina: a piscina com as paredes, lajes, escadas e
  enchimentos selecionados (`piscinas.piscina_da_selecao`, recusa sem parede ou laje e o elemento já de outra piscina).
- Planta: projeção da parede pela união dos trechos (Clipper), título e «t/H» como a viga, desnível do topo; esquema
  de plotagem, parâmetros de visualização e cores como o muro.
- 3D: prisma da parede do fundo (topo − altura) ao topo (`solidos_da_parede`), grupo Contenções.
- Painéis: Parede (espessura, altura, DFS, fck; piscina a que pertence) e Piscina (folga do extravasor, solo herdado
  do edifício campo a campo, σadm, kv); peso específico no painel da volumetria (enchimento).
- Árvore: pasta Piscinas do edifício com as piscinas de cada pavimento.
- Captura: `docs/capturas/ps-3b-parede-piscina-planta.png`.

Testes: `test_piscina_ps3b_planta.py` (projeção e volume à mão, figura, criar pela seleção) e
`test_piscina_ps3b_tela.py` (lançar, criar piscina, painel e Ctrl+Z); novos em `test_piscina_ps3_modelo.py` e
`test_piscina_ps2_dimensionamento.py`.

Pendências (lista): B6 cobrimento de 5 cm na face superior das abas sob aterro e na parede de desnível com aterro;
B7 oráculo do cortante pelo caminho do `dimensionar`; B8 mostrar na memória o As de retração que governou; B9
`Parede.fck` não lido pelo tradutor, e a escada da piscina pode ser dimensionada de novo pelo módulo de escadas;
apagar parede ou laje da piscina deixa a referência (a validação acusa). Próximo: PS.4 (tela de resultados).
