## 25/12/2026 — TK.2: atualizar o edifício aberto pelo modelo do Tekla

**O que mudou**
- BIM › Tekla › «Atualizar pelo Tekla»: compara o edifício aberto com o modelo aberto no Tekla, mostra a lista e, aceita, aplica num passo que o
  Ctrl+Z desfaz. Vêm seções, posições, furos, espessuras e peças novas; cargas e critérios ficam.
- «Enviar ao Tekla» lê o modelo antes: reconhece pelo lugar as peças feitas no Tekla, sem criar outra, e deixa como estão as que foram mudadas lá.
- Vigas e lajes são lançadas no Tekla pela linha de cima, para a troca de seção não tirar o topo do nível.

**Oráculo** (`tests/test_tekla_atualizar.py`): a mudança feita à mão nas peças lidas. No Tekla 2025 SP4: 35 peças mudadas por fora do Estructo e trazidas certas; o
edifício-exemplo e o de aço, sem mudança, dão «nada mudou no Tekla».

**Pendências**
- D-3212: elemento feito no Tekla e movido mais de 10 cm aparece como novo; o apagado no Tekla é só listado (TK.2b).
