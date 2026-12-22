## 15/12/2026 — VI.11z5 mesa das vigas da grelha como o TQS (D-2326, D-2327)

- Grelha: critério `grelha_mesa_trelicada_retangular` (viga ao lado da treliçada retangular, como o .GRE), padrão 0:
  ligado, piorava reações (247 → 243) e o As,mín (a flexão tira a mesa da grelha).
- Pórtico e grelha: uma aba só por vão, a menor dos lados com laje (`portico_mesa_menor_aba`, padrão 1).
- Roteiro novo `tools/bench/mesas_grelha_tqs.py`: compara a seção de cada trecho de viga do FOR*M.GRE com a da grelha
  do Estructo. Obra-padrão: com as duas regras, Piso 2 de 7/18 fora para 0/18; Tipo e Cobertura 0.
- Placar 34 (só a D-2327): vigas flexão 280/280, esforços 565/588, cisalhamento 286/294, reações 247/268.
