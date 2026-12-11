## 11/12/2026 — CAL.4 calibração do detalhamento: positivo cortado e estribos por trecho (D-1739, D-1821)

- Item: etapa de calibração do detalhamento automático (objetivo de 29/11/2026), fatia CAL.4.
- Mudou: `vigas.armacao.armar_viga` (D-1739, critério `vigas_juntar_positivo_cortado`): o positivo cortado cujo
  trecho (aℓ + ℓb além do ponto necessário) chega às duas pontas das barras que vão aos apoios vai aos apoios com
  elas numa posição só, ancorado com a As,ef de todas. `vigas.dimensionamento._faixas_de_estribos` (D-1821,
  critérios `vigas_estribo_trechos` = 4 e `vigas_estribo_trecho_minimo` = 1,00 m): cada vão em até 4 trechos iguais
  de pelo menos 1 m, cada um com o estribo da maior |Vsd| dele (`TrechoCortante.faixas`), como o ESTRIB.LST do TQS;
  a armação faz uma faixa de estribos por trecho e o editor confere cada faixa pela exigência dela.
- Medição (nuvem): OBRA-2 (121 vigas com armadura do TQS) 3 797 → 3 802 kg (TQS 3 893): só a V107 muda (4 ø25 aos
  apoios numa posição, +5 kg de ganchos); estribos iguais (839 × TQS 841), os vãos caros da OBRA-2 são de torção.
  OBRA-3 R02 estribos 703 → 682 kg (VP102 55,5 → 33,7); OBRA-3 R00 640 → 610 kg (V116 20,6 → 13,4 × TQS 15,6).
  Nenhum aviso novo.
- V107: os estribos do Estructo (ø5 c/11) já cobrem a exigência; o c/12 do TQS no 1º trecho vem da Vsd dele (196 ×
  184 kN, carga do pilar que nasce a 1,30 m).
- Teste: `tests/test_positivo_estribos_cal4_d1739.py` (biapoiada de 5 m com Vc0, Asw,mín e os espaçamentos dos
  trechos à mão; biapoiada de 3 m com o positivo junto e o ℓb,nec à mão; corte curto que fica como estava).
- Pendências: ok visual (capturas V107 e V116). Fila: trechos cortados também nas cargas concentradas (o TQS corta);
  V313 da OBRA-3 R02 recusa na armação (apoio sem vão vizinho, já na main).
