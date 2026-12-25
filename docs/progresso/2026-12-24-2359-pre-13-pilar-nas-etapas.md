## 24/12/2026 — PRE.13: o pilar pré-moldado nas etapas

- **Armadura única:** mínima de 1,0 % da seção na peça, em critério, além da mínima de cada lance.
- **Estribos:** no máximo 15 cm na peça, 5 cm abaixo de cada consolo e 10 cm dentro do cálice, em critérios. Na faixa curta, o texto da prancha sai deitado, sem sobrepor.
- **Montagem:** o pilar sozinho, em balanço no cálice, com as vigas de um lado só ou de dois lados vizinhos, desaprumo H/400 e 2ª ordem. Quando não passa, o programa avisa para
  escorar.
- **Cálculo do lance:** a excentricidade mínima do pilar pré-moldado chega a H/400, e o memorial mostra a expressão usada.
- **Memorial:** a seção «Peça pré-moldada: armadura única», com saque, levantamento e montagem.
- **Aviso PRE-15:** só para o consolo na lateral da viga. O do pilar já entra no cálculo desde a PRE.6b.
- **Testes:** `tests/test_pilar_etapas_pre13.py`, com a coluna em balanço da resistência dos materiais, o exemplo de pilar do TQS, as faixas de duas peças de uma obra detalhada
  nele e contas à mão.
- **Capturas:** `pre-13-pilar.png` e `pre-13-memorial.png`, em `docs/capturas/` (`tools/bench/capturar_pre13.py`).
- **Dúvidas:** D-2971; próxima D-2972.
- **Revisão:** reprovada na 1ª rodada: a reação da viga em balanço e da apoiada no topo do pilar saía errada, e a da viga sobre outra viga se perdia. Refeita pelo equilíbrio
  de cada peça (`modelo/reacoes_montagem.py`), com testes à mão.
  Na 2ª, faltava no pilar o momento da viga apoiada fora do eixo de outra. Corrigido, com teste de equilíbrio de momentos.
- **Pendências:** PRE.13b (espera da capa na fôrma, cintamento do topo e armadura da face × tirante do consolo); vento e laje na montagem com a PRE.10.
