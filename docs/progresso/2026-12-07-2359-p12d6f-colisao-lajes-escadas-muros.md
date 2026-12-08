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
  - (08/12, revisão do coordenador) volta dos furos: o reforço do furo cuja chamada não cabe junto da barra vai mais
    longe (5, 8 ou 11 mm de papel) com linha de chamada (`ferro_desenho`, `LINHA_DE_CHAMADA_REFORCO_MIN_MM`); a linha
    da faixa do feixe do reforço vai para a outra ponta; o toco do furo pode usar a barra da ponta e leva a chamada
    junto (`FRACOES_CHAMADA_TOCO`); a barra representativa troca junto com o lado da chamada; troca conjunta de dois
    ferros (`abrir_lugar`: todas as opções de um contra todas as do outro numa matriz de interações);
  - a conta da passada pesa o encosto de verdade (texto encolhido 0,2 mm, como o teste) 10 vezes o quase-encosto
    (folga 0,3 mm), e foi vetorizada (inflado e encolhido numa matriz só; `_cortes_matriz` por separação de eixos);
    a `_resolver_choques_finais` também ficou vetorizada (6 → 2 s);
  - decisão do Eng. Rodrigo (08/12/2026 00h11 UTC): os textos de armadura podem sobrepor vigas e pilares. As linhas
    de viga e pilar da planta levam a marca `viga_ou_pilar`; a passada e o teste (`colisoes(...,
    sobre_vigas_e_pilares=True)`) não as contam; furos, aberturas e borda livre continuam contando.
- Números (plantas de lajes do modelo, largura da Romans, sem enchimento e tarja): 153 → 0 choques. Tempo das plantas
  de lajes do modelo: main 17–20 s, PR 24–26 s (a 1ª versão do PR gastava 37 s).
- Testes: `tests/test_colisao_textos_lajes_escadas_muros.py` (oráculos à mão da tarja e da marca
  `viga_ou_pilar`; plantas de lajes do modelo, zero em todas, com os dois furos; escada e muro do modelo; calculadora de escada com 3
  vãos, detalhe do muro em 6 variantes, calculadoras de muro com e sem estacas e de escada).
- Capturas antes/depois em /mnt/project-files/estructo/colisao-textos/lajes-escadas-muros/ (render do DXF; retângulos
  amarelos = textos que o teste acusa); `lado-furo-*` mostram a L4 do Térreo e a L6 do Tipo.
