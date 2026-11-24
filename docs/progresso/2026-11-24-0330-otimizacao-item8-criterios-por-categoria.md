## 24/11/2026 03h30 — Revisão de otimização, item 8: critérios em um arquivo por categoria

**O que mudou.** `estructo/criterios.py` (1 381 linhas) virou o pacote `estructo/criterios/`:

- `base.py`: `DefinicaoCriterio`, validação, normalização e formatação, e as tuplas comuns de escopos e resultados
  (`_TODOS`, `_DIM`, `_GRELHA`...). Texto copiado sem mudança.
- `catalogo/<categoria>.py`: um arquivo por categoria (gerais, analise, vigas, pilares, lajes, fundacoes, muros,
  escadas, modelagem, detalhamento, emissao). Cada um define `CRITERIOS` e `ELEMENTOS` (categorias da Central).
  `catalogo.ARQUIVOS` dá a ordem da soma.
- `__init__.py`: soma o catálogo, recusa chave repetida e entrada de `ELEMENTOS` sem critério, e mantém a árvore
  da Central, `valor_efetivo`, `afetados` e o resto da interface pública. Quem importava `estructo.criterios` não muda.

A divisão foi feita por script (AST): as 219 definições e as categorias da Central são idênticas às de antes
(conferido campo a campo contra o arquivo antigo).

**Única diferença visível.** A lista da Central de critérios segue a ordem do catálogo; agora os critérios de cada
categoria ficam juntos (antes, por exemplo, critérios de pilares apareciam entre os de lajes). Nenhum valor,
padrão, faixa ou escopo mudou. O teste `test_janela_criterios` que escolhia a linha 15 passou a procurar a linha
pela chave.

**Testes.** Novo `tests/test_criterios_por_arquivo.py` (cada critério no arquivo da sua categoria, soma sem
repetição, 219 critérios, todo arquivo da pasta entra na soma). Os 110 arquivos de teste que usam critérios passam.

**Pendências.** Nenhuma. Critério novo vai no arquivo da sua categoria.
