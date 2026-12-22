## 13/12/2026 — Consistência da planta numa janela flutuante, como no TQS V26

Pedido do Eng. Rodrigo (13/12/2026): a consistência abria os painéis de baixo, invasivos e difíceis de fechar. Muda a
tela: aguarda o ok visual.

### O que mudou

- `estructo_ui/janelas/janela_consistencia.py`: janela pequena, não modal, por cima da principal (como a do Modelador
  do TQS V26), com a lista das ocorrências (erros primeiro), «<<» e «>>» (andam pela lista e levam a planta a cada
  ocorrência, com a linha elástica de 23/11/2026) e «Sair» (ou Esc). Sem ocorrências: «Não há erros de consistência».
- `janela_principal.consistencia_da_planta` abre essa janela no lugar dos painéis de baixo (o Processar bloqueado
  também, porque passa por ela). Os painéis continuam onde estavam para quem os abre.
- Barra de estado: o botão de ocorrências virou só o «!» com «erros | avisos» (vermelho com erro, âmbar só com aviso);
  o clique abre ou fecha a janela.

### Conferência

- `tests/test_area_trabalho.py` (indicador, abrir e fechar pelo «!», «<<», «>>», «Sair», janela não modal) e
  `tests/test_aba_modelo.py` (Processar bloqueado abre a janela); 412 testes de 47 arquivos de consistência e
  processamento passam.
