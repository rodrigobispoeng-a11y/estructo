## 26/12/2026 — MET.20q: flexão e flecha das barras emendadas em linha

- O momento resistente usa o trecho destravado que passa pela emenda, com Cb = 1; antes valia só o da própria barra, contra a segurança.
- A flecha se mede entre as pontas da linha, também no balanço. A compressão já contava a linha inteira.
- As barras que o comando de dividir deixa em linha entram na mesma regra.
- Testes em `tests/test_verificacao_metalica_met21.py`: a barra inteira contra as partes e o momento crítico do balanço.
- Bloqueio: o revisor reprovou nas três rodadas. As duas primeiras foram corrigidas (transversal que só liga; três vigas paralelas entre pilares).
  A terceira achou o mesmo apoio em volta quando a viga chega a outras vigas; falta o critério de qual apoia qual (D-3508).

AGUARDA VALIDAÇÃO: o critério de apoio entre vigas que se cruzam (D-3508).
