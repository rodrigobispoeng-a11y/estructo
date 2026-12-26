## 06/12/2026 — AB.1 ribbon: ícones maiores em dois tons e colunas equilibradas

Pedido do Eng. Rodrigo (06/12/2026 00h53 Cuiabá, thread «APARÊNCIA E BOTÕES»): varredura de layout e botões para
uma aparência mais moderna. Levantamento e protótipo em `/mnt/project-files/estructo/aparencia-botoes/`.

- Ícones em dois tons (`estructo_ui.tema.qt.dois_tons`): formas fechadas no traço padrão ganham o preenchimento claro
  do token `icone_preenchimento` (claro #DCE6EF, escuro #3E5268); ícones de estado ficam como eram.
- Ribbon: ícones de 32 px (grandes) e 20 px (pequenos) pelos tokens `ESPACOS`; altura 130 → 140 px; padding lateral
  de 2 px nos botões para não alargar o ribbon.
- Colunas de botões pequenos repartidas por igual (4 → 2 + 2, 5 → 3 + 2), sem botão sozinho no alto da coluna.
- Botão ligado preenchido (cor de seleção), sem a moldura que parecia foco.
- Seta de lista: embaixo e centrada nos botões grandes; à direita, centrada, nos pequenos (antes «⌄» subscrito).
- Itens da pasta: a descrição igual ao título não se repete.
- Decisão do Rodrigo (cartão, 06/12 01h11 Cuiabá): comandos em construção continuam em cinza no ribbon.
- Capturas: `docs/capturas/AB1-ribbon-modelo.png`, `AB1-ribbon-outras.png`, `AB1-tela-inteira.png`.
- Pendências: AB.2 Central de critérios, AB.3 calculadoras com figura, AB.4 redesenho dos ícones, AB.5 listas e texto
  cortado. A versão «0.1.?» da barra é do clone raso (sem contagem de commits), não aparece no instalado.
