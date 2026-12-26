## 25/12/2026 — MET.22f: chapas, parafusos, chumbadores e nomes dos nós no 3D da tela

- Botão novo na barra das vistas 3D, só em edifício com peças de aço, com duas opções: «Chapas, parafusos e chumbadores» e «Nomes dos nós».
  Vale para todas as vistas 3D do edifício e começa desligado.
- As peças são as mesmas das perspectivas das pranchas (`metalica_cena`): perfis cortados com a folga, chapas, parafusos, chumbadores, porcas,
  arruelas e grout. Cada uma pertence ao elemento dela: escolher, ocultar ou isolar a viga vale para as chapas e os parafusos dela. As chapas e
  os parafusos têm a cor do layer deles. O «Renderizar» usa as mesmas peças.
- O pilar de vários pavimentos e a viga com macro de ligação continuam com o perfil do modelo. O bloco nominal das bases não vai
  ao 3D: a fundação é a do modelo. O que já está lançado (chapas, parafusos, conjuntos e macros de ligação) não se repete.
- Nomes: «DET. 01» em cada nó e «Base 01» em cada base, os das pranchas. De perto ficam só os nós próximos.
- A conta sai noutra linha, sem travar a tela, 0,6 s depois da última edição; até ela chegar, o elemento editado aparece como no modelo. A
  montagem serve também às vistas da prancha.
- Medidas na nuvem, sem placa de vídeo. Galpão: ligar 0,7 s. Edifício com 4.718 parafusos e 453 nós e bases: ligar 17 s; quadro da vista
  inteira 117 ms (61 ms sem as peças), porque os parafusos menores que um ponto da tela não se desenham (eram 260 ms).
- `vista_de_solidos.normal`: a mesma conta, bit a bit, em um terço do tempo.
- Testes: `tests/test_pecas_exatas_3d_met22f.py` (13), com o comprimento da viga cortada e a superfície dos parafusos feitos à mão, vigas e base
  com macro de ligação e dois edifícios abertos. Revisão independente: cinco defeitos achados e corrigidos (viga contínua com macro, base com
  macro, vista escondida, fila do recorte e dois edifícios).
- Capturas: `docs/capturas/met22f-*.png`, por `tools/bench/capturar_met22f.py`.
- Pendências: medir a fluidez no notebook; o nome nas terças espera o suporte da terça no 3D e na prancha (outra frente).
