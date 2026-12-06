## 06/12/2026 — FR.4c2 estribo da viga de desnível (procedimento França 9504)

- `vigas/desnivel_laje.py` (novo): o negativo da laje junto da viga de desnível pela grelha (mesma regra de
  `lajes.esforcos`, D-440), por estação ao longo do eixo; só onde do outro lado há laje maciça com outro topo.
- `VigaEntrada.desnivel_laje`, preenchido em `vigas.processamento._dimensionar`; `acao_local.calcular_desnivel`
  (faixa de 100 cm × bw, com a mínima por padrão); `dimensionamento.estribos_com_acao_local(md_desnivel=)` soma no ramo
  (As(bw) + Asw,ramo + AsT); `TrechoCortante.desnivel`; estribo fechado; memória da viga.
- Critérios `vigas_desnivel_laje_estribo` (sim), `vigas_desnivel_laje_minima` (sim, hipótese conservadora) e
  `vigas_desnivel_laje_minimo` (1 cm). Vão até 1,0 m sem estação usa as de até 0,50 m das faces; subtrecho usa o m_d
  do vão; erro na leitura vira aviso. D-1167 (cartão: com ou sem a mínima).
- Testes: tests/test_franca_fr4c2_estribo_desnivel.py (oráculo à mão da área na alma; V2 e V5 do exemplo com a L1
  rebaixada; m_d igual ao das lajes; desligado; mínima ligada/desligada; vão curto; projeção em eixo em L; ação local
  junto; espaçamento à mão com m_d maior). Revisão independente: 1ª REPROVADA (mínima, vão curto, diagonais), 2ª APROVADA.
- Pendência: marcar a FR.4c2 [x] no ROADMAP depois do #1014 (a linha vem dele).
