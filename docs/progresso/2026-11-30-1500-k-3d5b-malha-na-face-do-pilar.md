## 30/11/2026 — K.3d5b: malha da laje lisa junto do pilar sem viga como o TQS (D-1071)

Frente de validação (R4 da ponte, CT-D4 parte 2), sequência do K.3d5 (#858).

- Leitura do .GRE do Piso 1 do EST-TESTE-VALIDACAO (TQS V26) nos P7, P8 e P9: sem linha extra pelo centroide; a
  linha que corre sobre a face conta como linha que atravessa o pilar e chega ao centroide por barras rígidas;
  cruzamento a 5 cm da face sem nó; largura da malha (35 cm) em todas as barras; ponta de 0,01 m como barra própria.
- Correção (`analitico/grelha.py`), só onde vale a D-1070 (pilar sem viga no meio da laje maciça): as quatro regras
  acima (`linhas_dos_pilares`, `_intervalos` com a borda do pilar, `cruzamentos_junto_ao_pilar`, largura sem o pilar,
  ponta em barra própria por `c_ponta_no_pilar`).
- Resultado: o maior negativo de cada linha a ±0,8 m dos P7, P8 e P9 (caso PP) fica a até 3 % do TQS em todas as
  24 linhas; reação do P8 145,6 kN e (0,36; −2,32) kN·m contra 142,3 kN e (0,32; −2,25) no TQS. Tabela na D-1071.
- Testes (`test_grelha_pilar_na_laje.py`): linha sobre a face para nos cantos e não há linha pelo centroide (à mão);
  vizinha do pilar com a largura da malha e sem nó a 5 cm da face; ponta de 1 cm como barra própria com I/40. O teste
  da ponta pela inércia equivalente (D-1070) foi trocado pelo da barra própria: a hipótese mudou com o .GRE.
- Fica para o Eng. Rodrigo (pontos de validação, D-1071): L.7c1 (a faixa do pilar não é a mais armada no TQS, a
  vizinha é), L.7c2 (P7–P9 de ϕ 20 para ϕ 16; P8 d de 15,0 para 15,1 cm) e M1–M3. Esses testes seguem na grelha
  antiga (critério 0) até o ok. Com a malha nova, 3 dos 131 textos das faixas estreitas cruzam 2 ou 3 linhas (a regra
  pede no máximo 1): ajuste do arranjo dos textos fica para quando L.7c1 for revalidado (K.3d5b2).
- Pendências: K.3d5b2 e K.3d5c (nervurada com capitel, Piso 2 da R4).
