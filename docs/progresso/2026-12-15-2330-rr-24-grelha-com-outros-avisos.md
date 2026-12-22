## 15/12/2026 — RR.24 grelha resolvida reaproveitada quando só os avisos mudam

Frente RR (thread «Cortar o tempo do processamento global (3)»).

- Linha do tempo do global da OBRA-7 com o RR.23 (nuvem, sem pilares): grelhas 22–162 s; processo do pórtico
  158–290 s, com gerar e carregar 26 s, `portico_com_hiperestatico` 49 s e transferência 48 s.
- O hiperestático das RPUs do pórtico (`pavimento_efetivo`) monta a grelha da planta pela grelha das vigas
  (`vigas.processamento.grelha_carregada`), com a descida dos pilares que nascem nela; a transferência monta a mesma
  grelha (mesmas cargas, mesma ordem) com outro aviso do gerador (sem o K4-NASCENDO-DESCIDA). Hash diferente: as 12
  grelhas se resolviam duas vezes no processo do pórtico.
- `grelha.resolvido`: antes de resolver, procura uma grelha já resolvida da mesma planta com as mesmas contagens (a
  prévia, sem calcular hash) e, se o hash sem os diagnósticos for o mesmo, devolve o resultado dela com o hash e os
  avisos do gerador da nova (o `resolver_snapshot` põe os avisos do snapshot primeiro e os da montagem depois, que
  não dependem dos diagnósticos). A mesma grelha em outro objeto (mesmo hash) também sai da memória.
- OBRA-7 (`transferencia_passos.py`): pilares em laje 15 → 6 s (resoluções 12 → 3); hash do pórtico transferido igual
  (9be83c68…). Global sem pilares (linha do tempo): processo do pórtico ~130 → ~120 s (hiperestático 49 → 38 s), global 496 → 496 s (no ruído da nuvem); vigas d27414bdb720 e documentos 9143ba07197b iguais.
- LIÇÃO: calcular o hash sem os avisos para toda grelha nova (as 13 ocorrências do tipo com as mesmas contagens)
  custava o que se ganhava; a prévia leva a planta e os ids das pontas.
- Testes: `tests/test_rr23_transferencia_sem_resolver_de_novo.py::test_mesma_grelha_com_outros_avisos_nao_resolve_de_novo`.
