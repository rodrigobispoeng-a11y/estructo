## 07/12/2026 — VI.10d3a Transferência das lajes ao pórtico por planta

- Item: VI.10d3a (OBRA-4, achado E1 da rodada 7). D-1262.
- O que mudou:
  - `estructo/analitico/transferencia.py`: `transferir(..., isolar=)` e `transferir_edificio(..., isolar=True)`; a
    grelha que falha (exceção ao carregar ou resolver, ou erro S3-SEM-DESTINO/S3-RESIDUO/S3-CASO da transferência dela)
    sai inteira, sem carga pela metade; aviso S3-GRELHA-FORA na planta; `Transferencia.fora`; `avisos_de_fora`.
  - `estructo/aplicacoes/pilares_do_modelo.py` (`portico_resolvido`) e `estructo/analitico/estabilidade.py`: um aviso
    por planta fora, com o nome dela.
  - `estructo/fundacoes/muros/cargas_topo.py`: segue estrito (`isolar=False`).
  - Teste `tests/test_transferencia_por_planta_vi10d3a.py` (oráculo à mão: 85,00 kN do pórtico + 26,22 kN da laje da
    Cobertura = 111,22 kN com o Tipo recusado; 137,44 kN sem falha).
- Pendências: nova rodada da OBRA-4 (reações × TQS); VI.10d3b grelhas G1–G4; fallback por áreas de influência (D-1262).
