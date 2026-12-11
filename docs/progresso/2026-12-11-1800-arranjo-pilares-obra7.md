## 11/12/2026 — Arranjo dos pilares da OBRA-7 × TQS: bitola maior, estribo da tabela e P13 poligonal (D-2060..2062)

- Rodada da OBRA-7 no notebook (main e4a294f): pilares quase só φ10/φ12,5 (TQS φ16–φ25), estribo sempre φ5 c/15
  (TQS φ6,3/φ8), As −34 %. Causas, pela LISPIL/SELEC do TQS: (1) a busca pelo menor peso dá muitas barras finas; (2) a
  tabela de estribos do escritório; (3) AsMin 0,5 % no TQS da obra (mantido 0,4 % pelo Eng. Rodrigo); (4) momentos no
  eixo de maior inércia das paredes P10/P12 4–6× maiores no TQS (pórtico, outra frente); (5) o comparador pareava lances
  pela ordem (corrigido no #1430, D-1882).
- D-2060: critério `pilares_folga_bitola_maior` (10 %): a maior bitola com área até 10 % acima do menor peso, como o TQS.
- D-2061: pilar «Poligonal» que é retângulo, L, U ou T dimensiona e arma como essa forma (P13).
- D-2062: critério `pilares_estribo_por_bitola` (tabela do escritório, decisão do Eng. Rodrigo).
- Testes: `test_pilar_bitola_maior_d2060.py` (6), `test_pilar_poligonal_reconhecido_d2061.py` (5); as janelas da
  calculadora fixam o menor peso e a 18.4.3 onde as contas à mão são assim.
- Pendências: refazer a rodada da OBRA-7 com o #1430 e este PR; frente do pórtico para as paredes P10/P12; P1/P17
  TIPO-02 (20 × 160) recusados pela 17.3.5.3.2 (TQS 4,3 % com AsMax 9 %); N do P13 ~25 % acima do TQS (carga vertical).
