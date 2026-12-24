## 24/12/2026 — PG.62: o pré-cálculo do sólido do bloco esparso

- **Problema:** depois da PG.61, dos 672 s dos blocos da OBRA-7, ~280 s eram a decomposição em autovalores do espaço grosso do
  bloco de 24 estacas (8.208 modos, matriz cheia de 539 MB), feita duas vezes: no dimensionamento e na fissuração.
- **O que mudou** (`solido.espaco_grosso`): cada caixa só encosta nas vizinhas, e a matriz é 98,4 % nula. Fatorada esparsa
  (SuperLU no modo simétrico): 0,6 s em vez de 140 s, e o processo gasta ~2,7 GB a menos nessa etapa. Com modo de caixa sem rigidez, vale a
  pseudo-inversa de antes.
- **O resultado:** o espaço grosso é o pré-condicionador dos gradientes conjugados: guia as iterações, e a solução continua a
  do sistema inteiro com a tolerância de antes (1e-12), nas mesmas 295 iterações. Não é igual bit a bit: 63 dos 64 blocos
  são idênticos e, no de 24 estacas, a maior diferença entre os 173 mil números é de 3·10⁻⁸ em valor absoluto e de 1·10⁻⁷
  em relativo (valores acima de 0,01). Armação, bitolas, avisos e situações são os mesmos.
- **Medida** (nuvem, 3 processos, OBRA-7): 672 → 376 s.
- **Descartado:** caixas menores (0,35 m) baixam só de 295 para 278 iterações e não compensam.
- **A seguir:** o que sobra é a resolução do bloco grande (~130 s, duas vezes); a do serviço pode rodar ao mesmo tempo que a
  do dimensionamento quando a memória livre der.
- **Testes:** `test_blocos_espaco_grosso_pg62.py` (oráculo: a decomposição de antes e a solução direta por LU).
