## 22/12/2026 — VI.11d3c5: PP −0,3 % do equilíbrio; PP da laje maciça na área da grelha, como o TQS (D-2455)

- **Item:** VI.11d3c5 (fila do 3º placar do modelo-padrão de cargas especiais: PP −0,3 % no equilíbrio).
- **Medido (notebook, só leitura):** `tools/bench/pp_portico_por_piso.py` (novo) soma o caso por piso no pórtico do
  Estructo e no FOR0001.POR do TQS (FUZLL no comprimento flexível: fecha com as reações, 2511,63 tf). −73 kN
  espalhados: −10 nas vigas («−.188» do TQS, arredondamento dele) e −63 nas lajes (área de carga × área da grelha).
- **O que mudou:** a D-2357 vale também para o PP da laje maciça (D-2455); critério sem chave nova.
- **D-2454 (yg do cortante):** o yg não fica gravado (FAIXESTR.DAT = faixas finais de estribo; VIGAS.REP = um d por vão,
  o da última faixa); 20 variantes pelas 13 seções do VIGAS.REP não fecham. Formatos em
  `docs/inventario/TQS-VIGAS-REP-FAIXESTR.md`. Próximo: viga sintética de um vão no TQS.
- **Pendências:** confirmar no próximo placar (equilíbrio do PP e da obra-padrão); pilares P11 L6 e P1/P5 L2.
