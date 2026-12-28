## 27/12/2026 — MET.25r: parede do pilar de tubo retangular

- A aba «Soldas» confere a parede do tubo em que a viga se solda, direto, com mísula ou por chapa de topo soldada: flexão, punção e, na mesa quase da largura do tubo, as paredes ao lado, com a
  compressão do pilar descontada (D-4006). A mesa só conta na largura efetiva dela. Antes a solda saía «Atende» só com um aviso.
- A solda da mesa inclinada da mísula na parede do tubo passa a ser verificada.
- Correção na macro «Viga soldada»: com o topo do pilar a menos de 1 m da viga, e a viga na mesa do I ou na face maior do tubo, ela não criava nada.

Conferência: as resistências da flexão batem com as calculadas no artigo do ensaio (17,56, 26,34 e 21,26 kN·m), e a conta inteira fica entre 70 % e 100 % do momento medido nele.
Testes: `tests/test_parede_do_tubo_met25r.py`. Capturas: `tools/bench/capturar_met25r.py`.

Revisão independente: reprovada na 1ª rodada. Corrigidos, com teste: a compressão do pilar se lia no meio das mesas, e com mísula ou viga inclinada o lado mais comprimido do nó ficava de fora; e a
viga de viés, a chapa sobre chapa e a chapa parafusada no tubo saíam sem o aviso de que a parede não se conferiu.

Pendências: tubo redondo, chapa parafusada na parede do tubo e reforço por fora.
