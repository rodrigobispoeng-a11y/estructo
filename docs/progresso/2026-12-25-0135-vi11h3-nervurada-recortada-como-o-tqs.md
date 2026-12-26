## 25/12/2026 — VI.11h3: nervurada de contorno recortado como o TQS

Origem: o TQS lançava até 4 % a mais de carga nas nervuradas da OBRA-8, e a diferença aparecia nos esforços da PAR6. Três regras achadas
nos arquivos da grelha do TQS e numa sonda de doze lajes (D-2995):

- a faixa ou célula maciça leva ao menos p · b/2 (critério `grelha_resto_nervurada_minimo_tqs`);
- a faixa larga junto da borda não tem nervuras: vira barras de quatro larguras de nervura a partir da face (critério
  `grelha_nervurada_faixa_larga_tqs`);
- o pilar já cruzado por uma linha da malha não ganha outra (critério `grelha_nervurada_linha_pilar_tqs`).

Acidental lançada na OBRA-8 (Estructo × TQS, tf): L110 78,69 × 78,77; L501 47,78 × 47,56; L603 85,35 × 85,11; L701 8,65 × 8,55.
Nervuras da L501: 827,6 × 828,1 m.

Placar da OBRA-8, na meta da D-1880, antes → depois (diferença média): equilíbrio 4 → 10 de 10 (1,7 → 0,3 %); reações 443 → 460 de
1.112 (21,1 → 20,3 %); esforços 2.554 → 2.686 de 4.512 (11,6 → 10,6 %); aço 165 de 232 → 171 de 233 (14,4 → 14,2 %); γz fora da meta,
com a diferença média de 1,6 para 1,3 %.

Testes: `test_nervurada_recortada_minimo_d2995`. Os testes antigos com a fôrma fictícia de nervura fina ou com o pilar fora de capitel usam a malha
de antes (`malha_da_nervurada_antes_d2995`), sem mudar o oráculo.
Revisor: reprovou a primeira versão (texto sem o efeito na L501) e a segunda (testes antigos quebrados, armadura por metro na faixa mais
larga que o intereixo); corrigidas.

Reprocessar: obras com nervurada bidirecional de contorno recortado, com faixa maciça larga ou com pilar dentro dela.
Pendências: VI.11h5.
