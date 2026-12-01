## 01/12/2026 — Detalhe BIM completo e janela 3D única

Pedidos do Eng. Rodrigo (01/12/2026): completar o estilo «Detalhe BIM» (chamadas e cotas presas ao modelo, envio à
prancha, estilo nas outras janelas 3D); «unifique as janelas 3D ... todas terão os mesmos controles de caixa de corte,
transparência, cota e medida, cores, botão de render, enviar para prancha»; e «ao clicar na tela automaticamente é
inserida a nuvem de revisão ... clicar na tela ativa o botão de seleção».

## O que mudou
- `estructo/colisao/anotacoes3d.py` (sem Qt): chamadas por posição («40 N3 ø6,3 c/15», espaçamento só quando uniforme),
  cotas das peças em cm, disposição das chamadas em colunas sem cruzar e cota na tela (traço a 45°, texto legível).
- `estructo_ui/vista3d/anotacoes_bim.py`: traçado em Romans por cima da vista, refeito a cada quadro.
- `estructo/desenho/detalhe3d_folha.py`: detalhe 3D na folha do detalhe 2D (ou, no modelo, na folha de perspectivas),
  imagem em escala verdadeira da projeção paralela, título de 4 mm e escala gráfica, num passo do desfazer.
- `estructo_ui/vista3d/estilo_bim.py`: sombra dos sólidos mostrados e captura 3× para a prancha (só o modelo, sem o
  cubo; anotações pintadas por cima).
- Janela 3D única: `JanelaArmaduras3D` passa a ser a `JanelaVista3D` no contexto «armaduras» (mesma barra do alto, com
  os painéis «Ferros» e «Avisos de colisão» no trilho; os do edifício, marcação, IFC e configurações saem). Botões novos
  na barra em todos os contextos: «Detalhe BIM» e «Enviar à prancha».
- Correção: a barra de marcação, criada escondida, ligava a Nuvem na vista; agora a janela abre na seleção.

## Testes
`test_anotacoes3d.py`, `test_detalhe3d_folha.py`, `test_janela_3d_unica.py`, acréscimos em
`test_armaduras_3d_estilo_bim.py` e `test_marcacoes_bim.py`; rodados com todos os testes das janelas 3D e da armadura 3D.

## Pendências
- Cotas pequenas (seção) somem quando o texto não cabe; no pé do pilar ainda sobram pedaços perto da fundação.
- Ok visual do Eng. Rodrigo (capturas em visualizador-3d/detalhe-bim/unificada/).
