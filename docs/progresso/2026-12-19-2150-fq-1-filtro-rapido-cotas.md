## 19/12/2026 — FQ.1 filtro rápido de cotas e textos e menu do filtro que não fecha

Pedidos do Eng. Rodrigo (20/12/2026 01h46 e 01h47 UTC):

- Botão «Só cotas e textos» no grupo Elementos da aba Modelo (`editar.filtro_cotas`, ícone `filtro_cotas.svg`), ao lado de
  «Só pilares» … «Só cargas»: um clique deixa a seleção pegar só cotas e textos; outro clique volta a todos os tipos.
  Como todo comando, aceita atalho de teclado em Configurações › Atalhos.
- Menu «Filtro de seleção» (`MenuQueFicaAberto`, em `janela_principal_util.py`): marcar e desmarcar um tipo não fecha mais
  o menu, pelo mouse e pelo teclado (Espaço/Enter); «Todos» virou «Marcar todos» e ganhou «Desmarcar todos», que também
  deixam o menu aberto. As escolhas únicas («Só vigas» etc.) fecham o menu como antes. Esc ou clique fora fecham.
- Testes: `tests/test_filtro_selecao_rapido.py` (novo) e o laço de `test_botoes_de_filtro_rapido_ligam_e_desligam`.
- Pendências: nenhuma. Muda tela: PR em rascunho até o ok visual.
