## 19/12/2026 — IU.F135: zoom pela imagem guardada com a roda girando (protótipo, aguarda ok visual)

Frente do modelador (60 FPS no zoom). Depois do IU.F134 a planta toda do LAZER da OBRA-7 ainda pinta em ~23–27 ms:
traço dos textos, cubetas, grade, detalhes e figuras, quase tudo no C++ do Qt. Pixels iguais não chegam a 16,7 ms por
esse caminho sem a placa de vídeo (desligada).

**O que mudou:** `ImagemGuardada.wheelEvent` marca a roda girando; enquanto ela gira, o quadro é a imagem guardada
levada ao zoom novo (`x' = dx' + (x − dx)·s`, interpolação bilinear; o fundo onde ela não cobre) e a camada por cima;
140 ms depois do último dente, a imagem é descartada e a cena repintada inteira. Só com a imagem válida na tela toda,
sem giro nem espelho novo. Desligado por padrão: `ESTRUCTO_ZOOM_PELA_IMAGEM=1` liga; `ESTRUCTO_ZOOM_IMAGEM_SUAVE=0`
usa pixels repetidos (~1 ms mais rápido). Série nova no `medir_modelador.py`: «roda girando (1 dente, planta toda)»,
evento de roda de verdade no viewport.

**Testes:** `tests/test_zoom_pela_imagem_f135.py`: com a roda girando a cena não é repintada e o quadro fica no lugar
(diferença média para a planta pintada do zero bem menor que a do mesmo quadro deslocado 6 px), aproximando e
afastando; parada a roda, tela igual à pintada do zero (regra do M1a); desligado, nenhum quadro pela imagem.

**Medidas:** LAZER 24,7 ms → 3,9 (pixels repetidos) / 3,3–6,8 (interpolada) por dente; TÉRREO 3,3–4,1 ms. A repintura
nítida no fim custa um quadro como antes (~25 ms), uma vez.

**Pendências:** ok visual do Eng. Rodrigo (captura `F135-roda-girando-e-parada.png`). Aprovado: ligar por padrão.

AGUARDA VALIDAÇÃO: o zoom da roda pode mostrar a imagem ampliada/reduzida enquanto gira (nítida 140 ms depois)?
