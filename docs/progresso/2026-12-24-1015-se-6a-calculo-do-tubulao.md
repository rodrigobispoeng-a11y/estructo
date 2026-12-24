## 24/12/2026 — SE.6a: tubulão e bases no solo, cálculo

- **O que mudou:** `estructo/fundacoes/tubuloes.py` traz a geometria do tubulão (volume, peso, β, altura da base), as conferências da NBR 6122 e da
  NR-18, o contato da base circular com o solo que só comprime, a menor base que atende e o fuste pronto para o motor de armadura das estacas.
- **Bases no solo:** `interacao/bases.py` dá a sapatas e tubulões CRV e tensão admissível pela média das sondagens, tensões na base, recalque com as
  vizinhas e a bacia, somando o recalque de cada base (D-2799).
- **Conferido:** 32 testes, com contas à mão (núcleo central e meia base comprimida em forma fechada), integração numérica do contato e bacia
  distante contra Boussinesq.
- **Comparado com o TQS** (`tools/bench/placar_sises_tubuloes.py`): 11 tubulões e 396 casos, tensão máxima na base de −2,1 % a +3,1 %, mola horizontal
  até 0,2 %, maior momento do fuste de −5,8 % a +1,4 %.
- **Revisão independente:** a vizinha podia levantar a base numa camada rasa (corrigido, com teste); diferenças do momento registradas com sinal;
  aviso na tensão N/4 fora de 5 a 20.
- **Hipóteses:** D-2840 a D-2843.
- **Pendências:** SE.6b (tubulão no modelo, no pórtico e na janela, bacia das bases na tela) e SE.6c (detalhe e quantitativo).
