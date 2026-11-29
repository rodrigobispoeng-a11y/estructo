## 29/11/2026 — Prévia da planta do pavimento como a do modelador

Pedido do Eng. Rodrigo (29/11/2026, 10h03 Cuiabá): «a prévia da planta do pavimento na janela principal deve aparecer
como prévia do modelador e não como imagem estática».

O que mudou:
- `VistaPrincipal.definir_planta` (estructo_ui/navegador.py): o pavimento escolhido na árvore mostra a `VistaPlanta`
  do modelador, enquadrada, no lugar da imagem guardada (que só existia depois de abrir o pavimento uma vez).
- Só olha (`_FiltroPreviaPlanta`): roda e botão do meio fazem o zoom e o arrasto do modelador, o botão esquerdo também
  arrasta, dois cliques abrem o modelador, dois cliques com o meio enquadram; sem seleção, menu ou teclas de comando.
- Aproximar, Afastar e Enquadrar da barra da vista passam a valer na planta. A planta acompanha as alterações do modelo
  (`aplicar_diferenca`, `recarregar_modelo`) e o fundo escuro.

Teste: `tests/test_previa_planta_viva.py`.

Ajuste do mesmo dia (Eng. Rodrigo, 11h57 Cuiabá): «mostre a prévia com o estilo de visualização de fôrmas, mas com o
fundo preto» e «ao clicar, entra no modo de verificação».
- A prévia usa o modelo de vista «Fôrmas» do projeto (ou o inicial) e fundo preto fixo (`VistaPlanta.fundo_fixo`),
  em qualquer tema.
- Um clique sem arrastar troca para o modelo «Verificação» (lajes com as cargas); outro clique volta às Fôrmas. O
  clique espera o intervalo de dois cliques, que continuam abrindo o modelador. Etiqueta no canto mostra o estilo.
  Leitura adotada: «modo de verificação» = modelo de vista Verificação, aplicado na própria prévia.
- Capturas: `docs/capturas/IU.10b-formas-preto.png`, `docs/capturas/IU.10b-verificacao.png`.
