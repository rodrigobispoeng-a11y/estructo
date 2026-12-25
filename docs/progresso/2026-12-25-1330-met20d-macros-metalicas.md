## 25/12/2026 — MET.20d: macros de tesoura, terças, contraventamentos e pilar treliçado

- Cinco macros no grupo «Aço» e na vista de trabalho, com painel de parâmetros, prévia no desenho e na posição em 3D, contagem de barras e massa.
- Tesoura e pilar treliçado por dois pontos, contraventamento vertical por dois cantos, terças e contraventamento da cobertura clicando num banzo.
- A macro fica no edifício: clicar numa barra dela abre os parâmetros, e aplicar refaz as barras no lugar. As terças acompanham a tesoura (D-3140).
- A tesoura já sugere a quantidade e o afastamento pelos alinhamentos de pilares iguais ao da vista.
- Verificação dos banzos com o comprimento de flambagem de cada plano (D-3141) e apoio da barra que chega à fundação (D-3142).
- Corrigido no pórtico: nó só de barras articuladas podia ser seguro por uma terça articulada nas duas pontas, e a estrutura virava mecanismo.
- Conferido à mão: geometria de cada macro, carga da faixa das terças, 45 kN de reação total e o banzo da cumeeira por N·h = M (1 %). Teste:
  `tests/test_macros_metalicas_met20d.py`.
- Pendência: linhas de corrente, longarinas, flambagem do conjunto do pilar treliçado (D-3143).
