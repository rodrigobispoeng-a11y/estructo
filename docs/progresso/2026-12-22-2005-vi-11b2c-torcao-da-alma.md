## 22/12/2026 — VI.11b2c (parte 1): torção das vigas no pórtico só com a alma

- Critério `portico_viga_torcao_da_alma` (padrão 1, como o TQS, D-2535): a mesa fica fora da inércia à torção da viga em
  T, como já ficava na grelha. Medido no TQS pelos giros das barras do .RSX (modelos IV e VI).
- EST-OP-PROTENDIDAS-5VI (nuvem): TSd da V3 da Cobertura 1,96 → 1,32 × 1,32 tf·m; Asw/s 10,1 → 7,2 × 7,4 cm²/m.
- Placar da curta no modelo IV com as correções da VI.11b2a e b: equilíbrio 100 %, reações 100 %, esforços 92 %, aço
  98 %, γz 100 % na meta.
- Testes: `test_portico_torcao_da_alma_d2535.py`; pórtico, vigas, pilares, mesas e transferência verdes na nuvem.
- Pendências: TSd de V1 e V2 do Tipo (agora abaixo do TQS), momento de P5 e P8 no topo, placar da versão de 19 tipos.
