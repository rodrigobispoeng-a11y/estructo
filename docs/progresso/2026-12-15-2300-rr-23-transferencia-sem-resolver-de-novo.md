## 15/12/2026 — RR.23 transferência ao pórtico sem resolver a mesma grelha de novo

Frente RR (thread «Cortar o tempo do processamento global (3)»).

- Medida (OBRA-7, nuvem, `tools/bench/transferencia_passos.py`, depois do RR.22): transferência 79 s =
  hiperestático 18, giros da laje 15, pilares em laje 18, transferir 28; 88 grelhas resolvidas nos passos.
- Pilares em laje: a descida resolvia a grelha de cima com `cm.resolver_casos` (fora da memória do global), embora a
  sem pilar nascendo já viesse resolvida dos processos de trabalho (PG.16), e a grelha com pilar era refeita e resolvida
  de novo na transferência. Agora cada uma sai uma vez (`carregadas`) e os casos vão por `grelha.resolvido`; a grelha
  com o hiperestático herda os outros casos (`grelha.herdar_resolvidos`, como em `hiperestatico`).
- Giros da laje: reduzir a grelha (e refazer o hash dela) a cada pilar → uma vez por planta, com o mestre posto na
  reduzida (mesmo snapshot, hash igual); cada grelha igual se resolve uma vez (4 pilares sem mestre resolviam a mesma).
- Hiperestático das RPUs (`_repartir_pela_inercia`): o eixo da faixa uma vez por RPU, `_m1_nas_pontas` uma vez por
  barra (eram três) e a barra com o meio fora do retângulo do eixo com folga de meia faixa + 5 cm fica de fora antes
  das contas (as contas a descartariam do mesmo jeito).
- OBRA-7: transferência 79 → 52 s (hiperestático 18 → 5,5; giros 15 → 10; resoluções 88 → 55); hash do pórtico
  transferido igual ao da base (9be83c68…).
- Testes: `tests/test_rr23_transferencia_sem_resolver_de_novo.py` (mestre na reduzida = snapshot de antes; nenhuma
  grelha resolvida duas vezes e pórtico igual ao de fora do global; engastamentos iguais sem o retângulo).
- Pendências: a grelha com o hiperestático resolve o caso dele no processo do pórtico (~8 s, 13 grelhas); hash das
  grelhas novas (~5 s); grelhas dos giros com mestre (~1,5 s cada).
