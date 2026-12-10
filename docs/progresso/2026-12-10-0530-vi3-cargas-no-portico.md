## 10/12/2026 — VI.2b/VI.3 Modelo VI ligado ao processamento (ADR-0016)

- `transferencia.transferir_edificio`: edifício com `modelo_estrutural = "VI"` vai a `modelo_vi.transferir_vi`: lajes
  de todas as plantas dentro do pórtico (`incorporar_lajes`, VI.2a) com as cargas delas nas próprias barras; só as
  cargas de outros elementos sobre as vigas da grelha vão às vigas pela D-184 (`transferir(..., so_vigas=True)`); sem
  as aproximações da IP.2 (giro/recalque da laje, carga do pilar que nasce em laje pela grelha).
- `incorporar_lajes` passa as cargas do pórtico das vigas divididas aos pedaços (distribuídas, concentradas,
  engastamentos de protensão).
- Importação da pasta do TQS: modelo IV/VI lido do ESPACIAL/PORFOR.LST («Modelo das lajes»: «vigas, pilares e lajes
  discretizados» = VI), `edificio_pasta.ler_modelo_porfor`.
- Testes: `tests/test_modelo_vi_montagem.py` (Σ reações = cargas do pórtico + 25 × 0,12 × 5,8² da laje; corpo livre da
  cobertura N(P3) + N(P4) = 30 kN) e `tests/test_modelo_porfor_vi2b.py`.
- OBRA-10 (agora em VI pela importação), Mz G+Q da base dos P302–P307 / TQS: 1,04 1,08 0,76 1,20 1,27 0,83 (IV com a
  IP.2k1: 0,94 0,89 0,77 0,93 0,95 0,72); topo 1,35 1,41 1,36 1,04 1,03 0,98. Tabela em privado/VI-modelo/.
- Muda os esforços das obras importadas em Modelo VI: PR em rascunho, aguarda o ok do Eng. Rodrigo.
- Fila: VI.3b ligação da base dos P305–P307 (sem nó de laje na seção; TQS cria nós nos cantos), VI.4 aviso, VI.5.
