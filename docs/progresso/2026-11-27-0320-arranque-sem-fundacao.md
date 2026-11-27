## 27/11/2026 — Arranque do pilar sem fundação lançada (D-575)

**Pedido:** do Eng. Rodrigo em 26/11/2026, 23h07 em Cuiabá. O pilar passa a ter arranque mesmo sem fundação definida,
com o comprimento de ancoragem pela bitola ou com um valor fixo dos critérios.

**O que mudou:**
- Dois critérios novos na categoria Pilares: `pilares_arranque_sem_fundacao`, com as opções pela bitola (ℓb,nec) ou
  valor fixo, e `pilares_arranque_sem_fundacao_comprimento`, com padrão de 0,60 m.
- `aplicacoes/pilares_do_modelo`:
  - novas funções `arranque_sem_fundacao_m` e `arranque_do_pilar`;
  - a partida e a armação dimensionada usam o arranque reto, sem gancho e sem estribos abaixo do nível;
  - a pendência da ancoragem no apoio vai para a Central de avisos;
  - o aviso «sai sem arranque (D-418)» saiu.
- Testes:
  - novo `tests/test_pilar_arranque_sem_fundacao.py`, com oráculo à mão: ℓb,nec de φ12,5 em C30 = 45 cm, φ10 em
    C25 = 40 cm, e o valor fixo de 75 cm;
  - `test_pilares_do_modelo_p7n2` atualizado pelo pedido (antes o pilar saía sem arranque);
  - contagens de critérios atualizadas.

**Captura:** /mnt/project-files/estructo/pilar-arranque-sem-fundacao/.

**Pendências:** as hipóteses da D-575.
