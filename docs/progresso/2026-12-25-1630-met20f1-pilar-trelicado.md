## 25/12/2026 — MET.20f1: pilar treliçado inteiro, flambagem do conjunto e vento direto

- O pilar treliçado da macro entra na verificação como uma peça: compressão do conjunto com a flexibilidade da alma, esbeltez e banzo mais comprimido com a
  curvatura inicial e a 2ª ordem (D-3144). O acréscimo entra também nos banzos, nas diagonais e nas travessas.
- O comprimento vai de travamento a travamento das barras que chegam de fora; topo livre, balanço.
- Vento: os banzos recebem o arrasto nos pisos e a pressão da parede (D-3145). Um edifício só com pilares treliçados agora recebe vento.
- Relatório «Perfis de aço» com o quadro «Pilares treliçados»; o mapa de cores marca todos os banzos; «Otimizar perfis» avisa quando o conjunto deixa de atender.
- A viga que chega ao banzo passa a contar com ele como apoio, para a flecha e o travamento.
- Conferido com exemplo publicado, pórtico plano montado no teste e à mão. Teste: `tests/test_pilar_trelicado_met20f.py`.
- Nada muda no concreto: os trechos novos só valem para as barras da macro.
- Pendência: sapata e bloco sob o pilar treliçado (MET.20f2).
