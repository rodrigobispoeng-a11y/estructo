## 25/12/2026 — MET.31b Linhas de dobra e lista de peças no CNC

Continuação da MET.31, pedida pelo Eng. Rodrigo em 25/12/2026.

- A chapa dobrada sai com as linhas de dobra: bloco KA no NC (eixo, ângulo com sinal e raio interno) e camada `BEND` no DXF, com «para cima» ou «para
  baixo», o ângulo e o raio. A janela mostra as linhas no desenho da peça.
- Opção «Lista de peças para a produção (MIS, .xsr)», ligada: um arquivo com os conjuntos, as peças de cada um, quantidades, massas, pintura, furos e o nome do
  NC de cada peça, no formato da ajuda do Tekla Structures. As peças que não entram são ditas na janela.
- Oráculo: desenvolvimento à mão; a chapa do arquivo dobrada de volta pelas linhas dá a chapa do modelo, com os furos no lugar e sem espelhar; registros da
  lista iguais aos exemplos da ajuda do Tekla.
- Edifício modelo do IFC: as três chapas dobradas sem recorte saem com as dobras. A massa da lista fecha com a da fabricação: a diferença é a das duas peças
  que não se exportam (5.190 kg da viga de altura variável e 3.171 kg da chapa dobrada com recorte).
- Defeito antigo corrigido (MET.22d): a chapa dobrada do nome «5» e desenhada com 4,75 mm abria 20 mm mais estreita. No edifício modelo, os degraus passam de
  523,9 para 544,1 mm, e a obra ganha 216 kg. A medida nova vale também nas pranchas.
- Revisão independente: chapas dobradas com a dobra para lados opostos, ou em outro lugar em relação aos furos, saíam com a mesma marca; agora são peças
  diferentes. Também com teste: arcos que não se reconhecem não viram dobras falsas, e dois detalhes com a mesma marca de conjunto não se misturam na lista.
- Decisão do Eng. Rodrigo (25/12/2026): a chapa dobrada abre pela medida do desenho. O oráculo da MET.22d mudou com ela.
- Comparação com o Tekla Structures 2025 (peças de teste criadas e apagadas no modelo de teste, nada salvo): dobras e furos iguais em três chapas. Mudou por causa
  dela: colunas do KA, registro W por conjunto com o total, milímetros inteiros na lista e o arco redondo no desenvolvimento.

Decisão do Eng. Rodrigo (25/12/2026): a dobra se desenvolve pela linha média da chapa (D-3272).

**Pendências:** barras da cobertura e das treliças quando a MET.22b lhes
der o comprimento de corte.
