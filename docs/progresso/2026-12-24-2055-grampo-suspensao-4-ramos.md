## 24/12/2026 — AUD: grampo de suspensão na viga com estribo de 4 ramos

- Erro: com 4 ramos cada estribo entrelaçado da cortante tem 2/3 da largura da viga, e o grampo de suspensão saía com essa largura
  em vez da largura toda (D-405: fundo = bw − 2c − 2φt). O desenho e a tabela de ferros davam a peça estreita; o 3D já a desenhava
  com a largura toda. A quantidade e a bitola estavam certas.
- Correção em `vigas/armacao.py` (`suspender`), também para os estribos de suspensão.
- Reemitir as vigas de 4 ramos que recebem outra viga: muda a largura e o comprimento do grampo. Nada a recalcular nos esforços.
- Teste à mão: viga de 60 cm, c = 2,5 cm, ø5: grampo de 54 cm (saía 36). Captura na mensagem ao Eng. Rodrigo.
