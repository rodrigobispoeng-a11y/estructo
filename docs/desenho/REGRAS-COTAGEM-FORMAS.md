# Regras da cotagem automática da planta de fôrmas (CA.1)

Pedido do Eng. Rodrigo (10/12/2026): o botão «Cotar automaticamente» do modelador deve chegar ao nível das entregas
reais em qualquer planta, com poucos ajustes manuais. Este documento registra as regras, de onde vieram e onde estão no
código (`estructo/desenho/cotagem_cadeias.py` e `estructo/desenho/cotagem_automatica.py`). Toda cota passa pelo
estilo de fôrma de `desenho/estilos_cota.py`.

## Fontes estudadas

- TQS, «Cotagem automática de formas» (docs.tqs.com.br): cadeias externas por lado, cadeias internas que reconhecem os
  painéis de laje e os critérios «distância à linha de cotagem», «distância à largura total», «eliminar projeções de
  cotas repetidas», «distância mínima para cotagem», «desalinhamento de pilares» e «distância máxima para alinhamento de
  cotas».
- Entregas reais do escritório: OBRA-1 (folhas 010, 011, 012) e OBRA-3 (009, 012, 021, 029), com as fôrmas do TQS em
  DXF (`*-PLA-FOR-*.DXF`) lidas cadeia por cadeia (agrupadas por linha e classificadas pelos pontos medidos).
- Os arquivos das obras ficam fora do repositório (privado/OBRA1-EMISSAO, privado/OBRA3-EMISSAO).

## Regras

| # | Regra | Origem | Código |
|---|---|---|---|
| R1 | Quatro lados cotados, cada um com a cadeia das faces e a total. | Entregas (todas as folhas) | `QUATRO_LADOS` |
| R2 | A cadeia das faces de um lado mede a envoltória vista dali: as faces dos pilares que se veem (≥ 75 % da largura sem sólido na frente), as duas pontas da cadeia e os degraus do contorno maiores que 10 cm. Degrau de viga a menos de 40 cm de uma face de pilar não entra (o pilar manda). Elemento a mais de 5 m da face mais de fora do lado não entra (8 m nas pontas). | TQS OBRA-1 Térreo, cadeias conferidas cota a cota | `envoltoria` (D-1480, D-1484) |
| R3 | A laje que passa da viga (beiral, balanço) entra na envoltória pelas pontas e degraus, mas não esconde pilar. | TQS OBRA-1 Cobertura («71» do beiral) | `com_bordas` |
| R4 | A total vai de ponta a ponta da cadeia daquele lado, não da planta inteira. | TQS OBRA-1 Térreo (809 à esquerda, 1199 à direita) | `cotas_da_planta` |
| R5 | Sem eixos de locação lançados, não há cadeia de eixos nem acumulada (só com a espécie «Alinhamentos sem eixos»). | Entregas: acumulada só com eixos | D-1481 |
| R6 | As linhas externas ficam além dos títulos de pilares e vigas da borda. | Entregas | `TITULOS_FORA` (D-1482) |
| R7 | Cadeias internas pelos painéis (vazios fechados por pilares, vigas e muros, e as lajes): escolha gulosa das linhas que atravessam mais painéis ainda não cotados, a cerca de 1/3 do painel, longe dos títulos; cada linha mede a largura de todo sólido cortado e os vãos livres; corta-se num vão por fora da planta ou num sólido deitado ao longo da linha; fica só o pedaço que atravessa painéis novos; cadeia inteira repetida sai. | TQS (reconhece os painéis; «eliminar projeções repetidas»); entregas | `cadeias_internas` (D-1483) |
| R8 | Todo pilar localizado nas duas direções: se nenhuma cadeia passa pelas duas faces dele, uma cadeia curta ao lado do pilar, no painel vizinho, a 3–10 mm de papel: com uma face já cotada só a largura; sem nenhuma, até a primeira face já cotada de um dos lados (a mais curta), sem trecho menor que 15 cm e sem texto sobre título. | Entregas OBRA-1 («25 39», «35 14» ao lado de P6, P7, P13) | `cadeias_dos_pilares` (D-1485) |
| R8b | Pilar solto que ainda ficou sem cota (sem painel nem coordenada cotada perto, como no topo da fundação): uma cadeia pela fileira dos pilares alinhados com ele, presa à coordenada já cotada mais perto. | Locação de pilares das entregas | `_fileiras` (D-1485) |
| R10 | O número da cota interna anda ao longo da linha, dentro das chamadas, quando no meio ele cairia sobre um título, uma marca de nível, outro número ou a linha de uma cota interna da outra direção. | TQS (texto deslocado) | `deslocamento_livre`, `DesenhoPlanta.deslocamento_texto` (D-1486) |
| R9 | Na envoltória, pontos a menos de 5 cm viram um só (o do pilar fica), menos duas faces de pilar (1 cm); eixo de pilar excêntrico a menos de 5 cm da face sai; face vizinha a menos de 3 cm do pilar não prende a cadeia. | TQS «distância mínima para cotagem» | `MEDIDA_MINIMA`, `TRECHO_EIXO_MINIMO`, `VIZINHA_MINIMA` |
| R11 | Sólido inclinado (viga em diagonal, mais que 1:20) corta a cadeia interna como o sólido deitado: a viga inclinada se cota pelas pontas, não pelo ponto em que a linha a corta. | Entregas (nenhuma cota até o meio de viga inclinada) | `_corridas` (D-1487) |
| R12 | Vazios lado a lado na mesma linha de cota formam uma cadeia só (viga → vazio 1 → vazio 2 → viga); a fileira de pilares fica a 6 mm de papel das outras linhas de pilar; os números das cotas de vazio também andam (R10). | Entregas (shafts) | `_juntar_aberturas`, `_fileiras` (D-1487) |
| R13 | Na envoltória, o degrau mais de 1 m à frente da face de pilar mais perto dele (a menos de 40 cm) fica, e essa face recuada sai; o pilar volta a ser localizado pelas cadeias curtas (R8). | Entrega OBRA-1 Térreo («296 31 443», sem a face direita do P29, recuada 2 m) | `envoltoria`, `RECUO_MINIMO` (D-1488) |

