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
