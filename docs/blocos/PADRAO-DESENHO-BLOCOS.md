# Padrão de desenho das pranchas de blocos (Q.1, primeira leitura)

Fonte: quatro pranchas de armação de blocos de coroamento enviadas pelo Eng. Rodrigo em 12/11/2026 (08h40), como
referência a seguir fielmente, desconsiderando folha e carimbo. Os arquivos são de obra de cliente: ficam na pasta
privada do projeto (`privado/REF-BLOCOS/`), **nunca no repositório**. Aqui só o padrão, sem nomes, endereços nem
números da obra. A leitura completa (medidas de cada símbolo, conferência barra a barra) é o restante do Q.1.

## Origem e unidades
- Saída do TQS (camadas do padrão de armaduras do `LAYERST.DAT`: `FERRO`, `FERROLONG`, `TEXTARM`, `LINHACOTA`,
  `INDICACAO`, `TITULOS`, `TITCORTE`, `HACHURA`, `BLOCOEPS`, mais camadas numéricas), prancha A0 desenhada em cm do
  papel; escala dos blocos 1:25; texto do ferro em ROMANS (Standard), altura 0,20 a 0,40 cm no papel.

## Arranjo de cada bloco (ou grupo de blocos iguais)
1. **Título**: os nomes dos blocos iguais ligados por "=" (blocos unidos com "+"), a quantidade "nX" em destaque e
   "(ESCALA 1:25)".
2. **PLANTA**: contorno do bloco, estacas em círculo tracejado com os eixos em cruz, pilar(es) hachurado(s) com o
   nome quando há mais de um, indicação dos cortes A-A e B-B, cotas externas totais. Linhas de distribuição fora do
   contorno, em cima (barras em x) e à esquerda (barras em y), com o texto "n Nk C/s", "2xn Nk C/s" (2x = barra
   que aparece em duas camadas ou dois lados); nas faixas sobre as estacas, "f x n Nk" (f faixas de n barras).
   Bloco grande: a malha desenhada inteira em planta.
3. **Ao lado da planta**: o croqui do estribo horizontal lateral fechado ("2xn N1 φ C/s C=L"), com as
   medidas dos lados.
4. **CORTE A-A e CORTE B-B** abaixo: o bloco com as barras em vista e as cortadas em ponto, pilar com cota (ou "VAR"
   para seção variável), arranques, estacas embutidas (com a cota de embutimento), concreto magro hachurado sob o
   bloco, cota da altura e das distâncias entre estacas, chamada "2xn N1 C/s" na lateral.
5. **Croquis das barras** abaixo de cada corte: inferior em U ("n Nk φ C/s C=L", com as pernas e o trecho reto
   cotados e as dobras arredondadas) e superior em U invertido ("2xn Nk φ C/s C=L").

## Elementos da prancha
- Tabela de aço por grupo de blocos (aço, posição, bitola, quantidade, comprimento unitário e total) e resumo por
  bitola com peso.
- Detalhe típico "Ligação estaca/bloco/pilar" (ancoragem da armadura do pilar e da estaca no bloco, cobrimento
  adicional do pilar em contato com o solo, arranque A = a + 5 cm, B = b + 5 cm).
- Notas de concretagem de blocos, "Corte e preparo da cabeça das estacas" (cota de arrasamento, lastro de concreto
  magro, boa e má posição) e observações gerais (cobrimento, fator a/c, aços).
- Blocos ainda sem detalhamento final saem com nuvem e a marca "NÃO EXECUTAR".

## O que isso muda na proposta
- As posições usuais do escritório são: N1 estribo horizontal lateral fechado; inferior em U nas duas direções
  (malha distribuída e, nos blocos maiores, faixas concentradas sobre as estacas); superior em U invertido nas duas
  direções. O Q.9 parte dessa lista, com as faixas pela 22.7.4.1.1 e a malha de distribuição pela 22.7.4.1.2.
- Há blocos unidos com vários pilares de formas diferentes: o Q.5d usa um caso de teste próprio, inventado, com
  essas características (nenhum dado das pranchas no repositório).
