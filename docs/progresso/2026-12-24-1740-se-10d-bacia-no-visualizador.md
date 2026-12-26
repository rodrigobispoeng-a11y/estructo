## 24/12/2026 — SE.10d: bacia de recalques do edifício no visualizador de esforços

- O botão «Recalques» mostra a mesma bacia da janela da interação solo-estrutura: blocos, sapatas e radier juntos, com o efeito de uns nos outros (D-2863). A conta
  própria de 28/11 (D-725) saiu de `fundacoes/recalques.py`.
- Lista de combinações de serviço (envoltória das características ao ligar) e, com dois modelos de molas, a lista deles. Folga do mapa de 0 a 30 m.
- Desenho: contorno das fundações, pares que não atendem em vermelho com a distorção (e a diferença, quando é ela que passa), pilares acima do limite em vermelho. As
  barras do pórtico ficam escondidas enquanto o botão está ligado.
- Tempos na nuvem, obra inventada de 100 pilares (`tools/bench/medir_bacia_visualizador.py`): troca de combinação 26 a 35 ms de comando, folga 22 ms, clique 1 ms. O
  quadro fica em 94 ms com vídeo por software (67 ms parado). Falta medir no notebook.
- Ao ligar pela primeira vez, o edifício é resolvido com as fundações: 18 s no edifício-exemplo na nuvem, contra menos de 1 s da conta antiga, em
  segundo plano e com Cancelar (para em 0,3 s). A conta do global (sem blocos), da janela da interação ou da vez anterior serve enquanto o projeto não muda (0,5 s). O
  pórtico com as fundações nunca era reaproveitado, porque o critério de passagem ganhava um id novo a cada vez; corrigido.
- Testes: `tests/test_bacia_visualizador_se10d.py`, com a conta direta da SE.10 como referência.
- Revisor: reprovado na 1ª rodada por dois pontos, corrigidos com teste: a borda do radier com a folga em zero e o aviso quando o pórtico com as fundações não
  resolve. Dos menores: as barras não voltam ao mudar nomes ou camadas, e voltou o teste da viga alavanca.
- Capturas: `docs/capturas/SE.10d-*.png` (`tools/bench/capturar_se10d.py`), com sondagem inventada.
- Pendente: SE.10b (tubulões, depois da SE.6b).
