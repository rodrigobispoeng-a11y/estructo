## 27/11/2026 — Q.9c2 faixa pilar + d e ponta da malha superior como gancho

- Decisão do Eng. Rodrigo (D-668 item 2, «sim»): `nos.verificar(gancho_superior=True)` usa α = 0,7 no tirante superior;
  `processamento.ancoragem_detalhada` liga quando toda peça superior tem a perna do gancho a 90° (ao cm mais próximo,
  como o modelo da prancha 007) e c ≥ 3ø, e passa a conferir o tirante superior mesmo sem faixa inferior.
- Teste: `test_ponta_da_malha_superior_como_gancho` (ℓb,nec = 0,7·861,0 = 602,7 mm, φ16 em má aderência).
- D-668 item 1 («Pilar + altura útil (d)»): faixa = seção + d, no máximo o lado do bloco (`tirantes_superiores`);
  testes `test_tirante_superior_pela_estatica` (0,8, limitada ao bloco) e `test_faixa_do_pilar_mais_d_sem_limite` (1,1).
- D-668 fechada.
