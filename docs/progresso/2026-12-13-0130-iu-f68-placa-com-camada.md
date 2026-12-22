## 13/12/2026 — IU.F68: a placa de vídeo pinta a camada transitória da M1a

- Ramo empilhado no #1510 (M1a, que vem sobre o #1503) e no #1511 (M1c): os dois mexem na pintura da planta.
- `PintorPlaca.pintar` pinta `canvas.camada` por cima da cena guardada no mesmo quadro (depois do primeiro plano); nos
  caminhos em que o Qt pinta a cena (montando, mudança grande, placa com erro) a camada vai por cima num segundo
  pintor. `ImagemGuardada.paintEvent` passa direto para a placa quando ela está ligada.
- Antes da integração a camada aparecia por acaso: a imagem guardada copiava a tela da janela (sem o conteúdo do
  OpenGL) a cada quadro e só não ficava velha porque a placa pede o quadro inteiro. Numa plataforma em que a cópia
  saísse errada, a planta ficaria com pedaços da imagem velha.
- Teste `tests/test_placa_camada_m1c.py` (oráculo pixel a pixel, tolerância de 8 níveis como na M1a): fora da camada,
  igual ao quadro da placa sem a camada; dentro, a camada aparece; depois do gesto, igual a uma montagem nova da cena;
  mexer só na camada não relê nenhum item nem reenvia o buffer, e a imagem guardada não conta quadro. Os testes rodam
  num processo filho com X virtual (xvfb + Qt «xcb», OpenGL em software do Mesa): no «offscreen» o QOpenGLWidget não
  tem contexto. CI: xvfb e as bibliotecas do xcb entram na lista do apt.
- Medida na nuvem (edifício-modelo, Mesa em software, `privado/DESEMPENHO/m1c2/`): pintura por quadro com a placa
  igual antes e depois dentro do ruído (caixa de seleção P50 4,0 → 3,2 ms, Mover 9,7 → 4,5 ms); o ganho real é sobre
  a M1a e só se mede no notebook.
- Achado lateral: a caixa de seleção muda a fase do tracejado das cubetas também sem a placa (nenhum item muda de
  propriedade); o teste compara com uma montagem nova, não com o quadro de antes do gesto.

Pendências: rodada numa Intel UHD (ok do Eng. Rodrigo para mudar a configuração gráfica do Windows), medida da
integração no notebook, buffers por faixa, DPI por tela. Ligar por padrão depois disso, com cartão.
