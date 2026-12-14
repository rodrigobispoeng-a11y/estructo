## 14/12/2026 — GD.8: cabos durante os textos das lajes e montagem das folhas sem repetição

OBRA-3 R02 (nuvem, 4 CPUs, sem perfilador): fora do render 45 → 35 s (textos 15,6 s com os cabos dentro; folhas
23,7 → 19,8 s). DXF e PDF das 37 folhas iguais aos do GD.7 (comparação normalizada; só a perspectiva difere, como
entre duas rodadas).

- `detalhar.otimizar_textos_lajes(enquanto=...)`: chamada logo depois das encomendas; o «Gerar detalhamento» calcula
  nela a etapa Protensão (`_calcular_protensao`, sem aplicar). A etapa não lê nem muda as plantas de lajes, e a
  diferença dela entra depois da dos textos, como antes.
- `folha.memoria`: guardado novo, `_guardado_do_modelo`, que `comandos.aplicar` só esquece se a diferença mexe em
  algo além das vistas (`SO_VISTAS`). Nele: `forma_mudou` por detalhe (9792 → 676 contas) e as linhas da relação e
  do resumo do aço por documento (`relacao_prancha._do_documento`).
- `detalhes_tipicos`: `fields` uma vez por classe e a validação dos pontos sem `isinstance` no caso comum.
- Testes: `test_gd8_memoria_do_modelo.py`, `enquanto` em `test_lajes_textos_rapidos_pg34.py`.
- Pendências: GD.9 (OBRA-7: textos sem refazer a grelha quando o global não é desta sessão), plantas de fôrmas na
  folha (separar a tabela e gravar o DXF: ~5 s), GD.10 meta de 20 s, GD.11 render só do que mudou.
