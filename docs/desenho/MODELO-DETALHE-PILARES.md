# Detalhe de pilares no modelo do escritório (DET-PILARES)

Regras medidas no DXF modelo enviado pelo Eng. Rodrigo em 15/11/2026 (15h41 Cuiabá). O DXF fica só na pasta privada do
projeto (`privado/REF-PILARES`), nunca neste repositório. Gerador: `estructo/aplicacoes/pilar_detalhe.py`.
Todas as medidas em cm de papel. E = escala da elevação, S = escala da seção e dos croquis.

## Critérios (categoria Pilares)

| Critério | Opções | Padrão |
|---|---|---|
| `pilares_modelo_detalhamento` | Prumada inteira / Lance isolado | Prumada inteira |
| `pilares_posicao_estribo` | Abaixo da seção / Ao lado da seção | Abaixo da seção |
| `pilares_escala_secao` | 1:20, 1:25, 1:35, 1:50 | 1:25 |
| `pilares_escala_elevacao` | 1:25, 1:35, 1:50, 1:75 | 1:35 |

Lance isolado: um documento por lance, título «Pn Lance i». Prumada: um documento, título «Pn Lances 1 - k».
Seção retangular sempre com a maior dimensão na horizontal.

## Camadas e cores

FERRO 160 (barras em pé e croquis), FERROLONG 4 (estribo e grampos na seção), LINHACOTA 3 (barras cortadas, r = 0,05, e
símbolos), TEXTARM 50 (textos, cotas, contorno, faixa, setas), INDICACAO 1 (níveis, moldura, contorno tracejado da seção
de cima em ESTILO_TQS_0002), HACHURA 9 em SOLID, TITULOS 124. Diâmetro escrito «%%c».

## Textos

Fonte romans, altura 0,2; título 0,4. Na prumada: pé-direito 0,25, nomes dos níveis e escalas 0,3. Uma palavra por
TEXT; avanço h·(letras+1); largura h·(letras−0,2).

## Cotas

Linha de cota a 0,3 do objeto; chamadas de 0,2 a 0,48; a linha passa 0,18; tique de 0,15 a 45°; texto 0,06 acima.

## Croqui do estribo

Perna inclinada a 120°; se a projeção horizontal do trecho reto passa de 0,4, o ângulo é acos(−0,4/(H−r)) (110,925° no
P13). Ponta max(7 cm, 10φ)/S + r. Arcos de raio 2,5φ só no V e no canto de cima à esquerda. Em pé: espelho
(u, v) → (H−v, W−u). Medida do lado comprido 0,1 acima; a do lado curto girada, centrada 0,2 para fora da perna.

## Seção e legenda

Estribo na linha do cobrimento, ganchos sobrepostos no canto de cima à esquerda. Grampo com pernas de 5 cm/S; croqui
em pé 0,6 à direita da seção. Legenda: 1ª base 0,58 abaixo da seção, passo 0,35. Símbolos: ○ continua, ● termina no
lance, ⊖ nasce no lance (só com mais de uma posição no lance, ou no arranque).

## Elevação

Nível: linha de x_n a x_r, marca (0,8k; triângulo 0,3k × 0,2k), nome alinhado pela direita em x_n + 0,8k, base 0,26
(lance) ou 0,39 (prumada); k = 1 ou 1,5. Setas do pé-direito de meio ± 0,7k a ± 1,3k. Chamada da barra 0,3 à direita,
começando 0,9 acima do nível de baixo. Faixa com 0,18 além das pontas e círculos duplos; texto em duas linhas
centradas no meio − 0,08, a −0,06 («Nk nXNg») e +0,24 («q ø φ C/s»).

## Espaço e sobreposição

Pedido de 15/11/2026: «não deixar espaços vazios e otimizar o tamanho», «não pode haver sobreposições de textos e de
detalhes». O grupo da seção fica centrado no lance e sobe ou desce de 0,05 em 0,05 até não cruzar nome de nível nem
outro grupo; o título sobe de 0,1 em 0,1 até não cruzar nada; a moldura abraça tudo; o «nX» dos pilares iguais vai no
título com o lugar reservado. `pilar_detalhe.sobreposicoes` confere o documento (teste em todos os pilares do
edifício-modelo, nos dois modelos e nas duas posições do estribo).

A prumada que passa da altura útil da folha A1 se divide em trechos de lances consecutivos («Pn Lances 1 - 6»,
«Pn Lances 7 - 9»), cada um o maior que cabe, mantendo a escala (D-357, item 8).
