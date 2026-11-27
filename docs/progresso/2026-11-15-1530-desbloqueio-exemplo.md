## 15/11/2026 — Desbloqueio do processamento do edifício-modelo (S7-MURO-SOLO e S2-SECAO-IYZ)

Pedido do coordenador (15/11/2026 09h56 UTC): o `Edificio-exemplo-completo.estr` não processava, e sem isso não sai o
dimensionamento de pilares para as pranchas. Encaixado antes do próximo item do ROADMAP.

### O que mudou
- S7-MURO-SOLO era dado faltando no modelo: o muro M1 (`tools/exemplo_3d.py`) não tinha a σadm do solo sob a base,
  então a base sobre o solo não tinha kv (D-195). O exemplo passa a ter `tensao_admissivel=200.0` kPa; o
  `.estr` completo foi regravado.
- S2-SECAO-IYZ nas vigas T de borda (D-53): regra ajustada pela D-385 (hipótese adotada, a conferir no CT-C). Na
  seção T o Iyz é desprezado e a flexão fica nos eixos locais; aviso S2-SECAO-IYZ-T em vez de bloqueio.
- Resultado: o pórtico do exemplo sai sem erro, as capacidades não bloqueiam e os 6 casos resolvem (≈5 s).

### Testes
- `tests/test_solver_iyz.py`: `test_viga_t_de_borda_flete_nos_eixos_locais` (com e sem o multiplicador do
  diafragma; oráculo à mão) no lugar do teste que esperava o bloqueio.
- `tests/test_exemplo_3d.py::test_exemplo_completo_processa_sem_bloqueio`.

### Pendências
- D-385: confirmar no CT-C.
