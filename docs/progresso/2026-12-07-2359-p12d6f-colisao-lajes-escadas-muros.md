## 07/12/2026 — P.12d6f Textos afastados das linhas em lajes, escadas e muros

- Item: P.12d6f (fila do P.12d6e, #1097): estender o teste de colisão de textos (`colisao_textos`) às plantas de
  armação das lajes, às escadas e aos muros do edifício-modelo e das calculadoras, e afastar o que colidir. Regra do
  Eng. Rodrigo de 22/11/2026: textos afastados das linhas de ferro e de cota em todos os detalhes.
- O que mudou:
  - `colisao_textos`: a tarja «IMPOSSÍVEL DIMENSIONAR» (nível 244) fica fora da conta (vai por cima do elemento de
    propósito);
  - lajes (`laje_desenho._afastar_textos_das_linhas`, nova passada final depois da `_resolver_choques_finais`): conta,
    por ferro, texto × linha (fôrma, outros ferros, o próprio) e texto × texto com a largura da Romans, e procura o
    ponto e o lado da chamada (a cada 2,5 % do trecho reto), a chamada em uma ou duas linhas (o negativo sobre a viga
    vai para uma metade, fora da viga), a linha da faixa com a largura «(L)», a barra representativa entre as vizinhas
    (sai de cima do título do pilar) e, no reforço do furo, a fração e o lado da chamada; linha de outro ferro ou da
    fôrma pesa 3, a do próprio 1 (a troca de uma pela outra não vale);
  - título da viga também foge das faces das outras vigas e dos pilares (`_deslocar_titulos_das_vigas`; V1 do
    reservatório começava sobre a V3);
  - croqui do estribo de 2 ramos desce a largura e o afastamento (a largura encostava no hexágono);
  - «TELA» do detalhe de emenda das telas centrado num vão maior da diagonal tracejada;
  - escada: «SOBE» fora das divisas dos degraus (escada de 3,0 m: cruzava a do 1º degrau);
  - muro: tabela, resumo e notas à direita das chamadas dos ferros pela largura da Romans (muro de 3 m: a chamada do
    estribo do dente entrava nas notas).
- Números (plantas de lajes do modelo, largura da Romans, sem enchimento e tarja): 153 → 16 choques, todos na volta
  da abertura A1 (L4 do Térreo) e do furo da L6 do Tipo. Tempo das plantas de lajes do modelo: 17 s → 37 s.
- Testes: `tests/test_colisao_textos_lajes_escadas_muros.py` (oráculo à mão da tarja; plantas de lajes do modelo,
  zero fora das duas lajes com furo e zero nas plantas sem furo; escada e muro do modelo; calculadora de escada com 3
  vãos, detalhe do muro em 6 variantes, calculadoras de muro com e sem estacas e de escada).
- Pendência (fila P.12d6g): volta dos furos fora da dispensa em 1:50 (tocos, cata-vento do reforço e barras inteiras
  da faixa vizinha) precisa mexer em dois ferros juntos; a busca em par testada custou 7 min e tirou só 3 choques.
- Capturas antes/depois em /mnt/project-files/estructo/colisao-textos/lajes-escadas-muros/ (render do DXF; retângulos
  amarelos = textos que o teste acusa).
