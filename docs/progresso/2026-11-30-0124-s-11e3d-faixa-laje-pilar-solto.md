## 30/11/2026 — S.11e3d (pilar sem viga preso no plano pela laje)

Item: S.11e3d do ROADMAP (frente ESTABILIDADE GLOBAL).

O que mudou:
- Causa da linha interna de pilares mais rígida que no TQS (R2 da ponte): no 1º piso de laje lisa os pilares internos
  não tinham barra nenhuma no pórtico e ficavam soltos no plano. O pórtico do TQS liga esses pilares por barras
  fictícias de laje rígidas no plano.
- `portico._Gerador.faixas_de_laje`: o pilar sem viga no piso, dentro da laje, ganha até duas faixas da laje até os
  pilares já presos da mesma planta (o mais perto e o mais perto a mais de 45° dele), com o caminho sobre a laje; seção
  do painel no plano (A = L·h, Iz = h·L³/12, Iy = J = 0). Aviso `S11-FAIXA-LAJE`. Desligado com o diafragma por nó
  mestre.
- Critério novo `portico_faixa_laje_pilar_solto` (padrão 1, como o TQS), categorias Análise, Pilares e Lajes.
- R2: diferença na base dos pilares internos cai de +33 % a +93 % para cerca de +10 % no cortante e 0 a 5 % no
  momento; os deslocamentos do 1º piso ficam iguais entre os pilares, como no TQS (números na pasta privada).
- Achado no caminho: os pilares do edifício do TQS da R2 estavam numa classe de concreto menor que a do modelo
  (D-1051, respondida pela ponte): com a cópia em C30 o γz do TQS fica a menos de 0,5 % do Estructo.
- MZ na base: o TQS divide a torção dos pilares (D-1052); fica como S.11e3e, aguarda o Eng. Rodrigo.

Testes: `tests/test_portico_faixa_laje_s11e3d.py` (escolha das faixas, seção, abertura no caminho, critério e mestre
desligam; dois pilares iguais dividem a força F/2, cálculo à mão). `test_criterios_por_elemento` com o critério novo
(Pilares 59). Os 81 arquivos de teste do pórtico e do global passam.

Pendências: D-1050 (regra exata do TQS, só um caso visto), D-1051 respondida, D-1052 (cartão ao Eng. Rodrigo).
