## 23/12/2026 — VI.11c3k: restos da obra-padrão (sapatas e cargas da nervurada)

- **Item:** VI.11c3k (fila da frente A: As,calc da S5, B4 com +1,8 % e o que sobrou da D-2421).
- **Sapatas (D-2499):** a As,calc do TQS é a do maior entre Msd e Md,mín, por isso não batia com a flexão da S5; não era erro. A mesma
  leitura mostrou que o TQS dimensiona com o momento a 10 kN/tf: critério `sapatas_momento_10kn_tf_tqs` (ligado).
- **Nervurada (D-2498, fecha a D-2421):** em todo cruzamento de barras maciças cada uma leva a metade da área, também nas faixas de borda e na
  célula junto do pilar girado; a carga do capitel dentro do pilar vai ao trecho encostado nele. Faixas e células iguais ao .GRE nas 3 casas.
- **B4:** já fechado na main pela D-2447 (nó a ap/3 com três colunas de estacas).
- **Medido (main × ramo, mesmo container):** geometria, aço a até 1 % 254 → 258/260 e a 2 % 258 → 259/260, S6 e S7 em x −2,2 → −0,1 %; obra-padrão,
  aço a até 1 % 535 → 536/536. Esforços e reações iguais na contagem; nenhuma linha nova fora nas duas.
- **Testes:** `test_sapata_momento_10kn_tf_d2499.py` (novo), `test_grelha_resto_nervurada_d2421.py` (agora nas 3 casas do .GRE); 204 arquivos de
  sapatas, fundações, nervuradas, capitel e critérios passam.
- **Pendências:** nenhuma do item. Não copiado do TQS: a plataforma da sapata com a largura do pilar em y nas duas direções (D-2499).
