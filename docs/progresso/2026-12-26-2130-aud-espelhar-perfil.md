## 26/12/2026 — AUD: espelhar barra de aço em U e cantoneira (D-4241)

Achado na leitura linha a linha de `modelo/barras_metalicas.py`: o U, o Ue e a cantoneira espelhados saíam virados para o lado contrário, a
dupla cantoneira vertical também, e o recorte da ligação ia para a outra mesa. O vínculo personalizado do nó passa a acompanhar o giro de um
quarto de volta.

Conferir o lançamento: edifício metálico espelhado, ou com peças espelhadas, em que haja U, Ue ou cantoneira; nó com vínculo personalizado
em edifício girado de 90°.

Testes: o contorno de seis formas de perfil, deitadas e de prumo, contra o reflexo ponto a ponto; o recorte e o desvio da ligação, movendo e
copiando; a ligação do U espelhada e refeita com as mesmas medidas; no grupo de perfis, a rótula troca de ponta só na barra espelhada. A macro de terças
espelhada, movendo e copiando, e refeita depois: o eixo e as pontas de cada terça ficam no reflexo.
