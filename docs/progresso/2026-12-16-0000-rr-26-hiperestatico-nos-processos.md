## 15/12/2026 — RR.26 hiperestático das RPUs nos processos das grelhas

Frente RR (thread «Cortar o tempo do processamento global (4)»).

- Linha do tempo da OBRA-7 (nuvem, 3 processos): as grelhas da transferência acabam em ~140 s e os 3 processos de
  trabalho ficam parados até o fim do pórtico (~237 s); no processo do pórtico, `portico_com_hiperestatico` levava
  32 s (`tools/bench/hiperestatico_portico.py`: TÉRREO 24 s, com a descida dos pilares que nascem resolvendo 3
  grelhas; TIPO-03 e PENTHOUSE 4,5 s cada).
- Agora, com o pórtico num processo à parte, `_portico_com_grelhas_em_paralelo` manda cada planta com RPU sem o
  hiperestático calculado (`_plantas_do_hiperestatico`) a um processo de trabalho (`_hiperestatico_no_processo`: a
  planta sem pilar nascendo leva só a grelha dela; a com pilar nascendo lê todas de um arquivo). O processo grava
  (alterações das RPUs, `hiperestatico.novos_do_processamento`; grelhas resolvidas, `grelha.resolvidas_aqui`) num
  arquivo; o pórtico, depois de montar e carregar, espera a entrega e põe as duas coisas no contexto
  (`hiperestatico.guardar_novos`, `grelha.guardar_resolvidas`); o `pavimento_efetivo` dele as acha guardadas.
- Sem as grelhas resolvidas a transferência ficava 12 s mais lenta (34 → 47 s): os pilares em laje reaproveitavam a
  descida do hiperestático (RR.24). Com elas, 37 s. Voltar pelo processo principal custava ~5 s; agora cada processo
  grava o próprio arquivo.
- Medidas (nuvem, OBRA-7, sem pilares, `global_assinatura.py`): global 423 → 400 s; pórtico pronto 237 → 214 s;
  vigas d27414bdb720 e documentos 9143ba07197b iguais à base (#1710).
- Planta que falha no processo volta como None e o pórtico refaz como antes (o erro sobe lá).
- Testes: `tests/test_rr26_hiperestatico_nos_processos.py` (pórtico com o hiperestático recebido com o mesmo hash e sem
  `calcular`; falha volta None; grelhas resolvidas em outro processo reaproveitadas sem resolver de novo).
- Pendência: medir no notebook (RR.9).
