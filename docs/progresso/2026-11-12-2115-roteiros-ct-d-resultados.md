## 12/11/2026 — Roteiros CT-D: resultados do CT-D1 no TQS V26.8.42

- O Eng. Rodrigo rodou o CT-D1 no TQS **V26.8.42** com NBR 6118:2023 (rodadas D1-0 a D1-4, 20h14 a 20h58). Números do
  TQS só na pasta privada (`privado/CT-D/RESULTADOS-CT-D1-0.md`).
- Respondidas pelo TQS: D-260 (E ÷ 10), D-261 (Secante + 10 %), D-183 (molas G7 e P1, com Leqv = mín(LEPMOL·bw; Lapo)),
  D-184 (carga na viga vai ao pórtico distribuída no trecho exato; carga linear lançada na laje sobre a viga vira carga
  da viga), D-185 (elástico contínuo e base do pórtico), D-180 (J ≈ 0 em pilar poligonal), D-215 (desaprumo com
  ψ = 1 em 16 pares; ângulos; planta de cargas = ação no apoio, mão direita global, Fz positivo para baixo), D-227
  (TQS "Não altera MB" = leitura (2); "Altera MB" soma o M1d,mín ao M_B; proposta: padrão sem alteração) e "Tipo ≈ 3×"
  (grelha de uma ocorrência; molas com pé-direito típico; o pórtico leva as repetições).
- CT-D3 (D-181): o pórtico do TQS não considera a deformação por cortante. O topo deu 0,49 cm com 100 tf, contra
  0,486 cm previstos sem cortante e 0,559 cm com cortante. CT-D2 (D-97, D-99) não rodado.
- Sem código nem teste novo; resultados repassados às frentes Análise, Blocos e Pilares.
