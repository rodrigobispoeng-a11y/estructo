## 05/12/2026 — CD.5 título pelo grip na escala e CD.6 tag viva na vista 3D

- Thread «Completar o detalhe ampliado: grip do título e tag viva no 3D» (fila CD do HANDOFF).
- CD.5: `Figura.deslocamento_titulo` (o gravado, em 1:50) e `planta.figura_na_escala(f, N)`: a planta corrige a
  posição do título para N/50 do deslocamento; o grip grava o arrasto da vista 1:N convertido para 1:50
  (`deslocamento_gravado`), como a dimensão. Título e dimensão juntos em 1:25, 1:50 e 1:100. D-1102 (hipótese: o
  gravado antigo vale 1:50). A folha usa a mesma planta (VistaPlanta na escala da vista), então sai igual.
- CD.6: `Chamada3D.vinculo`; `tag_inteligente.vinculo_do_solido`, `tags_3d_vivas`, `e_detalhe_bim`; a janela 3D
  liga `modeloRecarregado` ao editor do Detalhe BIM (troca os textos), e reabrir um detalhe salvo mostra a descrição
  atual; o documento salvo leva o vínculo nos textos vetoriais e `atualizar_tags_vivas` troca também as tags do estado
  (`aplicacao["detalhe_bim"]`), numa linha, na mesma diferença (Ctrl+Z junto). A cópia na folha acompanha.
  Pendente: a linha de chamada dos textos vetoriais do detalhe salvo não muda de comprimento (só o texto); a tag de
  ferro do 3D dos ferros continua fixa (a janela dos ferros não tem o edifício).
- Testes: `tests/test_titulo_e_dimensao.py` (3 novos), `tests/test_tag_viva_3d_05_12.py` (3).
- Capturas: `capturas-cd5-cd6-05-12/` na pasta do projeto.
