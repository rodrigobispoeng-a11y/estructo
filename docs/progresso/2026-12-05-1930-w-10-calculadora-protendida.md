## 05/12/2026 — W.10 calculadora de viga e de laje protendidas

Fatia 5 da frente «Calculadoras isoladas» (thread «Fazer a fatia 5 das calculadoras isoladas»).

- `estructo/protensao/calculadora.py` (sem Qt): verificação de uma seção com monocordoalhas engraxadas pelo motor do
  VigaCalc sem mudança (`_tensoes`, `_limites`, `_elu`, `armadura_ato`): tensões no ato (γp = 1,1) e nas combinações
  quase permanente, frequente e rara (envoltória com e sem a variável) com os limites do nível de protensão; menor
  número de cordoalhas que atende em serviço; ELU com Δσp de 17.2.2 e o hiperestático como ação; passiva mínima e do
  ato; cortante da viga (17.4, Vc com M0) e da laje sem estribos (19.4.1, VRd1 com σcp).
- A laje é uma faixa de 1 m com cordoalhas por metro (feixe/espaçamento); a tela dá o espaçamento máximo do feixe.
- `estructo_ui/janelas/calculadora_protendida.py`: janela no padrão das ferramentas isoladas (formulário à esquerda,
  indicadores, diagrama das tensões nas fibras com a faixa admissível e memória). Botões `calculadora.viga_protendida`
  e `calculadora.laje_protendida` ligados (saíram da lista «em construção»).
- Hipóteses na D-895 (perdas como frações informadas, padrão 6 % e 12 %).
- Teste: `tests/test_calculadora_protendida_w10.py` (oráculos à mão: forças, tensões, n mínimo, ELU com a ativa não
  aderente, armadura do ato, cortante da viga e VRd1 da laje; tela e botões).
- Capturas: `docs/capturas/W-10-calculadora-viga-protendida.png` e `W-10-calculadora-laje-protendida.png`.
