## 05/12/2026 — R.7b: marcadores (sumário lateral) no PDF do relatório completo

Frente «Apresentação dos resultados», fila R.1c (item R.7b).

O que mudou:
- `estructo/pdf_marcadores.py` (sem Qt): `gravar_marcadores` acrescenta ao PDF já gravado pelo `QPdfWriter` os
  marcadores aninhados pelo nível (capítulo → elemento → lance), cada um na folha em que a seção começa, e abre o
  leitor com o painel de marcadores; `ler_marcadores` para conferência.
- `estructo_ui/relatorio_pdf.exportar_relatorio_completo`: Capa, Sumário e uma entrada por seção do roteiro (com a
  situação por extenso, como no sumário).
- Dependência nova: pypdf 6.17.0 (BSD-3-Clause, puro Python, sem dependências; METADATA da wheel conferido),
  registrada em `requirements.txt` e em `docs/inventario/LICENCAS.md`.

Testes: `tests/test_pdf_marcadores.py` (PDF de 5 folhas feito à mão com o reportlab e a árvore escrita no teste) e
`test_relatorio_completo_pdf.py::test_relatorio_completo_do_caso` (marcadores = roteiro e folhas do sumário).

Exemplo: o caso da fatia de pilares no nível Completo, 21 folhas, 11 marcadores.

Pendências: nenhuma (não muda prancha nem tela).
