## 24/12/2026 — PRE.16a/16b: fôrmas na arrumação da obra de referência e armadura do pilar por peça inteira

- **Fôrma:** viga em elevação, planta e seção, com os apoios de estoque e a lista por pavimento; pilar com os níveis pela base; título do grupo (D-2788).
- **Armadura do pilar:** `pilares/peca_unica.py` (armadura única, saque, transporte e levantamento, emendas e faixas) e
  `aplicacoes/peca_pre_moldada_armadura.py` (cálculo do modelo e prancha, com a fôrma ao lado). Entra no «Gerar detalhamento» no lugar do detalhe por
  lance; a seção não coberta continua por lance, com aviso (D-2820).
- **Critérios novos:** nove, na categoria Pré-moldados.
- **Pendências:** consolos e pinos (PRE.5), cálice (PRE.14), conferência com o TQS no notebook (EST-PRE-01).
- **Revisão:** reprovada na primeira rodada, porque um pilar que não atendia saía armado e sem aviso. Corrigido com teste: ele volta a sair como impossível
  de dimensionar. Corrigidos também o vão sem estribo quando falta um lance e a posição das faixas no pilar inclinado.