## Resultado medido (10/12/2026)

- OBRA-1 Térreo: as quatro cadeias externas iguais às do TQS cota a cota; embaixo, «296 31 25 393 25» contra
  «296 31 443» da entrega, que mede a viga V19 numa segunda linha («14 415 14») e não marca a largura dos pilares
  redondos BC2 e BC3 na primeira (um caso só; os outros pilares redondos das entregas aparecem com a largura).
- Pilares sem localizar nas duas direções (R8): OBRA-1 Térreo 20 → 3, Superior 16 → 1, Cobertura 9 → 1; OBRA-3
  Térreo 10 → 2, Superior 16 → 4 (os que restam estão em cantos sem painel vizinho dos dois lados).
- Varredura em mais 7 obras (OBRA-2, OBRA-7 a OBRA-12; 54 plantas): nenhum erro,
  0 a 2 pilares sem localizar por planta nas obras de casa; até 41 s na planta maior (OBRA-8 1º Lazer).
- P6 e P13 da OBRA-1 cotados «25 39» e «30 20», como na entrega.
- Números de cota interna sobre títulos ou sobre outros números (R10): OBRA-1 Térreo 0, Superior 1, Cobertura 1;
  OBRA-3 Térreo 0.
- Varredura das 9 obras (66 plantas, após R11/R12): número sobre número 0 em todas; número sobre título até 2 nas
  casas e até 4 no 1º Lazer da OBRA-8; trechos abaixo de 5 cm só onde a geometria os tem (faces de pilares a 2 cm).

## Pendências

- Poucos números ainda tocam um título onde não há lugar para andar (0 a 3 por planta, em cantos apertados como a parede
  inclinada da OBRA-10 Cobertura). Sem posição livre, o número fica onde cobre menos: cruzar a linha de outra cota
  pesa 1/10 de tocar um título (`PESO_LEVE`); as cadeias de pilar testam até 15 mm de papel e a fileira fica longe das
  cadeias já postas, externas incluídas.
- Critérios (Formas): `formas_cotagem_degrau` (0,10 m), `formas_cotagem_profundidade` (5 m) e
  `formas_cotagem_profundidade_pontas` (8 m), lidos pelo «Cotar automaticamente». Os demais parâmetros de desenho
  (afastamentos em mm de papel, trecho miúdo) seguem como constantes do módulo.
