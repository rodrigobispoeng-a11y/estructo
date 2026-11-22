# 22/11/2026 — Lajes, fatia 4: grelha no editor de armaduras e faixas como o TQS

Pedidos do Eng. Rodrigo (22/11): ver a grelha e os esforços em planta a partir do editor de armaduras, por barra ou
por metro de seção, com envoltórias de máximos e mínimos; dimensionamento transparente, com faixas como o TQS.

- Editor de armaduras: botão «Grelha e esforços» (lajes e vigas), abre o visualizador no pavimento com o elemento
  escolhido, como janela filha.
- Visualizador: «Lajes» por barra da grelha ou por metro de seção; envoltórias de máximos e mínimos de cada finalidade;
  soma dos casos por estação uma vez só (antes refazia a superposição inteira a cada estação: minutos numa grelha).
- `lajes.faixas`: faixa por alinhamento com o pico e a origem; agrupamento %M1/%M2 (D-444); regiões para a planta.
- `lajes.memoria`: memória passo a passo de cada armadura (faixas, pico, agrupamento, Md, d, As calc/mín, ø/s, As,ef).
- Visualizador: seletor «Faixas» (positivos em x, em y, negativos) com M, As, b e d; aba «Memória da laje».
- Critérios `lajes_faixas_pm1` e `lajes_faixas_pm2`.

Testes: tests/test_editor_grelha_esforcos.py, tests/test_fatia_laje_faixas.py, test_janela_criterios (176).
Capturas: /mnt/project-files/estructo/fatia-laje/12 a 18.
Pendências: armar as demais faixas com posição própria (após o ok); momento limite para excluir negativos.
