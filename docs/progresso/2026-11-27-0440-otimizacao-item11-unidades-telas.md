## 27/11/2026 04h40 — Revisão de otimização, item 11: força na unidade do projeto e formatador único

**O que mudou.** As telas que escreviam «kN» fixo passam a seguir a unidade do projeto (tf no perfil TQS, kN no SI),
pela decisão «tf na tela, kN interno»:

- visualizador do bloco: reações, envoltória, forças nas barras, quadro de comparação de métodos e os títulos das
  colunas;
- planta e 3D do bloco: rótulo da reação em cada estaca e força nas barras (captura
  `docs/capturas/otimizacao-item11-bloco-tf.png`);
- campo de tensões do bloco flexível: reações (3D e tabela), rótulo do corte (N, V, M, T, C) e o dimensionamento
  (M, V, Tm, VRd1, R, Rm);
- visualizador de interação do pilar: abre na unidade do projeto (antes, sempre tf).

`estructo.unidades` ganha `em_apresentacao` e `formatar_grandeza` (valor interno → texto na unidade da tela). Os
`_fmt` locais das duas telas de blocos passam a chamar `formatar_numero`: o milhar sai com ponto, não com espaço.

**Testes.** `tests/test_otimizacao_item11_unidades.py` (oráculo: 1 tf = 9,80665 kN; 330 kN → 33,7 tf). Os testes
antigos do visualizador de blocos, com oráculos em kN, rodam no perfil SI por uma fixture; nenhum valor esperado
mudou.

**Pendências.** Os outros formatadores locais (cerca de 80), as trocas manuais de ponto por vírgula e os
`QDoubleSpinBox` crus seguem a regra do diagnóstico: trocar no arquivo junto com outro trabalho nele, para não abrir
conflito com as frentes.
