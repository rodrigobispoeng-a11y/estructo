## 11/12/2026 — CAL.2 calibração do detalhamento: negativo longo escalonado (D-1735)

- Item: etapa de calibração do detalhamento automático (objetivo de 29/11/2026), fatia CAL.2.
- Mudou: `vigas.armacao._escalonar_negativos`, chamado por `armar_viga` com o critério `vigas_negativo_escalonado`
  (ligado no catálogo; desligado em `ParametrosArmacao`, para os cálculos avulsos e os oráculos). A longa de bitola
  grossa fica só onde a decalada passa do MRd do mesmo número de barras finas; as pontas seguem com a fina, emendadas
  por traspasse ℓ0t (D-1735).
- Medição (OBRA-2 e OBRA-3 importadas e processadas na nuvem, scripts da thread fora do repositório): OBRA-2 vigas
  4 012 → 3 944 kg (TQS 3 894), OBRA-3 3 307 → 3 210 kg (TQS 3 082); 19 vigas mudam; nenhum aviso novo.
- (02h20 UTC, pedido do Eng. Rodrigo) longos iguais (quantidade e bitola) sobrepostos viram uma barra só
  (`_juntar_longos`, com a conferência). OBRA-2 3 916 kg, OBRA-3 3 127 kg; 56 vigas mudam; nenhum aviso novo.
- Teste: `tests/test_negativo_escalonado_d1735.py` (contínua de 2 vãos de 6 m, q = 30 kN/m: ponto de troca 4,440 m
  e traspasse de 110 cm à mão).
- Pendências: ok visual das capturas lado a lado (V114, V315 da OBRA-3; V150, V203 da OBRA-2); traspasse menor
  (como o TQS) só com decisão.
