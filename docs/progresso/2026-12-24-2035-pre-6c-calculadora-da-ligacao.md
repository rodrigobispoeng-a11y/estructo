## 24/12/2026 — PRE.6c: calculadora da ligação viga-pilar pré-moldada (NBR 9062) e avisos

- **Conta** (`concreto/ligacao_viga_pilar.py`): as seis tipologias da NBR 9062:2017 (5.1.2.10), Rsec, αR, classe, momento limite e o fator f do pórtico, convertido de αR pela D-2783.
- **Tela:** «Ligação viga-pilar» na aba Calculadora, isolada; e «Ligação pré-moldada» em Modelo › Vigas › Ligações: um clique perto do pilar abre a calculadora com a seção, a capa, o vão, La, Lef, o fck e as barras já
  detalhadas. «Aplicar na viga» grava o fator, com os dados da conta, e Ctrl+Z desfaz. Esquema em 3D, vista e memória em PDF.
- **Central:** PRE-18, fator digitado ou do critério sem cálculo, com o αR que lhe corresponde; PRE-19, ligação sem o momento de engaste, acima do limite ou com menos de 50 % da armadura pelo pilar; K2-LIGACAO-VELHA, a seção
  ou o vão mudou e o fator já não vale; VIG-12, a armadura de cima da viga não é a da ligação.
- **Nada muda** na obra que não usa a calculadora, a não ser os avisos novos do edifício pré-moldado com engaste.
- **Dúvida:** D-2924 (hipóteses adotadas).
- **Testes:** `tests/test_ligacao_9062_pre6c.py`, `tests/test_ligacao_no_modelo_pre6c.py` e `tests/test_calculadora_ligacao_pre6c.py`, com contas à mão.
- **Revisão independente:** reprovou na primeira rodada por dois erros de geometria: na peça contínua sobre um pilar do meio a mola do pórtico saía com o dobro da rigidez, e na viga com caimento o consolo não era lido.
  Os dois corrigidos, com teste que compara a mola do pórtico com o Rsec; também o balanço, o fator do critério sem barras de cima e o aviso da mesa da laje. A segunda rodada
  confirmou as correções e achou a peça com ponta livre além de um pilar tratada como balanço; corrigida, com teste.
- **Capturas:** `docs/capturas/PRE.6c-*.png`.
- **Pendências:** o momento de engaste perfeito do próprio edifício (com o vento) ainda é digitado.
