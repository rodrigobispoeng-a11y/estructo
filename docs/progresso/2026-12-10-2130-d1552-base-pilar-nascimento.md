## 10/12/2026 — D-1552: base do pilar no pórtico na cota do nascimento, como o TQS

- `analitico/portico.py`: a altura da fundação (HFUN) não desce mais a base do pilar no pórtico; a regra antiga (D-51)
  fica no critério novo `portico_base_na_altura_fundacao` (padrão 0 = TQS). O rebaixo da base continua valendo.
- Oráculo: .POR do TQS V26 — OBRA-9 (R2 em Modelo IV) P12 «NAS AP8012», HFUN 40, base engastada em −1,05; OBRA-4, apoios
  no topo do bloco. Medição da frente de Modelo VI (OBRA-9, caso VTN do TQS, altura da fundação zerada): p10 da razão do
  momento dos pilares 0,58 → 0,70, mediana 1,01 → 1,02, normal igual.
- Testes: `tests/test_portico_base_hfun_d1552.py`; `test_combinacoes_s4a` e `test_cargas_k4b2` ligam o critério (testam a
  regra antiga).
- A D-1552 (texto no #1218) passa a DECIDIDA pela evidência; atualizar o arquivo da dúvida quando o #1218 mesclar.
