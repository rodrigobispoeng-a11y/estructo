## 10/12/2026 — S3/S4 (revisão do código): obras reais só como OBRA-n

Item S3/S4 do relatório «Revisão do código inteiro, etapa 1» (lote 2, aprovado pelo Eng. Rodrigo em 10/12/2026). O
repositório é público: nomes de obras de clientes e códigos de pasta saem de código, testes, docs e nomes de arquivo.

O que mudou:
- 226 arquivos: cada obra real passa a OBRA-1 a OBRA-13 (OBRA-1 a OBRA-4 como já se usava; a correspondência fica
  só no material privado), com os artigos ajustados («da OBRA-5», «na OBRA-9»). Códigos de pasta completos viram o
  rótulo. Quatro diários com o nome no arquivo foram renomeados.
- `docs/ROADMAP.md` gerado de novo por `tools/roadmap.py --gerar`.
- `tests/test_sem_nomes_de_obras.py`: reprova qualquer nome de obra (palavra ou par de palavras, também no nome do
  arquivo) e o formato de código de pasta «E2dddd-». Guarda só o resumo SHA-256 de cada nome. Obra nova: próximo
  OBRA-n e o resumo dela em `_PROIBIDOS`.

Nenhum cálculo, desenho ou tela muda (só comentários, docstrings, textos de docs e um nome de arquivo de exemplo num
teste). Testes dos arquivos alterados: 529 passam.
