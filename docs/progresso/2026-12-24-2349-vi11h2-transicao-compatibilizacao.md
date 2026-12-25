## 25/12/2026 — VI.11h2: viga de transição, nó da ponta e pilar de compatibilização como o TQS

Origem: a V725 da OBRA-8, com M+ de 1.233 kN·m contra 705 do TQS. Três diferenças achadas nos arquivos do pórtico do TQS:

- **D-2994:** no V26 só o vão em que o pilar nasce leva o MULETR; no V22, a viga inteira. Critério
  `portico_transicao_extensao`, lido na importação. 1.274 de 1.291 barras iguais em oito obras.
- **D-2993:** o cruzamento a até 2 mm do fim da ponta de 1 cm junto do pilar é o próprio nó da ponta.
- **D-2996:** o pilar de compatibilização tem a área × 0,1 no pórtico. Critério `portico_area_pilar_compatibilizacao`,
  lido do CRITPOR.

Na V725, o pórtico enrijecido dá no P3 normal 709 × 736 kN do TQS, momento −843 × −831 e cortante 235,5 × 233,6.

Placar da OBRA-4 (mesmo prédio da OBRA-8), na meta da D-1880, antes → depois: esforços 2.430 → 2.554 de 4.512 (diferença
média 12,4 → 11,5 %); reações 442 → 443 de 1.112 (21,6 → 21,1 %); aço de pilares e fundações 24 → 24 de 55. O M+ do vão 2
da V725 vai de 1.233 para 698 kN·m (TQS 705). O momento menor do P3 piora de 5 para cerca de 20 % em oito lances.

Placar da OBRA-3: esforços 1.010 → 986 de 1.562, com a diferença média de 7,7 para 7,6 %; reações 239 → 241 de 434 (13,9 →
13,6 %); aço 66 → 68 de 124. As linhas que saem da meta se espalham por vigas e pilares: os dados do pórtico ficaram iguais
aos do .POR e deixaram de compensar outras diferenças. OBRA-2 igual (medida antes da D-2996).

Testes novos: `test_transicao_extensao_d2994`, `test_grelha_no_no_fim_da_ponta_d2993`, `test_area_pilar_compatibilizacao_d2996`.
Revisor: reprovou a primeira versão (pilar podia ficar sem viga de transição; viga inclinada), corrigida; aprovou a D-2996
com ressalvas de texto e de teste, corrigidas.

Pendências (VI.11h3): D-2995, a área com que o TQS lança as cargas na nervurada de contorno recortado (sondas em L e em U).
Reprocessar: obras com pilar que nasce em viga ou de compatibilização; as do V22 precisam ser importadas de novo.
