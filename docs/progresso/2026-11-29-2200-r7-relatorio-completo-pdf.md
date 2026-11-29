## 29/11/2026 — R.7: relatório completo do edifício em PDF

O que mudou:
- `estructo/relatorio_completo.py` (sem Qt): roteiro do documento por nível (Básico: páginas dos grupos;
  Intermediário, padrão: + uma página por pilar, viga, laje, muro e cortina; Completo: + cada lance dos pilares), capa
  com a situação da conferência dos grupos (R.1b: avisa, não bloqueia), sumário com a folha de cada seção, anexo com as
  ocorrências do processamento e a versão de impressão de cada página (sem os links de ação, navegação como texto, sem
  «Clique no…», número da seção no título).
- `estructo_ui/relatorio_pdf.py`: diagramação A4 com o mesmo HTML da janela (gráficos como recursos), paginada pelo Qt
  sem cortar linha de tabela, título das colunas repetido em cada folha, cabeçalho «ESTRUTURAS | <título> | <edifício>»
  e rodapé «Estructo <versão> · <data>» com «folha / total»; h1 com as maiúsculas de 4 mm no papel (regra 7). Página da
  tela de 1000 px na largura útil (10 pt na tela ≈ 8 pt no papel).
- Janela de Relatórios: botão «Relatório completo em PDF…» e linha no início; diálogo com o nível, os grupos, os
  resumos e o anexo. A exportação da página aberta (#719) passa a usar a mesma diagramação (antes cortava a folha a
  cada altura fixa). `imagem_do_recurso` extraído do navegador para servir à janela e ao PDF.

Testes: `tests/test_relatorio_completo_pdf.py` (oráculos no docstring: seções por nível no caso de dois pilares; tabela de
200 linhas com cada linha uma vez só e título repetido; folhas do sumário = folhas do PDF; maiúsculas do título 4 mm).

Pendências: R.1c (memória do pilar como fonte única) segue na fila; marcadores (outline) do PDF não são gravados pelo
QPdfWriter, o sumário traz as folhas.

## 29/11/2026 — R.7: ajuste pedido pelo Eng. Rodrigo (PDF no layout do memorial)

Pedido: «o relatório na janela pode ficar dessa forma, mas em PDF, quero o layout igual aos de memorial de cálculo» e
«as barras de aproveitamento podem ficar coloridas».

- A tela não mudou. O PDF segue o padrão do memorial (#720): margens 25/20/22/23 mm, cabeçalho
  «ESTRUTURAS | RELATÓRIO DE RESULTADOS | EDIFÍCIO» e rodapé «título · Rev. · data» com «folha / total», títulos
  14/12 pt, corpo 10 pt, tabelas com cabeçalho cinza-claro e fios finos, monocromático, situação por extenso
  (ATENDE, NÃO ATENDE, NÃO DIMENSIONADO). Só as barras de aproveitamento e os gráficos seguem coloridos.
- Capa e sumário no modelo da capa do memorial (identificação, natureza do documento, aviso de grupo não conferido).
- No papel sai a coluna «Ver» (link 3D) e as tabelas de 11 colunas ou mais (sapatas, blocos) usam letra 7,5 pt.
- O Qt ignora tamanho de fonte em h1/h2/h3 e px fracionário: no papel os títulos viram parágrafos com classe e os
  tamanhos são px inteiros (2 px por pt).
- Testes: 13 do item (tamanhos e margens do memorial, monocromático com barras coloridas, coluna Ver).
- Pendência: ok visual RV-831.
