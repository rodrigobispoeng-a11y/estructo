## 03/12/2026 — «Recuperar trabalho» sempre em primeiro plano

- Pedido do Eng. Rodrigo: depois de uma queda, a janela «Recuperar trabalho» abria atrás da tela de carregamento e
  passava despercebida.
- Causa: a tela de carregamento fica sempre por cima (`WindowStaysOnTopHint`) e o `finish` só a fecha quando a janela
  principal aparece; a janela de recuperação (modal, agendada logo depois) abria nesse meio tempo, por baixo dela.
- Correção: `fechar_telas_de_carregamento()` e `trazer_para_frente()` em `estructo_ui/splash.py`. A «Recuperar
  trabalho» fecha a tela de carregamento antes de abrir e, ao aparecer, sobe e pega o foco. A licença da primeira
  abertura tinha a mesma causa e recebeu o mesmo tratamento.
- Teste: `tests/test_splash.py` (a tela de carregamento some quando a janela aparece). Captura:
  `docs/capturas/recuperacao-na-frente.png` (app aberto depois de derrubado à força).
- Pendências: nenhuma.
