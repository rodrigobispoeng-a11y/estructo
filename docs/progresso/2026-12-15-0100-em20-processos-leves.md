## 14/12/2026 — EM.20 Processos da emissão sem os documentos da obra

Continuação do EM.19, pedido do Eng. Rodrigo (14/12, «pode seguir»): cortar o tempo da emissão até as metas do cartão
de 14/12 (OBRA-3 ≤ 10 s, OBRA-7 ≤ 45 s, no máximo 3 GB além da obra aberta).

Medida por folha da OBRA-7 sem refazer (um processo): 132 s de processador, 78 s no PDF. O perfil do PDF é espalhado
pelo desenho do ezdxf (explodir os blocos, propriedades, caminhos), sem um ponto único. Cada processo de trabalho
recebia a obra inteira (o pickle de 66 MB, 58 MB deles documentos) e chegava a ~1,2 GB; a meta de 3 GB deixava só 2
processos em 4 núcleos.

O que mudou:
- `emitir._sem_documentos`: o pickle dos processos leva os edifícios sem documentos (8 MB na OBRA-7).
- `emitir._itens_da_folha`: cada tarefa leva os documentos da folha como estão (os pendentes sem montar) mais a
  origem das chamadas de detalhe; o processo troca a lista de documentos a cada tarefa (os da folha anterior saem).
  Conferido antes num protótipo: as 141 folhas da OBRA-7 gravadas cada uma só com os documentos dela saem iguais.
- `processos_trabalho.PROCESSO_DA_EMISSAO_POR_PRINCIPAL` 1,3 → 0,8 (processo medido ~690 MB com a janela de ~890 MB).

Medida (nuvem, 4 processadores, xvfb, sem perfilador; máquina mais lenta hoje: main 89–102 s), OBRA-7 na mesma ordem
do EM.19, 1ª emissão e 2ª com o modelo igual:
- 2 processos fixos: 81,7 s (+2,3 GB) e 47,0 s (+1,4 GB);
- 3 processos fixos: 66,1 s (+2,8 GB) e 37,6 s (+1,6 GB);
- automático (3 processos): 69,9 s (+2,9 GB) e 40,7 s (+1,7 GB). Antes (EM.19, 2 processos): 97–98 s e 52–59 s.
- OBRA-3 automático (3 processos): 9,6 s (+0,8 GB) e 7,9 s (main 12,6 s).
Arquivos iguais aos da main: OBRA-7 266 e OBRA-3 66 (DXF entidade por entidade; PDF fora a data e o ID).

Pendências: a 1ª emissão da OBRA-7 depois de gerar (70 s) ainda refaz as plantas de fôrmas; o PDF segue como o maior
custo por folha.

Correção junto (achada ao medir o EM.21): desde o EM.16 (#1605) a planta refeita nos processos de trabalho da emissão
(`desenhos_da_folha.planta`) saía com o estilo da planta PADRÃO, não o do projeto: a classe `VistaPlanta` só recebe o
estilo do projeto na janela (`_aplicar_estilo_planta`). Na OBRA-7 (nome dos eixos em 3,2 mm no projeto) a planta
refeita no processo saía com 4 mm, era «diferente» da guardada e a troca gravava a errada no modelo. Agora a vista
recebe `projeto.estilo_planta`. Teste `tests/test_estilo_planta_no_processo_em21.py`.
