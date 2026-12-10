## 10/12/2026 — Revisão C1: roadmap em um arquivo por frente; `docs/ROADMAP.md` vira índice gerado

Lote 1 da revisão do código (item C1), aprovado pelo Eng. Rodrigo em 10/12 04h13 UTC.

- `docs/ROADMAP.md` entrava em 286 de 557 commits em 14 dias, quase sempre no mesmo trecho: a maior causa de
  «fila-conflito». Mesmo remédio do diário (novembro): um arquivo por frente em `docs/roadmap/NN-<código>.md`
  (30 frentes, na ordem em que estavam; `NN` é a ordem da fila). Conteúdo movido sem mudar nenhuma linha de item
  (1.448 linhas `- [` antes e depois). A seção «Fase LP» estava duas vezes (sobra de mesclagem, mesmo título e
  introdução): ficou um arquivo só, com os itens das duas.
- `tools/roadmap.py`: `--gerar` regrava o índice `docs/ROADMAP.md` (tabela das frentes); `--proximo` mostra o primeiro
  `[ ]` na ordem dos arquivos. O índice só muda quando nasce uma frente nova.
- CLAUDE.md, `/avancar` e o agente revisor apontam para o arquivo da frente.
- `tests/test_roadmap_por_frente.py`: nomes no padrão, número único, título na 1ª linha, índice igual ao gerado,
  `--proximo` na ordem (arquivos sintéticos).

Pendências: PRs abertos que mexem no `docs/ROADMAP.md` antigo (#1162, #1165, #619) passam a mexer no arquivo da
frente (`20-t.md`, `16-u.md`/`15-q.md` etc.) ao trazer a main.
