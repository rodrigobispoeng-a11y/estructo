# Tabela de ferros do TQS (`<prancha>_TB.LST`, `TABFER.LST`)

Texto (cp1252) gravado pelo TQS ao lado de cada prancha de armação; a `TABFER.LST` repete a da última prancha e não é
lida. Conferido nas pranchas de fundações, vigas e lajes do edifício Guilherme-Anna (V22). Leitor:
`estructo/tqs/tabela_ferros.py`.

- Cabeçalho de página: «Tabela de Ferros», linha de «=», «Planta <prancha> <data> <hora>», traços, «ELEM AÇO POS BIT
  QUANT COMPRIMENTO», unidades (mm, cm). Pode repetir no meio de um elemento (página nova): o elemento continua.
- Título do elemento numa linha própria: nome do pilar, viga, sapata ou bloco (`S1`, `V201`); lajes por planta,
  «<planta> - ARMADURA POSITIVA» e «… NEGATIVA».
- Linha de posição: aço (dois algarismos e uma letra: 25, 50A, 50B, 60B), número da posição, bitola em mm com ponto
  (12.5), quantidade no elemento (já com o multiplicador), comprimento unitário e total em cm inteiros.
- «RESUMO DE AÇO» no fim: aço, bitola, comprimento (m) e peso (kgf); ainda não lido (T.6c).
- Não aceitos (ficam fora da tabela e a conferência aponta a posição): comprimento não numérico («VAR»), bitola com
  vírgula, título só com algarismos.
