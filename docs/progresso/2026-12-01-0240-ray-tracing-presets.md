## 01/12/2026 — Ray tracing: presets de estilo e botão «Renderizar»

Pedidos do Eng. Rodrigo (30/11/2026, noite): concreto PBR, fundo branco e mais nitidez; depois um preset por imagem de
referência: interno de estúdio branco, externo de fundo escuro (TRADE CENTER), externo de fundo branco (Enscape) e
externo de fundo preto (maquete cinza), «tire capturas e compare lado a lado ... de diversos ângulos ... até chegar no
objetivo».

## O que mudou
- `estructo/render/raytracing.py` (sem Qt): `Preset` (luz, fundo, materiais, exposição, chão) e `PRESETS`:
  `externo_sol` (céu físico), `interno_branco` (céu encoberto, piso polido), `externo_escuro`, `externo_branco` e
  `externo_preto` (sol direcional preso à câmera + céu uniforme frio, sem chão). Luz presa à câmera: o edifício fica
  com a mesma aparência de qualquer ângulo. Fundo composto pela cobertura (alfa, «over» de Porter e Duff), exposição
  fixa ou pelo 90º percentil, superamostragem (k× a resolução, Lanczos e máscara de nitidez). Material translúcido
  (`mask` do Mitsuba) para o concreto dos Ferros em 3D.
- `estructo_ui/vista3d/renderizar.py`: janela «Renderizar» (preset, tamanho, qualidade, render em QThread com
  andamento e Cancelar, Salvar PNG). Botão com ícone novo `renderizar` na barra da janela 3D e «Renderizar…» no painel
  Visualização dos Ferros em 3D (barras com a cor da vista, concreto com a opacidade da vista).
- Valores de luz e exposição de cada preset: hipótese de aparência, calibrada na comparação com as referências em 4
  ângulos (as referências ficam fora do repositório, em /mnt/project-files/estructo/visualizador-3d/).
- O teste do render pequeno compara o chão ao sol e na sombra na imagem linear (`hdr=True`), mesmo oráculo (1,5×):
  a exposição do preset satura o chão ao sol na imagem de 8 bits.

## Segunda rodada (01/12, pedidos do Eng. Rodrigo)
- Externo escuro: luz principal de área (sombra macia) e três luzes extras presas à câmera (preenchimento frio,
  contraluz e rebatimento quente), como em estúdio.
- Externo branco: aresta em traço de croqui (silhueta, quina pela normal e degrau de profundidade num passe AOV do
  Mitsuba), sombra macia, luz de fim de tarde (dourada), sombra azulada (céu frio) e halo (brilho acima de 0,70
  desfocado e somado em «screen»).
- Interno branco: concreto rugoso e fosco, com mapa de relevo que imita concreto novo sem polimento (força do relevo
  regulável; normal escalada em xy e renormalizada).
- Janela «Renderizar»: menu «Configurações» que mostra o painel avançado «Luz e efeitos» (Ctrl+L), cada ajuste com controle deslizante e campo (intensidade, azimute e elevação do sol, suavidade da sombra, luz
  dourada, azul da sombra, relevo do concreto, halo, contorno, exposição) e botão «Valores do preset».
- Botão «Enviar para a folha de perspectivas»: põe o render (JPEG) na última folha «Perspectivas» aberta da emissão
  (folha 001), num espaço livre, por comando de domínio com desfazer (`perspectivas_folha.enviar_render`).

## Testes
`tests/test_raytracing.py` (fundos à mão, composição, luz presa à câmera, todos os presets) e
`tests/test_render_na_folha.py` (tamanho, recusa sem folha, imagem no DXF, desfazer),
`tests/test_renderizar_tela.py` (botões, ajustes, envio à folha pela janela principal, câmera da vista, render até o PNG, cancelar, Ferros em 3D); rodados com
`test_armaduras_3d_estilo_bim.py` e `test_navegacao_tela.py`.

## Pendências
- Ok visual do Eng. Rodrigo nos presets; sem removedor de ruído (o OptiX só existe em placa NVIDIA): «Rascunho» tem
  ruído nos vãos.
