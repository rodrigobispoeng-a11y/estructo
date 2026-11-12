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
