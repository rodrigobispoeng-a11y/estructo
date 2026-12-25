## 24/12/2026 — SE.3f1 Sapata em malha na interação solo-estrutura

- A sapata entra no pórtico como malha de barras sobre as molas do solo, condensada no nó da base de cada pilar. Rígida por padrão, como no TQS; flexível ou
  pela altura (NBR 6118:2023, 22.6.1) no critério «Sapatas na interação com o solo». Sapata com vários pilares: um nó por pilar, com a rigidez cruzada.
- O solver ganhou molas entre nós (`Vinculo.entre_nos`); os modelos sem elas têm o mesmo hash e o mesmo resultado.
- Janela: aba «Sapatas», com tensões, área comprimida, recalque e a tensão em planta. Visualizador: malha, molas, reações e a tabela da sapata.
  Relatório em PDF: resumo e uma página por sapata, com as combinações que mandam.
- Oráculos: N/A ± M/W, rigidez da base à mão, viga de Hetényi na flexível, e o pórtico resolvido de uma vez com todas as barras e molas.
- Achado da revisão, corrigido também nos tubulões e no radier: os 15 % na tensão admissível (e o aumento na estaca do radier) entravam com qualquer parcela de vento;
  a NBR 6122:2022, 6.3.2 só dá o aumento com o vento como ação variável principal (`cargas.vento_principal`). Reprocessar os tubulões na interação e os
  radiers com vento.
- Hipóteses na D-2882. Capturas: `tools/bench/capturar_se3f.py`.
- Falta: vigas de rigidez (SE.3f2), bloco flexível com vários pilares (SE.3f3) e um exemplo do TQS de sapata flexível e associada.
