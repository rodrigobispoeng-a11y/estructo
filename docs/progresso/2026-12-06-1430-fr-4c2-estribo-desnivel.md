## 06/12/2026 — FR.4c2 estribo da viga de desnível (procedimento França 9504)

- `vigas/desnivel_laje.py` (novo): o negativo da laje junto da viga de desnível pela grelha (mesma regra de
  `lajes.esforcos`, D-440), por estação ao longo do eixo; só onde do outro lado há laje maciça com outro topo.
- `VigaEntrada.desnivel_laje`, preenchido em `vigas.processamento._dimensionar`; `acao_local.calcular_desnivel`
  (faixa de 100 cm × bw, só a área calculada); `dimensionamento.estribos_com_acao_local(md_desnivel=)` soma no ramo
  (As(bw) + Asw,ramo + AsT); `TrechoCortante.desnivel`; estribo fechado; memória da viga.
- Critérios `vigas_desnivel_laje_estribo` (sim) e `vigas_desnivel_laje_minimo` (1 cm). D-1167.
- Testes: tests/test_franca_fr4c2_estribo_desnivel.py (oráculo à mão da área na alma; V2 e V5 do exemplo com a L1
  rebaixada; m_d igual ao das lajes; desligado; espaçamento à mão com m_d maior).
- Pendência: marcar a FR.4c2 [x] no ROADMAP depois do #1014 (a linha vem dele).
