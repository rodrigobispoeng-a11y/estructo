## 12/12/2026 — CAL.14 calibração do detalhamento: momento positivo no apoio extremo (D-2112)

- Item: fila da CAL.13, «V116 da OBRA-2 (TQS 10 + 4 ø10, Estructo 0)».
- Achado: a V116 tem momento POSITIVO de 282 kN·m no apoio V801 (apoiada na viga protendida); a 18.3.2.4 b da NBR
  6118:2023 com a Emenda 1:2026 soma MSd/z ao (aℓ/d)·VSd na força a ancorar; o Estructo só ancorava (aℓ/d)·VSd.
- Mudou: critério `vigas_ancoragem_momento_apoio` (padrão sim), `armacao.momento_no_apoio_extremo`.
- Teste: `tests/test_ancoragem_momento_apoio_cal14_d2112.py` (oráculo à mão: biapoiada com M0 = 60 kN·m no apoio,
  As = 3,127 + 0,874 cm²). Testes de vigas, ancoragem, grampos e critérios passando (729).
- Medido: OBRA-2 4 776,2 → 4 783,5 kg (V116 4 ø10 no V801; V107 4 ø10 no V802); OBRA-3 R02 2 286,0 → 2 287,2 kg (V305).
- Pendências: o TQS põe a força inteira em grampos na V116 (10) e o mínimo As,vão/4,5 no V802 (4); cartão ao Eng.
  Rodrigo junto com o ok visual.
