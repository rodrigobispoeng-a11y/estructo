## 25/12/2026 — TK.3d: fundações no «Atualizar pelo Tekla»

**O que mudou**
- «Atualizar pelo Tekla» traz sapatas, blocos com estacas, tubulões e vigas-alavanca que mudaram, entraram ou foram apagados lá (D-3215).
- Tubulão, viga-alavanca, sapata de divisa e sapata corrida voltam também na importação.
- A fundação feita no Tekla e levada para longe do pilar continua reconhecida como a mesma.

**Oráculo** (`tests/test_tekla_atualizar_fundacoes.py`): a mudança feita à mão nas peças lidas, na obra enviada e na importada, com a base esperada
em coordenadas; depois de aplicada, a segunda comparação não acha nada.

**Pendências**
- Repetir a conferência no Tekla do notebook, junto com a da TK.2b.
- O reenvio não muda no Tekla a medida da fundação feita lá.
