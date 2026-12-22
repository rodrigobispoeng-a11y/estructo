## 11/12/2026 — IU.F42 Miniatura 3D dos Recentes fora da linha da interface

- Pedido do Eng. Rodrigo: tudo quase instantâneo em obras grandes. Depois de salvar uma mudança na OBRA-7, a miniatura
  3D dos Recentes parava a tela 0,5–0,7 s (nuvem, xvfb): montagem dos lotes em Python, `Render`,
  `ResetCameraClippingRange` (silhuetas dos pilares circulares e estacas) e o `Render` de novo do filtro de imagem,
  tudo na linha da interface.
- `miniaturas_modelo.preparar_3d`: na linha da interface, monta a cena como antes (`carregar_como` da vista 3D aberta
  ou `carregar`, modo do edifício) e troca o edifício da cena por um retrato dos pavimentos (id e cota); devolve o
  desenho, que roda em qualquer linha sem ler o modelo. No desenho, as malhas ficam prontas por `Update` dos
  algoritmos de cada ator e o quadro sai no `Update` do `vtkWindowToImageFilter` (o VTK solta o GIL nos `Update`; o
  `Render` direto não solta). `imagem_3d` continua igual por fora (prepara e desenha).
- Janela: `_desenho_3d` (`threading`, linha «miniatura-3d»); a linha da interface olha a cada 30 ms; as plantas da fila
  seguem enquanto o 3D é desenhado; o desenho de um projeto trocado no meio é descartado; `closeEvent` espera a linha.
  Coleta de lixo só na linha da interface (`coleta_lixo.instalar`), como a cópia de recuperação da IU.F35.
- Medido na janela (OBRA-7, xvfb, main → ramo): miniatura na linha da interface 0,72/0,69/0,50 → 0,04/0,04/0,05 s
  a cada Ctrl+S com mudança; com o desenho noutra linha, a maior parada da interface foi 39 ms. Sobra depois de salvar
  o redesenho da própria vista 3D do Início (0,3 s com OpenGL por software, o mesmo da main). Imagem idêntica pixel a
  pixel à da main (claro, escuro, com e sem a vista aberta); arquivo `.estr` igual byte a byte (não muda).
- Conversão em texto: no Ctrl+S ela já roda em `em_segundo_plano` (nenhuma parada > 0,12 s medida). Quem ainda para a
  tela é o salvamento automático (silencioso, na linha da interface): 0,85 s na OBRA-7, ~0,45 s de `_linhas` e
  ~0,35 s de gravar o SQLite. Gravar noutra linha é seguro (as linhas já são o retrato); a conversão noutra linha
  precisa de um retrato consistente do modelo (o usuário pode editar no meio): próxima fatia na fila do HANDOFF.
- Testes (`tests/test_miniatura_3d_segundo_plano_iu_f38.py`): oráculo = a imagem de `imagem_3d` feita toda na linha
  da interface, pixel a pixel, contra o desenho noutra linha; o desenho não lê o modelo editado no meio; Ctrl+S com
  mudança desenha na linha «miniatura-3d» e guarda a nova; projeto trocado descarta; fechar espera.
  `test_planta_empresta_as_figuras...` espera as miniaturas da abertura antes de contar as figuras (oráculo igual).
