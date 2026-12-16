## 16/12/2026 — VE.7: valores dos diagramas fora da tela enquanto a câmera anda

Depois do VE.6, o que sobrava de conta em cada quadro do giro era o posicionador de rótulos do VTK
(`vtkLabelPlacementMapper`): recoloca e redesenha todos os valores a cada quadro, ~25–30 ms de CPU, independente da
placa. Como as nervuras do 3D (JA.9, aprovado), os rótulos de valores saem da tela quando a câmera começa a andar
(arrasto, roda, voo) e voltam `ESPERA_ROTULOS_MS` = 200 ms depois de ela parar (com o botão ainda apertado, esperam
soltar).

Medida (exemplo, nuvem, `tools/bench/medir_visualizador_esforcos.py`, o zoom do roteiro agora passa por
`_camera_andando` como a roda): girar, por quadro, Térreo 115 → 82 ms, Tipo 105 → 73 ms; zoom, por passo, Tipo
228 → 131 ms. Teste: `test_rotulos_saem_enquanto_a_camera_anda`.

AGUARDA VALIDAÇÃO: o Eng. Rodrigo aprovar os valores sumirem durante o giro (cartão de 16/12).
