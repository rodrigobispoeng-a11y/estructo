## 28/11/2026 — Q.3a2 Oráculo de livro das reações nas estacas (Alonso)

- Item: Q.3a2 (R1 Nokkentved e R2 bloco rígido de 6 GL contra exemplo de livro com edição e página).
- Fonte: ALONSO, U. R. *Exercícios de fundações*. Edgard Blücher, 1983 (prefácio de 1981), cap. 3, item 3.1.13
  (p. 76–77) e 9.º e 10.º exercícios (p. 87–88). Livro enviado pelo Eng. Rodrigo em 28/11/2026 (pasta de estudo dele;
  o PDF não vem ao repositório). Bibliografia técnica robusta pela regra de 12/11/2026.
- Teste novo `tests/test_blocos_reacoes_livro.py` (2 testes):
  - 9.º exercício, 6 estacas, N = 2000 kN e momentos de 500 e 400 kN·m: as seis reações impressas (395, 521, 312,
    354, 145 e 271 kN) batem com o R1 dentro de 1 kN (o livro trunca: 395,2, 521,5, 312,3, 354,4, 145,2, 271,5);
  - 10.º exercício, 8 estacas metálicas, N = 8730 kN e momentos de 4970 e 900 kN·m: máxima 1527 kN e mínima 655 kN
    (motor 1527,9 e 654,6; o livro trunca a máxima e arredonda a mínima), cada uma no canto certo;
  - nos dois, o R2 com estacas verticais de mesma rigidez dá o mesmo que o R1.
- Sinais: o livro escreve os momentos pelo eixo da figura; a tradução para o contrato (My > 0 comprime +x, Mx > 0
  comprime −y) segue o lado que a solução impressa carrega, escrito no teste. Valores impressos sem ajuste.
- D-208 (livros): respondida em mais uma parte (Alonso). A anotação na entrada de `docs/DUVIDAS.md` fica para depois
  do PR #710, que mexe nas linhas vizinhas.
- O livro não tem exemplo de 3 ou 4 estacas com momento; o método é o mesmo para qualquer n, e os casos de 3 e 4
  estacas seguem com os cálculos à mão de `tests/test_blocos_reacoes.py`.
- Pendências: nenhuma do item.
