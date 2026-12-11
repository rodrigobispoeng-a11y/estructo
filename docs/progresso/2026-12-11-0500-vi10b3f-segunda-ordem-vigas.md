## 11/12/2026 — VI.10b3f: 2ª ordem global (0,95·γz) no ELU das vigas pelo pórtico (D-1850)

- Item: VI.10b3f (thread «Resolver o pórtico do TQS no Estructo»; continuação da VI.10b11, D-1771).
- Achado: o Mk+ de 17,0 kN·m da V327 da OBRA-8 (04-TIPO_02, sobre o P957) no VGESFS do TQS sai exato, nos oito extremos
  de vão da V327, da envoltória das combinações ELU1 do pórtico do TQS (FOR0001.RSX lido: cabeçalho de 60 bytes, por
  bloco 2640 nós × 48 B, 3588 barras × 96 B, 83 apoios × 48 B; 17 casos + 78 combinações) com os casos de vento ×
  «GAMAZ» do VIGAS/PRJ-0006.TEV = MultH do PORALF = 0,95·FAVt (até 1,433, sem corte em 1,3). Decomposição da
  combinação 68 (PP_V + PERM_V + EMPU + 0,86HIPER + 0,5ACID_V + VENT2): verticais VTN 11,6 + vento 4,3 × 1,334 = 17,3.
- O Estructo: vento 3,0 (TQS 4,3) sem majoração nas vigas; verticais VTN 1,4 (TQS 11,7, D-1851 aberta).
- Mudança: `estructo/vigas/segunda_ordem.py`, `esforco_do_portico(..., segunda_ordem=)`, critério
  `vigas_segunda_ordem_global` (padrão 1). Fator por combinação: 1 até `gama_z_nos_fixos`; 0,95·γz/FAVt acima, sem corte
  em 1,3 (aviso), como o TQS. Calculado uma vez por pórtico (OBRA-8: ~42 s).
- Teste: tests/test_vigas_segunda_ordem_vi10b3f.py (fator à mão, γz do pilar em balanço à mão, superposição na viga).
- Medida OBRA-8 (main + #1293 + #1297 + este): TIPO_02 239 → 244 linhas dentro; V327 Mk+ 4,05 → 5,53 kN·m (TQS 17,0).
- Pendência: VI.10b3g (D-1851) verticais do VTN na torre da escada (normal do P955 no LAZER, V114; P957 tracionado no
  TQS).
