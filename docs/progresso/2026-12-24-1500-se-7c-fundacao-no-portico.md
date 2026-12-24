## 24/12/2026 — SE.7c: a fundação no pórtico espacial

Pedido do Eng. Rodrigo (24/12): a representação visual integrada no pórtico espacial, com a estrutura e os resultados da interação solo-estrutura,
como no programa de referência.

- `estructo/fundacoes/interacao/portico_com_fundacao.py`: o pórtico resolvido com a fundação condensada, estendido com os blocos (corpos
  rígidos), as estacas com um nó por metro e as molas do solo em cada nó, com molas mínimas e com máximas. Não há outro cálculo: os deslocamentos
  do nó do bloco voltam às estacas (ADR-0021). O teste resolve de uma vez todas as barras e molas e compara.
- Visualizador de esforços: na lista «Modelo», «Pórtico com a fundação (molas mínimas)» e «(molas máximas)», ou um só quando os fatores são
  iguais; diagramas e deslocamentos nas estacas; «Somente a fundação»; «Reações do solo» em cada nó, com a tabela de molas, reações e
  deslocamentos da estaca escolhida; os coeficientes das molas aparecem sob o cursor.
- Janela «Interação solo-estrutura»: botão «Ver no pórtico espacial».
- O peso do bloco entra só nas estacas, no caso do peso próprio (D-2797): os esforços são os mesmos da janela da interação, e o nó da base fica
  sem o recalque desse peso.
- Captura: `docs/capturas/SE.7c.png`; roteiro `tools/bench/capturar_se7c.py`.

Pendências: comparar com as telas do programa de referência no notebook; sapatas e tubulões discretizados no pórtico (SE.6).
