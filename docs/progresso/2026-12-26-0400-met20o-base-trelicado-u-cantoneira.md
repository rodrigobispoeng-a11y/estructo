## 26/12/2026 — MET.20o: placa de base do pilar treliçado, do U e da cantoneira

- A calculadora aceita U e cantoneira na placa de base, e cada banzo do pilar treliçado ganha a sua, sobre a fundação do pilar inteiro e ao lado das outras (D-3555).
- A força da diagonal e do contraventamento que chegam ao pé soma com a do pilar. Antes ela não chegava aos chumbadores, também no pilar I. A viga de aço que passa
  contínua pelo pé conta dos dois lados.
- A revisão achou o U e a cantoneira espelhados na conta em relação ao 3D: corrigido, com o centro de gravidade da conta comparado ao do 3D em qualquer giro.
- No detalhe da base, a linha de cotas de fora se afasta quando um número da de dentro sobe.
- A arruela do chumbador de 1" tinha 99 mm no detalhe e 80 na lista: agora 80 nos dois.

Testes: `tests/test_base_trelicado_u_l_met20o.py`, com a seção do 3D, a estática e contas à mão.

Capturas: `docs/capturas/MET.20o-u.png` e `MET.20o-cantoneira.png`, por `tools/bench/capturar_met20o.py`; `MET.20o-detalhe-u.png`, por
`tools/bench/capturar_detalhe_ligacao.py`.

Pendências: chapa de nó na flexão da placa de base; sapata com viga alavanca; armadura da estaca que sobe no bloco.
