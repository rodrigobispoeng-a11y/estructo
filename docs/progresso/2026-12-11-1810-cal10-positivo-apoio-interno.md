## 11/12/2026 — CAL.10 calibração do detalhamento: ponta das barras de baixo nos apoios internos (D-2001)

- Item: etapa de calibração do detalhamento automático (objetivo de 29/11/2026), fatia CAL.10 (fila da CAL.9).
- Mudou: `vigas.armacao._pontas_positivos_apoios` e o critério `vigas_positivo_apoio_interno`
  (`ParametrosArmacao.positivo_apoio_interno`): 10φ, emenda da norma sobre pilares e onde há Md > 0 (padrão,
  18.3.2.4.1 último parágrafo e 9.5.2.2.1), ou 30φ como o TQS. Só onde nenhuma barra de baixo atravessa o apoio.
- Medido (nuvem): OBRA-2 3 511,5 → 3 519,9 kg (30φ 3 527,2; TQS 3 882,8); OBRA-3 R02 2 562,1 → 2 568,4 (30φ 2 572,6;
  TQS 2 644,5); nenhum aviso novo.
- Testes: `tests/test_positivo_apoio_interno_cal10_d2001.py` (oráculos à mão da CAL.8: ℓ0t 30 cm só gravidade, 45 cm com
  +22 kN·m, 30φ 6,775/6,225 m; apoio em viga; barra corrida; porta-estribos; 12 m).
- Decidido pelo Eng. Rodrigo em 11/12/2026 17h33 UTC: emenda da norma (padrão). Fila: estribos cortados nas cargas concentradas; grampos V107.
