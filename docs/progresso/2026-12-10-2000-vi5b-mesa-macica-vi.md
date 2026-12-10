## 10/12/2026 — VI.5b: mesa colaborante só da laje maciça no Modelo VI (D-1415)

- O que mudou: `portico.secao_da_barra` deixa de forçar a viga retangular em Modelo VI (D-1414); `abas` ignora em VI
  os lados com laje nervurada ou treliçada. Com laje maciça ao lado, a viga é T como no IV (e como o TQS V26).
- Teste novo `tests/test_vi5b_mesa_macica.py` (oráculo à mão: I_T da V6, V5 e bordas do edifício de teste, iguais
  aos do FOR0001.POR do TQS ÷ 0,40); `test_vi_viga_com_mesa_so_da_macica_d1415` substitui o teste da D-1414 (a
  hipótese mudou com o dado do TQS; com a treliçada a viga continua retangular, como a D-1414 mediu).
- Medição: D-1415.
- Pendente: regra do TQS para as vigas junto da L301 maciça na Cobertura da OBRA-10 (retangulares lá).
