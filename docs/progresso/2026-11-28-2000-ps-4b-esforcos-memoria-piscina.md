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

**Ajuste (pedido do Eng. Rodrigo, 28/11/2026 15h16 Cuiabá: «Quero a visualização das tensões igual às de sapatas»)**
- O mapa «Tensões no solo» segue o mapa de pressões do SapataCalc (`sapcalc/presentation.py`, `drawing`/`cor_pressao`):
  papel branco, escala contínua azul → ciano → verde → amarelo → vermelho de 0+ ao σ máx. da combinação (as mesmas 5
  paradas), cinza sem compressão (σ ≤ 0), contorno da base, eixos tracejados com x/y, paredes no verde dos pilares
  com o nome, dimensões da base embaixo e a legenda vertical à direita (título, σ mín/máx, σadm, barra, 0+, meio).
- Teste `test_cor_da_tensao_igual_a_da_sapata` (as paradas e um ponto interpolado à mão). Capturas
  `ps-4-tensoes-vazia-na.png` e `ps-4-calculo-piscina.png`, lado a lado com a referência do SapataCalc em RV-729.
