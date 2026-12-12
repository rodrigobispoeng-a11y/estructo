## 11/12/2026 — IU.F48 (fluidez) Cortador 3D feito uma vez por passada

- `recorte_malha.recortar_solido(p, cortadores, memo)`: com `memo`, cada cortador (prisma ou malha) é feito uma vez e
  reusado pelos outros sólidos que ele recorta (chave id() conferida pelo próprio objeto).
- `encontros._recortar_em_3d` passa um memo por passada. Na OBRA-7 as 15 lajes de cubetas cortam 38 lances de escada e
  cada lance refazia o cortador da laje inteira (chave da triangulação incluída).
- Nuvem, OBRA-7: `_pecas_do_prisma` 1,95 → 1,07 s; `_recortar_em_3d` 3,5 → 3,0 s. Cena 3D idêntica (pickle dos
  exibidos igual) na OBRA-7 e em mais 10 obras.
- Teste: `tests/test_recorte_cortador_guardado_iuf48.py` (oráculo à mão 0,3 m³; cortador feito uma vez).
