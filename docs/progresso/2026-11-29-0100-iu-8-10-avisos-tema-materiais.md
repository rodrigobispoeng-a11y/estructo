## 29/11/2026 — IU.8 a IU.10 Avisos sem código, troca de tema ao vivo e materiais do edifício-modelo

Thread «Polir interface: avisos, tema e materiais». Itens propostos no HANDOFF (seção «Interface e usabilidade») ao
fechar o #701; seguem em sequência pela regra 11 do projeto.

O que mudou:
- IU.8: `estructo_ui/textos_tela.sem_codigos` tira os códigos de dúvida das mensagens do domínio na hora de mostrar
  («(D-450)», «; D-441)», «— D-31», «(D-204, Q.5d3)», «Hipótese da D-383») e arruma parênteses e pontuação. Aplicado
  nos Dados do edifício (pendências e avisos, como o do aterro do muro), Durabilidade, Novo projeto, Ocorrências da
  janela principal, Central de avisos, Materiais (origem dos valores), Central de critérios (coluna de origem e ⓘ) e
  nas mensagens das janelas de sapata e viga alavanca. As mensagens do domínio e a memória de cálculo continuam com o
  código.
- IU.9: `estructo_ui.tema.qt.pintar(widget, lambda: f"...{CORES.x}...")` guarda a função da folha de estilo no widget;
  `aplicar_tema` (troca de tema e de tamanho do texto) refaz todas e repinta as telas abertas. 131 chamadas
  `setStyleSheet(f"...{CORES...}")` de 63 módulos passaram para `pintar` (conversão mecânica conferida: as que leem
  variável de laço ligam o valor no `lambda`). Se a tela troca a folha por conta própria depois, a troca de tema
  respeita a dela. `relatorio_compatibilizacao.COR_STATUS` virou `cor_status()`, lida na hora; a barra do
  visualizador de esforços virou `estilo_barra()`. Dica do Ver › Tema atualizada.
- IU.10: a biblioteca padrão de materiais (C25, C30, C35, C40, CA-50, CA-60) saiu da janela Materiais para o domínio
  (`estructo/modelo/biblioteca_materiais.py`), com `materiais_do_projeto(edificios)`, que soma um concreto para cada
  fck do edifício fora da biblioteca. `tools/exemplo_3d.projeto_exemplo` grava o modelo com eles.

Testes novos: `test_textos_entrada_sem_duvida_iu8.py` (casos escritos à mão a partir das mensagens reais e varredura
de todo texto do domínio), `test_troca_tema_iu9.py` (janela principal e cinco janelas de entrada abertas, troca nos
dois sentidos sem sobrar cor do tema anterior; sem o `repintar_widgets` o teste falha) e
`test_materiais_cadastrados_iu10.py`.

Pendências:
- Os arquivos `exemplos/*.estr` do repositório não foram regerados aqui (regra 8: o coordenador abre a regeração do
  edifício-modelo depois da mesclagem).
- Fica de fora do IU.9 o que não é folha de estilo: textos em HTML com cor (`<span style='color:...'>`) e fundos das
  janelas 3D avulsas, que voltam ao tema na próxima atualização da própria tela.
