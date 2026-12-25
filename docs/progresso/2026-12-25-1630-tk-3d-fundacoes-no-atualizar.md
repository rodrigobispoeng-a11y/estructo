## 25/12/2026 — TK.3d: fundações no «Atualizar pelo Tekla»

**O que mudou**
- «Atualizar pelo Tekla» traz sapatas, blocos com estacas, tubulões e vigas-alavanca que mudaram, entraram ou foram apagados lá (D-3215).
- Tubulão, viga-alavanca, sapata de divisa e sapata corrida voltam também na importação.
- A fundação feita no Tekla e levada para longe do pilar continua reconhecida como a mesma.

**Oráculo** (`tests/test_tekla_atualizar_fundacoes.py`): a mudança feita à mão nas peças lidas, na obra enviada e na importada, com a base esperada
em coordenadas; depois de aplicada, a segunda comparação não acha nada.

**Conferido no Tekla 2025** (`tools/bench/tekla_fundacoes.py`, modelo de teste): sem mexer, nenhuma fundação aparece mudada; a sapata movida se solta do
pilar e a apagada é listada. A cópia de uma sapata ficava de fora sem aviso; corrigido, com teste na leitura simulada.

**Pendências**
- O reenvio não muda no Tekla a medida da fundação feita lá.
