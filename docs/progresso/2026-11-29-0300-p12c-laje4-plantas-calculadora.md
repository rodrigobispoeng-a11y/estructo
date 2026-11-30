## 29/11/2026 — P.12c-laje4: plantas de armação positiva e negativa na calculadora de laje

- O que mudou: a calculadora de laje maciça ganhou as abas «Planta positiva» e «Planta negativa», ao lado de
  «Resultados». As plantas saem do mesmo desenho das plantas do pavimento (`aplicacoes.laje_desenho.documento`),
  chamado por `lajes.calculadora.plantas` com a laje da calculadora, as quatro vigas e os quatro pilares do contorno
  (as lajes vizinhas dos lados contínuos são hipótese de cálculo e não entram no desenho). Título «L1 - Armadura
  positiva»; escala, títulos da forma e padrão de armação pelos critérios das lajes (o padrão do escritório da
  prancha 016 entra junto quando o PR dele estiver na main).
- Desenho comum (vale também para as plantas do pavimento): chamada cruzada por barra da outra direção ou por linha
  de faixa, sem pedaço livre do trecho reto que caiba uma linha, passa para duas linhas no maior pedaço livre; o
  negativo de continuidade volta às duas linhas fora da viga comum (a faixa da própria barra cruzava a chamada
  centrada). Ferro curto de borda segue a 016: a chamada passa da barra e a faixa a cruza, como na prancha.
- Testes: `tests/test_calculadora_laje_plantas.py` (19: duas plantas, título, uma barra por faixa, forma só do
  contorno, continuidade, laje com erro, nenhuma chamada cruzada por linha em cinco casos, abas da tela). Lajes,
  calculadora e desenho: 258 passaram.
- Capturas: `/mnt/project-files/estructo/calculadoras/P12c-laje4-*.png`. Pendente: ok visual do Eng. Rodrigo.
