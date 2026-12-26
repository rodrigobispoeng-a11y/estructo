## 15/12/2026 — GR.2 Desenho da grelha: seções na ordem do TQS, pontas e carga parcial

- Seções das vigas numeradas como o GREFOR: vigas na ordem dos números (V1, V2, …, V2-2 depois de V2), cada uma do início
  ao fim, número novo a cada (bw, h, mesa inteira bf, hf, divisores de flexão e torção) ainda não visto. No edifício-
  exemplo, Tipo, as seções 3 a 13 batem barra a barra com o FOR0004.GRE do TQS (antes a ordem era a do snapshot e a T
  era separada pelo lado da aba): as cores das vigas ficam iguais às do GRE0004.
- Pontas, medidas no GRE0004.DWG (notebook, só leitura): «ENG.90» com h .0075 no sentido da barra, h adiante da ponta
  inicial ou terminando h antes da final; ART no nível da viga; textos de barra 0,1·h adiante e acima da ponta; «S1M2»
  da ponta da laje para o apoio; «ELA» a (.012; −.012) do apoio; trecho plastificado de até 2 cm com divisor de flexão
  no nível 86 com o texto de h 0,000256 (como o «I40» de 1 cm do TQS; só aparece se o modelo tiver o trecho).
- Carga parcial das vigas («Cd») no trecho, do outro lado da linha (hipótese de posição: D-2341).
- Testes: `tests/test_desenho_grelha_gr2.py` (oráculos: FOR0004.GRE do modelo-padrão e do exemplo, GRE0004.DWG).
- Capturas: `tools/bench/capturar_gr1.py <saída> Tipo GR2`; lado a lado: `tools/bench/lado_a_lado_gr.py`.
- Pendências: GR.3 (Cd/Cc num .GRE do TQS com essas cargas). Diferenças de MODELO vistas: o Estructo não põe ENG .90
  nas pontas das vigas nos pilares (o TQS usa ENGVIG 0,90) nem o trecho de 1 cm I40 da laje junto da viga; a 1ª barra
  de laje junto da viga de borda com b .45 (TQS .35). Ficam para a frente de validação da grelha.
