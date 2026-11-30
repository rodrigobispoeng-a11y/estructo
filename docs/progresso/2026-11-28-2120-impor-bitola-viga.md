## 28/11/2026 — Editor de armaduras: «Impor bitola» por apoio e por vão (janela do TQS V26)

- Botão «Impor bitola» no grupo Viga (ícone próprio `impor_bitola.svg`): janela «Imposição de bitolas (V1)» com uma
  linha por seção da flexão (apoios e vãos), a As do cálculo e a bitola («Cálculo (ø 16)» ou uma imposta);
  «Processar» grava em `Viga.bitolas_impostas` (comando `alterar`, com desfazer) e a viga se reprocessa.
- Cálculo: `ParametrosArmacao.bitolas_impostas`; a seção usa a φ imposta no lugar de `phi_long` (n pela As e pelo MRd
  do arranjo real). Cobertura com barras de outra bitola pela área equivalente e MRd interpolado a favor da segurança
  (D-726, que também corrige a contagem da troca nos vértices da D-412).
- Testes: `tests/test_impor_bitola_viga.py` (7, oráculo à mão no cabeçalho). Suíte das vigas (79 arquivos) passou.
  Captura: `docs/capturas/impor-bitola-viga.png` (antes, janela, depois: 2 N3 + 2 N4 ø 12,5 no lugar de 2 + 1 ø 16).
- D-726: o reforço automático de cobertura segue a bitola imposta da seção (decisão do Eng. Rodrigo, cartão de 28/11/2026).
