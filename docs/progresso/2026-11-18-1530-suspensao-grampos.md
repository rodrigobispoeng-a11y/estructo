## 18/11/2026 — Fatia 2 da viga: suspensão em grampos em U (formato do TQS)

- Pedido do Eng. Rodrigo: detalhe da suspensão como no TQS (exemplos VP2008: «10 N4 ø 10 C=185»).
- `armacao.GrampoViga` e `ParametrosArmacao.suspensao_grampo` (padrão) / `phi_grampo` (10 mm); `suspender` põe os grampos
  na zona da D-293; vão à numeração e à tabela de ferros. Dobradas e estribos de suspensão continuam como opção.
- `viga_desenho._rebatidas_grampos`: U rebatido abaixo da última fila, pernas na vertical do lado de fora, fundo dentro,
  chamada embaixo; as linhas auxiliares passam dele.
- Testes: grampos pelo cálculo à mão (Rd/68,30 kN por grampo, geometria); os testes antigos das dobradas e dos estribos
  de suspensão passam a pedir essas opções explicitamente (oráculos inalterados).
- V2 do caso: 2 N5 ø 10 C=164 (73 + 18 + 73). Captura em estructo/fatia-viga-continua/suspensao-grampo/.
- Pendências: D-405 (ancoragem das pernas, largura do fundo, faixa na elevação).
