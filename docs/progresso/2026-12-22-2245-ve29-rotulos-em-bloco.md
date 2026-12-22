## 22/12/2026 — VE.29 e VE.30: valores num desenho só e troca nos deslocamentos

**Itens:** VE.29 e VE.30 (docs/roadmap/40-ve.md), thread «Medir o visualizador de esforços no notebook (4)».

**Diagnóstico.** Com os dados do diagrama já na placa (VE.28), o que mais pesava em cada quadro eram os textos: o
`vtkLabelPlacementMapper` desenha a imagem de cada valor, cria a textura e a manda à placa, um por um, em todos os quadros.
Na grandeza «D», quase toda a troca era a indeformada refeita ponto a ponto, igual em todas as combinações.

**O que mudou.**
- Núcleo: `RotulosEmBloco`, a mesma escolha do VTK 9.5 (árvore por prioridade, ordem de visita pela distância à câmera,
  até 128 nós, teste de sobreposição, espiral dos pontos repetidos), que devolve os retângulos das letras.
- Tela: um ator só com a textura das 13 letras, feita uma vez pelo próprio VTK para cada tamanho. A composição é provada par
  a par antes de usar; onde não dá certo, fica o posicionador do VTK.
- «D»: a indeformada sai dos vetores da cena e o ator fica na cena enquanto as barras forem as mesmas.

**Prova.** Imagens iguais às do VTK em 5 casos × 5 câmeras, noutras resoluções, em projeção paralela e com duas janelas; 105 quadros da OBRA-7 iguais pixel a pixel aos do VE.28 (pórtico
e grelhas, esforços e deslocamentos); mais 40 quadros com giro, zoom e tamanhos de texto variados.

**Revisão.** Reprovado na 1ª rodada por dois defeitos, corrigidos e com teste: a textura das letras era a mesma em todas as
janelas (com duas abertas, trocar ou fechar uma estragava a outra) e as letras não acompanhavam a resolução da janela, que o
Qt só acerta quando ela aparece (escala de 125 ou 150 % do Windows).

**Medida (nuvem, placa simulada, P50).** Troca + 1º quadro: 06-LAZER 164 → 133 ms, 04-TÉRREO 125 → 93 ms. Só a troca em
«D»: 187 → 21 e 82 → 14 ms.

**Descartado.** Reaproveitar o ator da legenda de cores: o VTK refaz os textos do mesmo jeito (7,7 → 7,5 ms).

**Pendências.** Medir no notebook, com o núcleo novo (`ALVO=rotulos` em `tools/bench/ab_dados_na_placa.py`).
