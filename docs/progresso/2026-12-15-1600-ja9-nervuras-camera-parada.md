## 15/12/2026 — JA.9: nervuras só com a câmera parada

Decisão do Eng. Rodrigo (cartão, 15/12/2026): «Nervuras só com a câmera parada». Sem a placa de vídeo, o que pesava
ao girar de perto era desenhar a camada das nervuras (até 1,5 milhão de triângulos) a cada quadro.

- `RendererVTK.pausar_nervuras`: em pausa a camada sai de vista e `atualizar_nervuras` não a refaz; ao sair da pausa
  ela volta e se refaz para a câmera nova.
- `Vista3D._camera_andando` (início do arrasto do VTK, roda do mouse, andar/voar e giro contínuo) pausa e arma o
  relógio de 120 ms; `_camera_parou` tira a pausa e desenha. Parado, o quadro é o de antes.
- A camada é montada na ordem das barras e trechos (não da distância): os mesmos trechos em outra ordem não a refazem.

Medida (`tools/bench/medir_armaduras3d.py`, OBRA-3, viga V901, nuvem): girar de perto 713 → 123 ms por quadro
(08/12, antes das nervuras: 148 ms). Teste: `test_nervuras_pausa_ja9.py`.