- Os detalhes típicos e as notas entram pela biblioteca de detalhes típicos que o Estructo já tem (J.20).

## Blocos maiores: pranchas 006 e 007 (Q.9f, leitura de 15/11/2026)

Fonte: as pranchas 006 e 007 de armação de fundações (DXF R12 e PDF) que o Eng. Rodrigo mandou em 15/11/2026, com a
ordem "para blocos maiores, use essa referência". Elas ficam na pasta privada (`privado/REF-PRANCHAS/`) e **nunca vão
para o repositório**. Aqui estão só as convenções. As camadas e as cores são as mesmas da 005.

As duas pranchas têm blocos de 2 a 20 estacas. Os blocos de 1 e de 2 estacas seguem o arranjo da 005: estribos
fechados N1, N2 e N3 e planta com faixa. Os de 6 estacas ou mais (blocos com vários metros de lado e altura da ordem de 1,8 m) mudam assim:

1. **Planta com as barras desenhadas.** Todas as barras inferiores aparecem na planta, uma linha por barra, na cor
   do FERRO: as faixas concentradas sobre as linhas de estacas nas duas direções e, onde há, a malha distribuída. As
   linhas de distribuição "2xn Nk C/s" e "n Nk C/s" ficam fora do contorno, em cima e à esquerda, como na 005.
2. **Faixas sobre as estacas** em U, com as pernas subindo pela lateral. A chamada é "f x n Nk φ C=L" (f faixas de
   n barras) e a perna não chega ao topo (da ordem de 45ø a 50ø, bem menor que a altura).
3. **Malha das faces em gaiola.** Em cada direção, dois U iguais por posição, um inferior e um superior invertido,
   com as pernas transpassadas na lateral: "2xn Nk φ C/s C=L". O croqui mostra o U com as pernas e o transpasse.
   Outra opção da 007 é a malha inferior distribuída em U de pernas longas, com a superior reta e pontas de 14 cm.
4. **Pele N1** em dois U horizontais transpassados nos lados menores ("2xn N1 φ C/s C=L"). O croqui mostra o anel
   fechado com as duas emendas.
5. **Cortes:** as barras das faixas aparecem agrupadas sobre cada estaca, com a marca de cada grupo ligada por
   linhas de chamada. Quando há duas camadas, vai a nota "GARANTIR ESPAÇAMENTO (HORIZONTAL E VERTICAL) DE NO MÍNIMO
   2.5cm ENTRE AS BARRAS", com seta.
6. **Croquis das dobras** abaixo dos cortes, um por posição, com as pernas cotadas e as dobras arredondadas.

Critério para usar este arranjo: a D-253 (por enquanto, mais de 4 estacas).

## Regras fixas de arranjo em TODOS os blocos (Eng. Rodrigo, 21 e 22/11/2026)

Valem para 1, 2 e 4+ estacas e para os tipos que vierem (3 estacas, associados, pilares especiais). Guardadas pelo
teste `tests/test_blocos_titulo_planta.py`, que roda nos quatro arranjos.

1. **«PLANTA»** começa na face esquerda da forma e fica logo acima da planta: 2,5·t acima do texto mais alto que está
   sobre a forma (faixas, chamadas como «3 N3»). Nunca no canto da caixa da planta nem flutuando longe dela.
2. **Nome do bloco e «(ESCALA 1:25)»** acima de tudo, no canto esquerdo da planta (cotas e faixas da esquerda incluídas).
3. **Marca B de cima** não encosta no «PLANTA»: em bloco estreito (1 estaca) ela sobe (`_marcas(..., acima_t=7.4)`).
4. **Alinhamentos**: corte A-A no mesmo x da planta, B-B à direita; croquis centrados sob cada corte, topos na mesma
   linha; no 1 estaca o N1 centrado sobre o B-B, topo na altura do topo da planta.
5. **Cortes**: linha entre o pilar e o bloco nos dois cortes (nas sapatas continua sem a linha).
