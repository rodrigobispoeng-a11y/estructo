## 26/12/2026 — PRE.10d: etapas de montagem nas listas de resultado

- Interação solo-estrutura: a lista «Resultado» traz, depois das combinações da estrutura acabada, as de cada etapa, separadas por uma linha. Diagramas, maiores
  esforços, tensões e molas (CRV e CRH) são os da etapa escolhida; na sapata, também a malha dela. A fundação que ainda não tem pilar de pé na etapa diz isso em vez
  de ficar vazia. A bacia de recalques segue só com a estrutura acabada (D-3616) e avisa quando a combinação é de uma etapa.
- Visualizador de esforços: a lista «Modelo» acompanha o edifício com a janela aberta (etapa nova, renomeada, fora de ordem ou apagada). Nada é calculado sozinho: com
  a etapa da tela desatualizada aparece «O modelo mudou: recalcular a etapa», que volta na mesma combinação,
  com os nomes e as peças do 3D de agora. Durante um cálculo a lista não se mexe (achado da revisão: ela podia dizer um modelo e a tela mostrar outro).
- Conferido sem mudar: as curvas de interação N-Mx-My dos pilares já traziam as combinações das etapas.
- Testes em `tests/test_etapas_nas_listas_pre10d.py`: a etapa com o dobro da permanente dá os diagramas, as molas e as tensões do edifício com o dobro da carga, calculado
  sozinho. Capturas e GIF no PR, pelo `tools/bench/capturar_pre10d.py`.
- Pendência (já era assim): o pórtico espacial, o da fundação e as grelhas não avisam quando o modelo muda com a janela aberta; só as etapas têm o botão.
