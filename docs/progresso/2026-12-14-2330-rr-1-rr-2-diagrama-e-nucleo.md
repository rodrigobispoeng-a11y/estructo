## 15/12/2026 — RR.1 e RR.2: Diagrama das lajes com a grelha do global; núcleo Rust no ambiente do atalho

Obra do Ronaldo (importada do TQS) no notebook: global > 45 min, «Diagrama» do detalhamento de lajes resolvendo a
grelha logo depois do global, «Gerar detalhamento» > 5 min. Achados (conferidos no notebook):

1. O editor de lajes (`estructo_ui/folha/edicao_laje.py`) sempre chamava `resolver_grelha`, sem olhar o global.
   RR.1: usa a grelha de `_grelhas_do_global` da janela principal (sessão, ou disco pelo GD.9, só com as assinaturas
   do modelo iguais às do fim do global); sem ela, resolve como antes. Teste `tests/test_rr1_diagrama_grelha_global.py`
   (falha sem a mudança).
2. O atalho atualizou o código entre o global (terminou 22h13, código das 20h14) e o detalhamento (app reaberto
   22h25 com a main nova): a impressão do código na chave da memória das grelhas (GD.9) mudou e tudo se resolve de
   novo. É a regra «na dúvida recalcula»; o global tem de rodar de novo depois de atualizar.
3. O ambiente do atalho (`%LOCALAPPDATA%\Estructo\venv`) não tinha o núcleo Rust (`nucleo.DISPONIVEL` False): os
   pilares do global na reserva em Python. RR.2: o workflow «núcleo Rust» publica, na main, a roda do Windows e a
   árvore git de `nucleo/` na versão «nucleo-windows»; o `iniciar.ps1` instala a roda quando a árvore muda e é a
   mesma do código (senão desinstala o núcleo antigo e avisa).
4. Os 4 runners do CI no notebook rodaram suítes de 20h40 a 22h13 (hora de Cuiabá), durante o global.

Pendências: RR.3 (perfil do global e do Gerar detalhamento na obra do Ronaldo, já com o núcleo).
