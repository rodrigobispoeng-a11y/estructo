## 24/12/2026 — PRE.6a: peso próprio articulado e engaste da ligação no pórtico e na grelha

**O que mudou**
- Na viga pré-moldada, o caso do peso próprio é resolvido com as pontas das peças articuladas e os outros casos com o fator de engaste da ligação; os casos se somam (ADR-0022). A viga moldada no local e o
  edifício comum não mudam, nem as assinaturas deles.
- Propriedade «Ligação com o apoio» da viga: conforme a capa, solidarizada, não solidarizada ou solidarizada na montagem. O fator da ponta é o de «Articular trecho» ou o padrão do edifício, em dois critérios
  novos (flexão vertical e lateral, 0 de fábrica, D-2835).
- Balanço sem ligação na montagem (PRE-07) passa a erro grave.
- Corrigido no Modelo VI: a barra de viga dividida pelos nós da laje repetia a articulação, a mola ou o momento imposto da ponta em cada pedaço; agora só o pedaço do apoio fica com ela. Vale também para a
  viga moldada no local com articulação: obra dessas já processada no Modelo VI precisa ser processada de novo, e o programa não pede sozinho.

**Oráculos** (`tests/test_ligacao_pre6a.py`): viga de 8 m com molas nas pontas, 3f/(2 + f)·qL²/12, e pórtico plano com pilares flexíveis, pela equação dos giros; à mão, no teste.

**Dispensa do ADR:** regra 21 das instruções do projeto (Eng. Rodrigo, 23/12/2026): decisão com padrão igual ao do TQS é adotada sem consultar.

**Revisão independente:** a 1ª rodada achou a viga contínua no pilar com mais de 1 m do apoio à face; corrigido, com teste de 1,2 a 3,6 m, e conferido na 2ª. A 2ª e a 3ª reprovaram só uma correção extra em
dividir e unir vigas; ela saiu desta fatia, os dois comandos ficaram como eram e o assunto virou a PRE.6e.

**Pendências**
- D-2836: flecha e vibração usam a combinação toda articulada; e a articulação ignorada na grelha moldada no local com pilar largo.
- PRE.6b (barra rígida no consolo e na aba), PRE.6c (calculadora do αR e avisos), PRE.6d (seção, capa e peso reais da peça na análise: hoje b × h, aviso PRE-11). Comparação com o EST-PRE-01 no TQS.
- Captura: `docs/capturas/pre-6a-painel.png`.

Ao trazer a main (24/12/2026): os casos resolvidos com a estrutura montada uma vez, o envio por grupos ao solver, o texto rápido do hash e a NLFG do pórtico passaram a distinguir o peso
próprio articulado, com um teste para cada um. Sem viga pré-moldada nada muda.

Consolo no global (P.12e1c2): dois testes supunham a viga contínua no peso próprio. Os oráculos ficaram; o modelo passou a pedir a ligação na montagem com o fator 1 (viga contínua) e no balanço, e um teste
novo confere os quatro consolos com wL/2 quando o peso próprio é articulado.
