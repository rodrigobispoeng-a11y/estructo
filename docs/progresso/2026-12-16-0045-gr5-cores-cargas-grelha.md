## 16/12/2026 — GR.5 Cores na tela das cargas no desenho da grelha

- Medido na tela do editor gráfico de grelhas do TQS V26 (notebook, cópia do GRE0003.DWG do modelo-padrão, só leitura;
  editor fechado sem gravar, cópia conferida por hash e apagada): nível 12 (linhas de chamada e setas das cargas de
  trecho) em RGB (50, 50, 255), o azul das vigas do nível 4; nível 234 ($CE e «CE…») em RGB (255, 255, 0).
- `desenho_grelha.COR_NA_TELA`: 12 → ACI 5 (era 12, vermelho escuro); 234 continua ACI 2. DXF sem mudança.
- Teste `test_cores_na_tela_das_cargas_como_no_editor_do_tqs` (oráculo: pixels e propriedades medidos na tela do TQS).
- D-2341 fechada. Capturas lado a lado em `/mnt/project-files/estructo/gr5-desenho-grelha/`.
- Pendente: cor na tela do nível 237 (barras rígidas da laje) ainda pela cor do nível.
