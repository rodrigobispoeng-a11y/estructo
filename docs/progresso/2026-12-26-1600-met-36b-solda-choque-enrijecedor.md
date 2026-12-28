## 26/12/2026 — MET.36b: solda, choques e enrijecedor sem sair do 3D

- Solda: a ligação aberta mostra os cordões, que são os da verificação. O clique num deles, ou no perfil em cima dele com a ligação fechada, abre «Perna − 5 +»; o valor
  também se digita, e vazio volta à automática. O rótulo diz quantas outras soldas mudam junto (D-3843) e avisa a perna abaixo da mínima. Vale para a solda feita à mão.
- Choques: o motor da conferência do modelo (AS.1) roda só com o que está em volta da ligação e pinta em vermelho a parte em comum e a chapa que bate, com o nome da outra
  peça. Aparece com a ligação aberta, na prévia e enquanto a alça anda; roda depois do desenho, para a alça não esperar por ele.
- Enrijecedor: com «Enrijecedores», no 3D, a chapa acompanha o cursor com a distância às duas pontas e prende nas mesas e na alma das peças que chegam e no meio do vão. Clique e
  Enter criam. «Enrijecedor aqui», no botão direito, cria direto. Ctrl e a janela de seleção continuam a pegar várias peças.
- Limites: o clique que abre a solda com a ligação fechada vale no 3D; no plano, abre-se antes a ligação pela chapa. A viga inclinada que chega não prende o cursor do
  enrijecedor, que ali anda na medida redonda. A solda que toca só pela quina (mesa inclinada da mísula) aparece na borda da chapa.
- Tempos medidos no galpão e no pórtico de teste: choques 23 a 42 ms; cordões 10 a 29 ms, e 89 ms no joelho.
- Largar o arraste com Esc agora volta também o painel, que ficava com o último valor puxado.

Testes: `tests/test_solda_choque_enrijecedor_met36b.py`. Capturas e GIF: `tools/bench/capturar_met36b.py`.

AGUARDA VALIDAÇÃO: ok visual das três ferramentas no 3D.

VALIDADO por Eng. Rodrigo em 26/12/2026.
