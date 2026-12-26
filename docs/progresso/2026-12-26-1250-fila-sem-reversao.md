## 26/12/2026 — Fila: pré-teste recusa PR que desfaz a main em silêncio

Item: infraestrutura da fila de lotes (sem item de roadmap).

- Uma receita que circulava para juntar a main nas pilhas do AS.4 (juntar a ponta do #2563 e logo `merge -s ours` do
  squash dele) deixava de fora o que o #2585, o #2478 e o #2568 já tinham posto na main. O diff contra a main mostrava
  as linhas apagadas e o lote as apagaria ao mesclar. Conferido: nenhum PR mesclado até 12h50 desfez esses três.
- `tools/ci/sem_reversao.py`: com a main juntada, todo arquivo em que o PR difere da main tem que ter sido mexido por um
  commit próprio do PR (não merge). Arquivo diferente que só um merge mudou é a main desfeita: o pré-teste falha e
  lista os arquivos. Chamado no começo de `tools/ci/afetados.py`, que o pré-teste já roda (sem mudar o workflow, para
  o PR poder entrar em lote).
- Só acusa quando o arquivo volta a uma versão antiga da main (ou some depois de a main criá-lo): conflito resolvido
  no merge com conteúdo novo (o #2597 em `aco/numeracao.py`) não acusa. Não pega a main desfeita num arquivo que o
  próprio PR também mexe.
- Testes: `tests/test_sem_reversao_ci.py`, repositório git sintético com a mesma história do caso real.
