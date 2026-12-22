## 14/12/2026 — EM.15 Processos da emissão começando antes do refazer das plantas

Pedido do Eng. Rodrigo (14/12): cortar o tempo da emissão até as metas decididas no cartão de 14/12 (0,3 s por
folha: OBRA-3 ≤ 10 s, OBRA-7 ≤ 45 s; pico de memória ≤ 3 GB acima da obra aberta).

Medida na main de hoje (nuvem, 4 processadores, 3 processos, xvfb, sem perfilador): OBRA-3, 33 folhas, 16,3–16,9 s.
Os processos de trabalho só começavam aos ~14 s: antes vinham o refazer das plantas na tela (~4,5 s) e as folhas do
processo principal; e a 1ª folha de cada processo montava os 195 documentos da obra (`{d.id: d for d in
edificio.documentos}` no carimbo, nas vistas impressas e nos ampliados), 5,5 s contra 0,9 s das seguintes.

O que mudou:
- `emitir.emitir(refazer=)`: com 2 ou mais processos, as folhas que não levam desenho da tela vão aos processos
  primeiro; a tela refaz as plantas (`refazer_plantas_das_folhas`) enquanto eles gravam; depois seguem as demais.
- Folhas de fôrmas com vistas também vão aos processos: os documentos de planta/corte/notas da folha (refeitos na
  tela) seguem com a tarefa e trocam os do projeto no processo.
- O projeto é gravado uma vez num arquivo temporário (pickle) e cada processo o lê ao começar.
- `documentos_sob_demanda.por_id`: dicionário preguiçoso por id que monta só o documento pedido; usado no carimbo,
  na relação da prancha, nas vistas da folha e na saída. `chamada_detalhe.ampliados_de` procura pelo dado cru.
- `planta_folha`: a assinatura do desenho fica guardada com o documento (sha1 do texto); `mesmo_desenho` compara a
  planta refeita sem reler nem separar a tabela; a assinatura ignora atributos no valor padrão do DXF (os que a ida e
  volta pelo texto muda); `separar_tabela` grava o texto uma vez e decide as entidades da tabela uma vez.

Resultado (nuvem, com um processador ocupado por outra rodada): OBRA-3 18,9–20,1 → 10,9–11,0 s; pico 1,34 GB
(1,36 antes); cada processo ~215 MB. Os 33 DXF entidade por entidade e os 33 PDF (fora a data e o ID) iguais aos da
main.

Tentado e descartado: o processo principal pegar folhas da fila depois do refazer (11,5–12,1 s: com 4 processadores
disputa com os de trabalho).

Testes: `tests/test_emitir_refazer_em15.py` (emissão com 2 processos e refazer igual a refazer antes e emitir com 1;
ordem: folha sem planta enviada antes do refazer, a de fôrmas depois e com a planta refeita; `por_id` não monta os
pendentes).

Pendências: OBRA-7 (medir tempo e memória com a obra gerada); o custo por folha nos processos é do ezdxf (desenho do
PDF ~34 %, cópia de blocos ~9 %, gravação do DXF ~10 %).
