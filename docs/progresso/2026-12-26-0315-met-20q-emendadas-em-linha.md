## 26/12/2026 — MET.20q: flexão e flecha das barras emendadas em linha

- O momento resistente usa o trecho destravado que passa pela emenda, com Cb = 1; antes valia só o da própria barra, contra a segurança.
- A flecha se mede entre as pontas da linha, também no balanço. A compressão já contava a linha inteira.
- As barras que o comando de dividir deixa em linha entram na mesma regra.
- Testes em `tests/test_verificacao_metalica_met21.py`: a barra inteira contra as partes e o momento crítico do balanço.
- Bloqueio: o revisor reprovou nas três rodadas. As duas primeiras foram corrigidas (transversal que só liga; três vigas paralelas entre pilares).
  Os apoios corrigidos no MET.20r (nó de treliça e escora presos também de lado) valem aqui.
  A terceira achou o mesmo apoio em volta quando a viga chega a outras vigas. A regra passou a ser a articulação e a rigidez (D-3508), com teste.
  A quarta, liberada pelo Eng. Rodrigo com o critério aprovado, achou o erro com viga de concreto na emenda e a linha apoiada em viga fraca; corrigidos.
  A quinta, também liberada por ele, achou a emenda sobre nó preso só na vertical, a emenda no balanço com peça na ponta e o X partido no cruzamento;
  corrigidos, com teste.
- Já com o MET.20r e o MET.20s dentro: a emendada que passa por cima de pilares mede cada vão entre eles.
- A sexta revisão achou a corrente que encurtava o contraventamento emendado e o balanço da terça emendada sem medir, com rótula ou com peças no
  caminho; corrigidos, com teste. `tools/bench/sortear_emendadas.py` compara a inteira com a partida.
- A sétima revisão aprovou. O que ela viu além deste item (barra por cima de outras vigas e linha com funções misturadas) ficou no MET.20t, que entra junto.
