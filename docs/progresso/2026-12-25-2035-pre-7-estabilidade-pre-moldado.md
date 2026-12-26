## 25/12/2026 — PRE.7: estabilidade global do edifício pré-moldado

- Cada peça pré-moldada leva o redutor de rigidez do Anexo A da NBR 9062 no ELU, com os valores de fábrica do TQS: pilar 0,40, 0,55 ou 0,70 pelo número de pavimentos,
  viga 0,50 e laje de painel ou de vigota 0,25. O que é moldado no local segue com a NBR 6118. Vale no pórtico, no Modelo VI, na mola da laje e nas grelhas das protendidas.
- A rigidez axial dos pilares não é mais majorada no edifício pré-moldado.
- O tipo da edificação é deduzido das lajes, ou escolhido, e dá o limite do deslocamento no topo e entre pisos (tabela 7). A janela Estabilidade global, o resumo estrutural e o memorial
  mostram o limite usado.
- Avisos: γz acima de 1,20 sem o γz inteiro da norma, γz a partir de 1,30, e edifício seguro só pelos pilares engastados na fundação (PRE-23).
- Nove critérios novos na categoria «Pré-moldados»; nenhum é lido no edifício moldado no local, que não muda.
- Hipóteses em D-3610 a D-3612. Oráculos: γz do pilar em balanço, limites e fatores à mão em `tests/test_estabilidade_pre_moldada_pre7.py`.
- O caso das bainhas de duas vigas (PRE.13b) guarda a rigidez com que foi montado; a conferência dele não mudou.
- Consequência: os edifícios pré-moldados já processados precisam ser reprocessados.
