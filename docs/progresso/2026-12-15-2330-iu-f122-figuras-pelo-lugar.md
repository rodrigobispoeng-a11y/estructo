## 15/12/2026 — IU.F122 Conferência das figuras pelo lugar

Pedido: Eng. Rodrigo (15/12), modelador até as metas avançadas. Depois do IU.F121, o maior passo do redesenho do grip
no LAZER da OBRA-7 era a conferência das ~3.500 figuras (`_desenhar_as_figuras_em_passos`) para refazer uma só:
`_valor_da_figura`, a chave nova e a fila de cada figura, ~2 µs por figura.

O que mudou: a figura que é o mesmo objeto da figura do mesmo lugar no desenho anterior (quase todas as cubetas, vigas
e pilares que não mudaram) e cujo valor só depende dela (do ativo, fora laje e cortina) ou das linhas do vizinho usa a
chave e o valor do segmento anterior; o segmento sai da fila só se for o primeiro dela (o mesmo que o caminho de sempre
tiraria). O resto segue o caminho de sempre.

Medida (CPU do passo das figuras por comando, `PASSOS=1 CPU=1`, A/B alternado IU.F121 × ramo, n = 20): 11,2/10,7 →
10,1/8,8 ms.

Testes: os 439 de planta, seleção, linhas ocultas e redesenho por partes passam (o oráculo deles é a planta desenhada
inteira).

Pendências: o resto do passo das figuras (o índice `antigos`, os dicionários repostos), cargas (~8 ms), desenhos e
vazios (~5 ms cada), pintura (~33 ms).
