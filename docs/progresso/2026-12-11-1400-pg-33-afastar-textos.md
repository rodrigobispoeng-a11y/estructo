## 11/12/2026 — PG.33: textos das plantas de lajes mais rápidos (afastar das linhas, choques finais, nome das recusadas)

Fatia da frente «Processamento quase instantâneo» (empilhada no PG.32, #1366). Perfil da Cobertura da OBRA-3 (a planta
mais lenta): `_afastar_textos_das_linhas` com 37 mil contas de encosto, `copy.deepcopy` dos campos das opções, o nome
das lajes recusadas com 4,6 milhões de chamadas de `_caixa_cruza_segmento` e, no Hall, a representação do ferro
refeita para estados já desenhados no `_resolver_choques_finais`.

O que mudou (o mesmo desenho):
- `_afastar_textos_das_linhas`: vizinhança e conta guardadas enquanto nenhum ferro troca de geometria (`trocar` limpa a
  memória); a parte do próprio ferro (linhas dele sobre os textos dele, textos dele entre si) guardada por geometria
  e somada à dos outros (somas de inteiros, o mesmo total da matriz única).
- `_copia_estado` no lugar do `copy.deepcopy` em `guardar`/`repor` (listas e tuplas de números e textos; o resto ainda
  vai ao `deepcopy`).
- `_resolver_choques_finais.geometria` guardada pelo texto de todos os campos do ferro (sem objeto de endereço).
- `_nomear_recusadas`: os limites de cada segmento calculados uma vez e comparados em vetor nos 41 × 41 pontos.

Medida (OBRA-3, desenho das plantas sobre o mesmo cálculo): Cobertura 18,7 → 13,4 s, Hall 6,2 → 4,2 s, Superior
4,5 → 4,0 s. Texto dos documentos e avisos IGUAL (ids normalizados).

Testes: `tests/test_lajes_rapido_pg33.py` e os testes do desenho das lajes.
