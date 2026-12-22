## 20/12/2026 — GR.13 Carga do pilar que nasce em viga no desenho da grelha

- **Medido** no GRE0003.DWG da Transição da obra-padrão (TQS V25, rodada de 13/12): o P16, que nasce na V5, sai como
  rótulos de viga «C34.50», «C22.82(2)», «C4.62(3)», «C6.92(4)» (nível 11, h .05, em x + .1 e y + .075, o caso n
  .0625·n acima), cada um com uma seta vertical no nível 12; o «X» no nó, o contorno do pilar no 207, e o rótulo da
  viga («.30») parte no nó do pilar. Sem o $CE.
- **O que mudou:** `desenho_grelha.com_pilares_nascendo` põe no desenho a carga dos pilares que nascem em viga da
  grelha do último global (a das vigas; a janela pega por `resultado_do_global.grelha_do_global`) ou, sem global, da
  descida (`vigas.processamento.grelha_carregada`); `montar` desenha essas cargas como o TQS e `pilares_da_planta`
  inclui o contorno do pilar que nasce.
- **Conferência:** `tools/bench/comparar_desenho_grelha.py obra-padrao <EST-OBRA-PADRAO>`: Transição com o contorno
  207 70/70 e os rótulos C nas posições do TQS (valores da descida, sem global, 40,32 × 34,50).
- **Teste:** `tests/test_desenho_grelha_gr13.py`.
- **Pendências:** o caso 1 do TQS é a carga estimada antes do pórtico (34,50) e o do Estructo a soma dos casos (D-2335).
