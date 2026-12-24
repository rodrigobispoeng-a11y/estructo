# Digitalização das Figuras 20 a 25 da NBR 6123:2023 (D-2760)

Roteiro usado uma vez para gerar `estructo/normas/dados/xi-nbr6123-2023.json`: o fator dinâmico ξ do 1º modo (Figuras 20
a 24, uma por categoria de terreno, ζ = 1 % e 2 %) e o coeficiente C2 do 2º modo (Figura 25). As imagens das figuras não
vão para o repositório (direito autoral); tirar do PDF da norma com

    pdfimages -png -f 78 -l 83 NBR_6123.2023.pdf im

e rodar `python digitalizar.py <pasta das imagens> <saida.json> [pasta das conferências]` (15 s). Com a terceira pasta, o
roteiro grava cada figura ampliada com as curvas ajustadas por cima, para conferir a olho.

Como funciona: os eixos saem das linhas de grade (resíduo de até 1,4 pixel); as curvas cheias (ℓ1/h = 0) são seguidas
pixel a pixel; tracejadas e pontilhadas são separadas pelo comprimento da peça e ajustadas como fração da cheia da mesma
altura. Onde a curva some sob outra, valem as leituras a olho das tabelas `ESQUERDA` e `MEIO`. Saída: 57 abscissas
Vp/(f·L) de 0,01 a 0,15; por categoria, ζ (%), altura (25, 50, 100, 200 m), as três larguras.
