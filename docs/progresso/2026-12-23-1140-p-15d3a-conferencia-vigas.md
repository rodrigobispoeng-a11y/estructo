## 23/12/2026 — P.15d3a: conferência da armadura adotada × calculada nas vigas

- O detalhe da viga guarda o As pedido em cada vão e apoio (flexão mais o ΔAsl da torção), a armadura comprimida das seções de armadura dupla e
  os estribos de cada faixa (`aplicacoes/conferencia_viga.py`).
- A adotada sai do desenho: as barras da face que passam pela seção, cada uma pela fração de ℓb que tem além dela. No apoio cada
  lado se confere em separado, e a comprimida nas duas faces (D-2621). As duas peças de um traspasse contam uma vez, e menos
  se o comprimento em comum for menor que ℓb.
- Estribos em cm²/m por ramo (2, 4 e 6 ramos), com o espaçamento máximo; trecho da faixa sem estribo não atende. Onde
  a seção muda no meio do vão, a referência passa a ser a do trecho (também na janela da faixa de estribos).
- Mesma tabela, confirmação ao gravar e ARM-01 dos blocos. Na barra lateral a tabela rola quando passa de 380 px e mostra a primeira falta.
- Os desenhos não mudam.

Medida: sem edição, nenhuma falta nas vigas dos testes (322 posições) nem no edifício de ensaio e na obra-padrão com geometria especial. No
edifício dos extremos, quatro faltas sem edição: o apoio extremo P8 da V2 abaixo da As,mín em dois pavimentos (D-2703) e a V5 com a barra
do vão ancorada menos que ℓb nos dois vãos (D-2704). O detalhe não mudou.

Revisão: três rodadas. A última reprovou duas contas de emenda (dois grupos emendados na mesma seção; negativo quebrado sobre o apoio). As duas
foram corrigidas com teste e conferidas com os casos do revisor, sem uma quarta rodada; o item fica aberto no roadmap até o aceite.

Os detalhes de vigas gravados antes não têm a exigência: os editados ou verificados saem como desatualizados uma vez.

Limitações: a conferência é nas seções de maior momento, não na envoltória decalada inteira; a ancoragem do positivo nos apoios extremos, o
gancho e a altura útil com mais camadas não são conferidos; mover o desenho inteiro em x desloca as seções; a
cópia de uma faixa de estribos deixa de valer se a original for apagada; viga inclinada, protendida e com a armadura importada do TQS ficam sem a tabela. Pele, grampos,
suspensão e reforço de furos não entram.

Teste: `test_conferencia_vigas_p15d3a.py`. Captura: `docs/capturas/P.15d3a-conferencia-vigas.png`.

Pendência: P.15d3b (pilares).
