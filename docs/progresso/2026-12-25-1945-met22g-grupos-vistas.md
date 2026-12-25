## 25/12/2026 — MET.22g e MET.22e Grupos, vistas da prancha e o que detalhar na estrutura metálica

Pedidos do Eng. Rodrigo (25/12/2026): grupos com nome para ocultar, bloquear e reexibir; vistas de peças, eixo, região ou nó com caixa de
largura, altura e profundidade; escolher no «Gerar detalhamento» o que vai para a folha, e a folha de cada conjunto de peças.

- Grupos: comando «Grupos» e submenu do botão direito, em qualquer edifício. São os `grupos_3d` do organizador, agora com `bloqueado`. O olho e
  o cadeado valem na planta, no 3D e nas vistas de trabalho, e a barra de estado conta os grupos ocultos ou bloqueados. Mudança por comando de
  domínio, com desfazer. O grupo por regra continua só do 3D.
- Vistas da prancha (`modelo/vistas_desenho.py`, `aplicacoes/metalica_criadas.py`): elevação, corte, planta, 3D e ligação. A caixa e a câmera se
  arrastam na planta; a peça que sai da caixa aparece cortada no limite. A vista guarda a definição, não o desenho: refaz-se do modelo.
  Ligação: conjunto padrão por tipo de nó (base: superior, lateral e perspectiva; as outras: superior, frontal e perspectiva).
- «Gerar detalhamento»: árvore com vistas criadas, montagem, ligações, conjuntos, chapas e listas. Tudo marcado sai como antes. «Detalhar a
  seleção» marca o conjunto das peças escolhidas; a chapa lançada marca só o desenho dela.
- Folha por conjunto de peças (`desenho/folhas_metalicas.py`): uma por folha em A4, A3 ou A2, ou várias em A2 ou A1; gravado nos critérios de
  pranchas (`arranjo_metalicas`). O que não cabe muda de escala e, por fim, de formato. No A4 e no A3 da estrutura metálica o carimbo é uma
  faixa no pé. As pranchas de concreto armado e protendido não mudam.
- Montar a estrutura não abre mais os documentos do edifício só para saber os nomes: 8,7 para 2,5 s no edifício do IFC (441 ligações).

**Nomes dos nós:** juntado com a MET.28: a lista de ligações e as vistas criadas (elevação, corte e planta) usam «DET. 01». O quadro de nós é um item
da lista. Telas e folhas aprovadas pelo Eng. Rodrigo em 25/12/2026.

Revisão independente: 9 defeitos corrigidos, cada um com teste. Os que mudam o uso: os grupos do organizador do 3D entram no mesmo Ctrl+Z do
modelo; grupo usado por vista não se apaga; «Atualizar folhas» guarda a vista desmarcada e acompanha a renomeada; refazer folhas se desfaz por
inteiro; trocar um critério do detalhe refaz a lista.
