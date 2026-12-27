## 25/12/2026 — MET.24g: ligação da dupla cantoneira verificada pelos elementos finitos

A janela «Perfil metálico por elementos finitos» não verificava as chapas que unem as duas cantoneiras no vão. Agora elas são verificadas com um parafuso ou soldadas, com as forças que passam
por elas na malha (linear e colapso) e, na barra comprimida, com a força mínima da barra torta de lado. Hipóteses na D-3440.

Na tela: grupo «Ligações das duas cantoneiras no vão» (tipo, diâmetro, classe, perna e eletrodo), cartão «Ligações do vão» e aba «Ligação» com a mais carregada. A ligação que não atende
reprova a barra. Os parafusos da terça já são verificados na calculadora (MET.9f), e o aviso dela agora diz isso.

Testes: `tests/test_aco_perfil_mef.py` (equilíbrio da cantoneira, V·Q/I, força mínima, parafuso e solda à mão) e `tests/test_perfil_elementos_finitos_janela.py`. Pendência: ok visual.
