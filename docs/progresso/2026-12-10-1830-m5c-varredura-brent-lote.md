## 10/12/2026 — M5c (revisão do código): varredura do ELU com as buscas de t das 25 direções juntas

Continuação do M5 (#1206) e do M5b (#1226). Depois deles, a busca de t das 25 direções da varredura de cada N era
metade do tempo dos pilares: um brentq por direção, cada passo com uma integração isolada de um plano.

O item da fila pedia um Newton em t nessas direções; o M5b já tinha medido essa ideia (mais lento, porque N(t) tem
quebras entre os trechos da parábola-retângulo). Aqui o caminho é outro: as 25 buscas andam em passo travado e, a cada
passo, os planos pedidos por todas as direções vão numa integração só (`integracao.resultantes_varios`, a conta
vetorizada do ES.4, que dá o mesmo valor de `resultantes`, bit a bit).

O que mudou:
- `concreto/secao/brent_lote.py` (novo): o brentq do SciPy (`Zeros/brentq.c`, BSD-3; Brent 1973, cap. 4) portado linha
  a linha, com o pedido de f separado da resposta (`Brent.proximo()` / `Brent.receber()`). Mesmas abscissas e mesma raiz
  do `scipy.optimize.brentq`, bit a bit.
- `concreto/secao/elu.py`: `_inicio_da_busca_de_t` (as 13 amostras e o intervalo da troca de sinal, como antes),
  `_ts_para_normal` (as direções que faltam, em passo travado) chamado por `_varredura` e `curva_mx_my`;
  `_t_para_normal_calculado` usa o mesmo Brent, uma direção.

Medido no edifício-modelo (global pórtico + vigas + pilares + fundações, 1 processo, as duas rodadas ao mesmo tempo,
contra a main 8ce1618): texto do global IGUAL depois de normalizar endereços de memória; pilares 388 → 269 s (−31 %);
total 529 → 407 s.

OBRA-4 (pilares com a 2ª ordem forçada, γz recusado → 1,0, só para medir tempo; 3 processos, uma rodada por vez):
do fim do pórtico até ~562 dos 627 lances, main 784 s, ramo 556 s (−29 %). Nenhuma das duas termina na nuvem: o processo
principal passa de 10 GB e é morto por falta de memória perto do fim dos lances, na main também (não é deste item).
Bancada de seções (4 seções × 40 N, varredura + aproveitamentos + curva): 5,9 → 3,4 s, iguais.

Testes: `tests/test_brent_lote.py` (oráculo `scipy.optimize.brentq`: 5 000 casos com funções lisas, com quebra e com
degraus, raiz igual bit a bit; passo travado igual às buscas sozinhas; varredura em lote igual à busca de antes, uma
direção por vez com o brentq do SciPy, em retângulos, L e círculo; N do plano achado conferido por `resultantes`).
Testes de seção, ELU e pilares: 1 036 passam. Nenhum oráculo alterado.
