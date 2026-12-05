## 05/12/2026 — G.10b6: reabrir o detalhe 3D da prancha para editar

- Pedido do Eng. Rodrigo (05/12/2026, thread «Reabrir detalhe 3D salvo»): o detalhe 3D gerado na janela 3D e
  enviado à folha não reabria para edição.
- O «Enviar à prancha» passa a guardar no documento o estado da janela (`aplicacao["estado_bim"]`: escala, texto,
  fundo, sombra, câmera, tags, cotas, título, subtítulo, descrição, contexto, detalhe 2D de origem nos ferros e,
  na janela, corte/visibilidade no modelo ou cor e peças opacas nos ferros). Fica fora da lista dos Detalhes BIM
  salvos (essa continua só com os do «Salvar no modelo»).
- Reabrir: duplo clique na folha ou botão direito «Editar detalhe 3D» (no lugar de «Abrir no editor»); nos Detalhes
  típicos, «Editar…» no item da categoria «Detalhes BIM (do modelo)». Abre a janela 3D única do contexto (modelo,
  compatibilização ou, nos ferros, o editor do detalhe 2D de origem e nele a janela de ferros) com o painel Detalhe
  BIM aberto e a vista travada.
- Reenviar: o botão vira «Atualizar na prancha» e refaz O MESMO documento (mesmo id e ponto de inserção; a vista
  acompanha a escala e o nome padrão), num passo do desfazer. Cópia de um Detalhe BIM salvo: refaz o salvo e todas
  as cópias dele nas folhas, também num passo (`detalhe3d_folha.salvar_no_modelo`).
- Domínio sem Qt: `detalhe3d_folha.estado_para_reabrir`, `e_reabrivel`, `atualizar_na_prancha`.
- Os detalhes 3D enviados antes desta versão não têm o estado guardado e continuam sem reabrir.
- Testes: `tests/test_reabrir_detalhe_3d.py` (6) e 3 casos novos em `tests/test_detalhe3d_folha.py`.
- Capturas: `docs/capturas/g-10b6-*.png`. Pendente: ok visual do Eng. Rodrigo.
- (11h45, pedido do Eng. Rodrigo: «Sim, faça grips de ajuste») Grips nas anotações do Detalhe BIM, com a vista
  travada: clique no texto escolhe a tag (grips na ponta e no texto; a ponta pousa na face sob o cursor); clique na
  linha escolhe a cota (grips nos dois pontos medidos e no meio da linha, que muda o afastamento). Esc solta,
  Delete apaga a escolhida, Ctrl+Z desfaz inserir, apagar e arrastar (atalhos só ligados com a vista travada).
  Testes `tests/test_grips_detalhe_bim.py`; captura `docs/capturas/g-10b6-4-grips.png`.
