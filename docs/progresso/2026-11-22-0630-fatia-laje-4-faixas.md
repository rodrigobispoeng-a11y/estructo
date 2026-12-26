## 22/11/2026 — Lajes, fatia 4: grelha no editor de armaduras e faixas como o TQS

Pedidos do Eng. Rodrigo (22/11): ver a grelha e os esforços em planta a partir do editor de armaduras, por barra ou
por metro de seção, com envoltórias de máximos e mínimos; dimensionamento transparente, com faixas como o TQS.

- Editor de armaduras: botão «Grelha e esforços» (lajes e vigas), abre o visualizador no pavimento com o elemento
  escolhido, como janela filha.
- Visualizador: «Lajes» por barra da grelha ou por metro de seção; envoltórias de máximos e mínimos de cada finalidade;
  soma dos casos por estação uma vez só (antes refazia a superposição inteira a cada estação: minutos numa grelha).
- `lajes.faixas`: faixa por alinhamento com o pico e a origem; agrupamento %M1/%M2 (D-444); regiões para a planta.
- `lajes.memoria`: memória passo a passo de cada armadura (faixas, pico, agrupamento, Md, d, As calc/mín, ø/s, As,ef).
- Visualizador de grelha: aba «Memória da laje».
- Janela «Faixas de esforços» (botão no editor de armaduras da laje): planta do pavimento com as faixas de todas as
  lajes, M+/M− e →/↑, rótulo «M A B100 d ø c/s», cotas da largura e do alcance dos negativos; botão direito abre as
  propriedades da faixa com a tabela de esforços resistentes (MRd por bitola × espaçamento, 17.2).
- Md das demais faixas: M̄ como o TQS (padrão); «maior das demais» no critério `lajes_faixas_demais`.
- Critérios `lajes_faixas_pm1` e `lajes_faixas_pm2`.

Testes: tests/test_editor_grelha_esforcos.py, tests/test_fatia_laje_faixas.py, test_janela_criterios (177).
Capturas: /mnt/project-files/estructo/fatia-laje/12 a 18.
Pendências: armar as demais faixas com posição própria (após o ok); momento limite para excluir negativos.

## Acréscimos (22/11, tarde)

- Detalhamento arma pelas faixas editadas e pelas demais separadas (`armacao.armar_pelas_faixas`): uma posição por
  região, positivo encurtado pelo grip vira barra reta, negativo de borda mantém a ponta na viga.
- Botão «Usar» (e duplo clique) na tabela de esforços resistentes: grava bitola e espaçamento na faixa editada
  (`edicao_faixas.usar`), recusa As abaixo da necessária, s acima do máximo e ø > h/8 (NBR 6118:2023 20.1); se a faixa
  muda depois e a escolha deixa de cobrir, volta à automática.
- Memória da laje lista as faixas editadas de cada camada (limites, alinhamentos, pico, Md, As, armadura escolhida ou
  automática, OK).
- Capturas: `fatia-laje/22-detalhe-pelas-faixas.png`, `23-propriedades-usar.png`, `24-planta-armadura-escolhida.png`.
