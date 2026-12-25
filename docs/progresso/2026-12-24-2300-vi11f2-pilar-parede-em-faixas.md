## 24/12/2026 — VI.11f2: pilar-parede em faixas no Modelo VI e P·e da protensão por seção, como o TQS

**O que mudou**
- D-2930: o pilar com «Inércia à torção aproximada» entra no pórtico com as lajes em faixas (5 trechos por lance, horizontais entre elas), e a
  viga e a laje ligam à faixa mais perto, sem a mola P1. Critério `portico_vi_pilar_em_faixas` (1 por padrão).
- D-2931: o P·e da RPU reparte-se, em cada seção, só entre as barras que ela corta, em toda a RTE; a nervura entra com a alma.
- Causa do momento negativo das vigas com engaste parcial 28 % acima do TQS na OBRA-7 (V605 e V608): a mola do engaste estava certa; o
  erro estava no apoio (barra única) e na protensão da laje, que não chegava à viga. Agora 11 e 13 %.

**Oráculos:** conta à mão das partes de inércia; estática e pórtico plano montado no teste (Weaver e Gere, 4.9); equilíbrio do bloco com dois
pilares. Revisão independente: cinco casos especiais corrigidos na primeira rodada, aprovado na segunda.

**Placar da OBRA-7:** esforços na meta 1.550 → 1.790 de 3.902; reações 247 → 301 de 1.252; aço 194 → 219 de 543; γz 4 de 4.

**Pendências:** VI.11f3 (V718, V816 e V905 na ponta do pilar-parede). Reprocessar edifícios no Modelo VI com pilar-parede de torção aproximada
ou com laje protendida com RPU.
