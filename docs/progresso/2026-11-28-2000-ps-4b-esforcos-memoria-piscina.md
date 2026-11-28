## 28/11/2026 — PS.4b Esforços por superfície e memória da piscina

**O que mudou**
- `estructo/piscinas/processamento.py`: `CalculoPiscina.mapa_esforcos(superficie, comb, grandeza)` dá o polígono de
  cada casca no plano da superfície (u ao longo de a, v ao longo de b, a partir do canto de menor u, v) com o valor da
  grandeza (`analise.GRANDEZAS`); `memoria(c)` dá a memória resumida em linhas (dados, modelo e hipóteses,
  combinações com os fatores, verificações, armaduras por face e cortantes, avisos), base da memória em PDF do PS.5.
- `estructo_ui/janelas/calculo_piscina.py`: o lado esquerdo virou abas «Tensões no solo», «Esforços» e «Memória».
  Esforços: superfície, esforço (ma, mb, mab, na, nb, nab, qa, qb) e combinação (ELU, ELS-CAR, ELS-FREQ), em escala
  divergente simétrica em torno de zero (azul negativo, vermelho positivo) com a convenção de sinal na legenda.
- Testes: `test_mapa_de_esforcos_da_parede_a_mao` (área da superfície = soma das cascas, valores iguais aos do
  resultado combinado), `test_memoria_tem_dados_combinacoes_e_armaduras`, `test_cor_do_esforco_divergente`,
  `test_abas_esforcos_e_memoria`.
- Captura: `docs/capturas/ps-4b-esforcos-piscina.png` (mb da parede PA1.1, ELU vazia com solo seco: engaste na base).

**Pendências**
- Ok visual do Eng. Rodrigo (RV-729). PS.5 detalhamento e emissão. Lista da revisão do PS.3b (B6, B8 e afins).
