## 14/12/2026 — VI.11i canto V10/V5 do Tipo como o .GRE do TQS (D-2302, D-2303)

- `grelha_viga_apoiada_continua` (padrão 1): a ponta da viga apoiada em outra viga fica ligada, sem a rótula da D-51.
- `grelha_ponta_plastificada_barra_propria` (padrão 1): a ponta plastificada da laje sobre a viga é uma barra própria
  de 1 cm com I/40 junto ao eixo, e a laje tem a inércia inteira até a face (antes, trecho equivalente da D-377).
- Obra-padrão, Tipo: a V10 bate com o TQS barra a barra (reação na V5 +1,8 × +2,1 kN; antes −4,9). Placar 10: vigas
  esforços 526/588, cortante 254, reações 200/268.
- Teste novo `tests/test_grelha_canto_viga_apoiada_d2302.py`; oráculos antigos fixados por
  `viga_apoiada_rotula_antes_d2302` e `ponta_equivalente_antes_d2303`.
