## 15/12/2026 — IU.F121 Redesenho do grip mais curto (vizinhos, seleção, caixa)

Pedido: Eng. Rodrigo (15/12), manter a frente do modelador até as metas avançadas. Depois do IU.F120 sobravam ~80 ms
de bloqueio depois do grip no LAZER da OBRA-7: a 2ª volta do desenho (~45 ms) e a pintura dela (~33 ms).

Diagnóstico (`tools/bench/medir_modelador.py`, novo `PASSOS=1`: o tempo de cada passo do gerador do redesenho, pelo
lugar em que parou; `CPU=1`: tempo de CPU da linha da tela, porque o relógio da nuvem oscila ±10 ms; `PERFIL=`:
cProfile só dentro de uma função), CPU por comando na main: figuras (conferência das ~3.500 figuras para refazer 1)
14–17 ms, cargas 8–9, linhas dos vizinhos 6–7, desenhos 5–6, vazios 5–6, caixa da planta e fim 4–5, estilo da seleção
4–5 (duas passadas, cada uma por todas as figuras e desenhos, para pintar 0 a 3 ids).

O que mudou:
- `planta.linhas_visiveis_dos_vizinhos(…, guarda=)`: com a guarda da vista, a cobertura (união das lajes, vigas e
  pilares alargada pela folga, menos furos e aberturas) só é refeita quando os contornos mudam; o vizinho com os
  mesmos anéis e longe da região mexida (`_regiao_mexida_da_cobertura`: contornos que entraram ou saíram e os que
  tocam neles, alargados por 2 × folga) fica com as linhas de antes. As linhas de cada vizinho saem ordenadas: a ordem do
  Clipper depende da varredura da cobertura inteira, e o vizinho refeito sairia com as mesmas linhas em outra ordem.
  Efeito na tela da ordem fixa: o caminho de 1 px dos vizinhos é o mesmo; nas comparações de imagem, 22 pixels em 117
  imagens mudaram 1 tom de 255 (sobreposição suavizada na ordem nova).
- `desenho._estilo_selecao_em_passos`: com `somente` pequeno, só as entradas dele em cada dicionário (na ordem do
  dicionário) e só as figuras dele (índice id → posições, guardado para a lista de figuras da vez); vazio, nada.
- `planta.caixa`: caixa de cada figura (imutável) guardada pelo objeto.

Prova: `tools/bench/igual_planta.py` passou a conferir também as linhas dos vizinhos com a guarda de cada pavimento ×
conta inteira (ESTRUCTO_CONFERIR_PLANTA=1, a função levanta se diferir): OBRA-7, OBRA-3 e OBRA-2, sementes 1–3, 150
comandos cada (~1.800 plantas), nenhuma diferença.

Medida (OBRA-7 LAZER, grip esticando a V403, A/B alternado main × ramo, 2 rodadas n = 20, `PASSOS=1 CPU=1`), CPU do
redesenho por comando: 67/58 → 50/47 ms. Linhas dos vizinhos 7,3/6,5 → 1,9/1,7; caixa e fim 4,8/4,3 → 2,1/2,1. No
relógio o total oscila ±10 ms entre rodadas e esconde o ganho.

Testes: tests/test_vizinhos_guardados_iuf121.py (5; oráculo: a conta inteira sem guarda e a caixa pelos pontos de todas
as figuras), mais os 186 de planta, seleção e linhas ocultas.

Pendências (fila): a conferência das figuras (~14 ms: um laço Python por ~3.500 figuras para achar a que mudou), as
cargas (~8 ms: a chave de ~200 grupos), desenhos e vazios (~5 ms cada) e a pintura da região (~33 ms).
