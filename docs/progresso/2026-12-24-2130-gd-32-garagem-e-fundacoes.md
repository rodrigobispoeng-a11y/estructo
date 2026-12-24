## 24/12/2026 — GD.32: garagem e fundações da OBRA-7 em metade do tempo

O que mudou (nenhuma prancha muda):
- Cotagem automática (`cotagem_cadeias`): a linha interna é escolhida pela nota (painéis novos menos os títulos embaixo). Os títulos só
  tiram pontos; as posições são vistas da maior nota sem eles para a menor, e a procura acaba quando nenhuma alcança a
  melhor. Os painéis são achados uma vez para as duas direções, e os títulos perto de cada número por uma árvore (`STRtree`).
- Montagem da folha (`gerar_folhas`, `planta_folha`): a planta sem a tabela de consumo, o texto e a assinatura dela feitos uma
  vez para todos os formatos tentados; a tabela só é lida quando a planta acha lugar.
- Caixa do desenho: linhas e polilinhas só de retas pelos vértices, sem montar um caminho para cada uma.

Medidas na nuvem (OBRA-7, 3 processos e o principal, 2 rodadas alternadas): garagem 18,1/17,0 → 10,1/10,6 s; fundações
18,8/17,0 → 12,7/13,1 s; todas as fôrmas e cortes 26,5/26,0 → 20,5/20,8 s. Não medido no notebook.

Conferência: 1126 itens da obra gerada, 0 diferentes (`comparar_estr.py`); as cotas dos 14 pavimentos em 1:50, 1:75 e 1:100
iguais às da main, 144 → 48 s (`cotas_iguais_gd32.py`).

Roteiros novos: `tools/bench/montar_uma_folha_de_formas.py` e `tools/bench/cotas_iguais_gd32.py`.

Pendências: medir no notebook; montagem da folha da locação na emissão.
