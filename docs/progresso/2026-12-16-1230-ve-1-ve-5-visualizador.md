## 16/12/2026 — VE.1–VE.5: visualizador de esforços e flechas sem refazer o que não mudou

Pedido do Eng. Rodrigo (16/12 11h23–11h54 Cuiabá): verificar o desempenho do visualizador de grelha ELU/ELS e do
pórtico espacial, «principalmente com transparência», e não refazer a grelha não linear a cada verificação de flecha.

Medida (nuvem, OpenGL por software; edifício-exemplo, `tools/bench/medir_visualizador_esforcos.py`, gesto até o
quadro; main bc3a741 × ramo):

| Gesto | Grelha Térreo antes | depois | Pórtico antes | depois |
|---|---|---|---|---|
| Abrir até o 1º quadro | 3059 ms | 1406 ms | 4249 ms | 1838 ms |
| Trocar combinação | 2002 ms | 323 ms | 593 ms | 302 ms |
| Trocar combinação com Modelo 3D | 2043 ms | 362 ms | 859 ms | 374 ms |
| Clicar numa barra | 1903 ms | 326 ms | 576 ms | 275 ms |
| Transparência dos diagramas | 1737 ms | 272 ms | 594 ms | 224 ms |

Na nuvem um quadro custa ~110 ms (software) e o roteiro conta dois por gesto; só a conta (sem o quadro), trocar a
combinação na grelha do Tipo: cena 300 → 25 ms, atores 1340 → 42 ms. Flechas do pavimento Tipo do exemplo: 38,5 s na
1ª vez, 0,23 s na mesma sessão, 0,5 s com a obra aberta de novo (disco).

Igualdade: `tools/bench/igual_diagramas.py` grava o hash de todos os arrays de cada ator (pontos, células, valores,
cores, opacidade) e da cena em 360 casos (pórtico e duas grelhas, My/Vz/N/D, envoltória, combinação, caso, escala TQS e
viridis, colorido e monocromático, filtros de barras e direções): main e ramo iguais. Testes:
`tests/test_ve_visualizador_rapido.py` (oráculos: as funções de antes, valor a valor) e os do visualizador.

Pendente (VE.6): medida na OBRA-7; ligar o Modelo 3D refaz o lote transparente inteiro; escolha pelo pixel em Python;
rótulos dos valores recolocados a cada quadro (~25 ms na nuvem, independe da placa).
