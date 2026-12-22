## 11/12/2026 — V.13h (VT.2b): abertura de fissuras com a armadura importada do TQS

- `vigas/fissuracao.py`: a armação importada do TQS (`origem = "TQS"`, barras sem MRd) passa a ser verificada:
  todas as barras longitudinais da face tracionada que passam no ponto (pele fora), cada uma com a bitola dela
  (`bitolas_tracionadas`); bitolas diferentes no arranjo da maior bitola com o estribo do TQS, as grossas por dentro,
  σs na camada mais afastada e a maior bitola no wk (`armadura_de_bitolas`, HIPÓTESE CONSERVADORA, D-1790). A armação
  calculada pelo Estructo não muda (oráculos do V.4b2a e da VT.2 seguem passando). A chave do cache do arranjo passou
  a levar a face (a abertura do vibrador é por face).
- Testes: `test_vigas_vt2b_fissuracao_tqs.py` (6, oráculo à mão: 4 ø12,5, 2 ø12,5 + 2 ø10 numa camada, 3 ø16 + 3 ø10
  em duas camadas, barras que passam no ponto, armação do Estructo igual).
- OBRA-2 × TQS (armadura do TQS, esforço de serviço da grelha): 0 → 719 seções verificadas nas 120 vigas; 6 seções
  acima de 0,3 mm, todas com σs > 370 MPa porque o momento frequente do Estructo passa do do TQS (V38: 40,5 kN·m
  frequente × 33,4 kN·m característico no RELGER): diferença de esforço, não de fissuração. O TQS não lista wk e o
  ERROS.DAT das vigas não tem aviso de fissuração.
- Pendente: ler a camada de cada barra do desenho do TQS (D-1790 opção 2); 3 apoios de ponta (V17, V38, V42) onde a
  barra do TQS não chega à face do apoio do Estructo.
