## 11/12/2026 — IU.F55 abrir o 3D noutra linha (MS.4d)

- Continuação da MS.4 (modelador sem travar); pedido do coordenador (22h21 UTC): incluir as sobras do 3D ao carregar
  (CDT das lajes, subtrair, sólidos do edifício, emendas). Medido na janela (OBRA-7, abrir o modelador com o 3D):
  `Cena3D.carregar` 4,7 s (sólidos 1,5 s, recorte 3,1 s, quase todo no recorte 3D da escada) e as malhas dos lotes
  2,4 s, tudo na linha da tela.
- `Cena3D.carregar` com `recorte_em_segundo_plano`: guarda a montagem (`_montar_cena`: sólidos + recorte, a mesma
  conta de antes) e ela começa em `iniciar_recorte`, depois que a tela termina o que está fazendo; `concluir_recorte`
  põe os prismas e aplica, na ordem, as diferenças que chegaram enquanto isso (`aplicar` só as guarda). Quem lê
  `exibidos` espera. A leitura do edifício noutra linha enquanto o usuário edita: o que mudou chega na diferença e é
  refeito depois; se a leitura falhar no meio, a montagem é refeita na linha da tela.
- `RendererVTK`: o lote novo (sem ator) também monta a malha noutra linha; com mais de 4 malhas a caminho a vista
  olha de 0,1 em 0,1 s (um quadro por vez, não um por lote).
- `Vista3D`: o enquadramento pedido no `carregar` (e a vista padrão da Elevação) é feito quando a cena chega, com o
  `modeloRecarregado` (organizador, tags vivas). A miniatura do Início (`tela_inicial`) espera a vista aberta ficar
  pronta em vez de esperar por ela (pegar a cena pendente segurava a tela 2,5 s e montava as malhas na hora).
- Teste novo: montar a cena noutra linha com duas edições antes de ela chegar dá os mesmos prismas exibidos e a mesma
  ordem dos elementos que carregar do zero.
- Janela (xvfb): ao abrir, o 3D ocupa ~0,5 s da tela em pedaços (colher 0,3 s, montar atores 0,5 s no total); o que
  ainda para a tela ao abrir é a planta (2,3 s), o estado do projeto (1,1 s) e a validação (0,5 s), da fila MS.7.
