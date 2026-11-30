## 28/11/2026 — U.15q (M.8a) Fonte embutida no memorial

- `desenho/fontes/`: Liberation Sans 2.1.5 (Regular, Bold, Italic, BoldItalic) com o `OFL.txt` (SIL OFL 1.1, métrica da
  Arial; registrada em `docs/inventario/LICENCAS.md`: pode ir com programa comercial, sem vender a fonte sozinha).
- `desenho/memorial_pdf.py`: `fontes()` registra a família uma vez (com o <b> e o <i> dos parágrafos) e o memorial
  sai nela; as letras gregas e os sinais (≤, ≥, √) ficam na própria fonte, sem a Symbol; só o ⌀ e o ≅ trocam de
  glifo. Sem os arquivos, cai na Helvetica com a Symbol, como antes. Fecha a «diferença provisória» do padrão.
- O reportlab ainda põe uma referência à Helvetica no início de cada página (um bloco de texto vazio); nenhum texto
  sai nela.
- Testes: `test_memorial_m8_formato.py` (2). O auxiliar `_conteudo_pdf` dos testes lê o texto da fonte embutida pelo
  ToUnicode (só a extração; nenhum oráculo mudou), e os testes de memorial que leem o PDF passam como antes.
- Capturas: `/mnt/project-files/estructo/memorial/m8/`.
