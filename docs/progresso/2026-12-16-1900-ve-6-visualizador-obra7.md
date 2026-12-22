## 16/12/2026 — VE.6: visualizador de esforços medido na OBRA-7 e cortado sem mudar o desenho

Pedido do Eng. Rodrigo (16/12, 12h53 Cuiabá): «continue cortando tempos do visualizador até atingirmos metas que tornem
a manipulação e controles da vista quase instantâneos».

Medida (nuvem, OpenGL por software, ~110–190 ms por quadro e dois quadros por gesto; OBRA-7, resultados do global
guardados e lidos pelo roteiro `tools/bench/medir_visualizador_esforcos.py` com `LER=`, coleta de lixo como no
`app.py`; main a9b7bbe × ramo com VE.1–VE.7):

| Gesto | Pórtico antes | depois | 04-TÉRREO antes | depois | 06-LAZER antes | depois |
|---|---|---|---|---|---|---|
| Abrir até o 1º quadro | 16,7 s | 8,0 s | 7,4 s | 2,5 s | 13,7 s | 4,0 s |
| Trocar combinação | 5,0 s | 0,60 s | 4,0 s | 0,44 s | 9,1 s | 0,78 s |
| Trocar grandeza (Vz) | 5,7 s | 0,58 s | 3,8 s | 0,39 s | 9,9 s | 0,82 s |
| Trocar para D (1ª vez) | erro | 1,4 s | 4,9 s | 1,0 s | 9,3 s | 2,4 s |
| Clicar numa barra | 4,6 s | 0,47 s | 3,5 s | 0,38 s | 8,4 s | 0,49 s |
| Transparência dos diagramas | 4,6 s | 0,33 s | 3,4 s | 0,32 s | 7,9 s | 0,33 s |
| Girar, por quadro | 178 ms | 100 ms | 117 ms | 82 ms | 160 ms | 126 ms |
| Trocar de modelo (1ª vez) | 10,7 s | 1,7 s | 5,2 s | 1,0 s | 12,3 s | 1,9 s |

Na main, a grandeza D do pórtico da OBRA-7 parava com ZeroDivisionError: os núcleos entram como barras sem inércia
numa direção (Iy = 0) e o deslocamento no vão divide por E·I. Agora vão pela interpolação linear dos nós, como as
barras que o cálculo na estação já recusava. No exemplo, clicar numa viga longa levava 14 s (a tabela do elemento
media a largura das colunas a cada célula): 0,16 s.

O que mudou (VE.6a–f), sempre com o caminho de antes como oráculo no teste:
- `cm.deslocamentos_em_bloco` e `cm.esforcos_em_bloco`: todas as barras de um caso em vetores numpy, as mesmas contas
  na mesma ordem (a soma de Gauss pelo `sum()` compensado do Python, o «+ 0» do momento das uniformes, o P-Δ, as
  potências pelo `**` do Python); `cm.pontos_das_estacoes`; no avaliador, uma matriz das seis componentes por caso,
  a rotação aos eixos globais em vetor e as barras recusadas pela interpolação em bloco (sem passar pela memória
  chaveada por estação, cujo hash custava mais que a conta).
- Clique pela projeção da câmera em bloco; tabela do elemento preenchida com a largura presa.

Igualdade: `tools/bench/igual_diagramas.py` (360 casos do exemplo, main × ramo: iguais); D estação a estação contra o
avaliador de antes no exemplo e na OBRA-7, pórtico e três grelhas (0 diferenças); esforços e deslocamentos em bloco ×
um a um em 1,45 milhão de estações-caso (0 diferenças, com o sinal do zero). Testes em
`tests/test_ve_visualizador_rapido.py`.

Pendente: VE.7 (rótulos fora da tela durante o giro, aguarda o ok visual), VE.8 (abrir o pórtico grande: a cena
física do edifício montada antes do 1º quadro e a coleta de lixo depois), VE.9 (diagramas em vetores até a tela).
