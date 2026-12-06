## 06/12/2026 — PB.5: trechos, carga em trecho, furos, aberturas e inclinados na ponte TQS

Fila da ponte completa e sem perda (T.13), itens A7 e A9–A12 do levantamento. API lida no pacote oficial tqs-3.0.23
(só leitura, no notebook; o texto fica em `privado`).

O que mudou:
- `estructo/tqs/ida.py`: a viga leva `dfs_fim` (rampa); a planta leva `aberturas` (contorno e laje) e `furos_viga`
  (`furo_na_viga`: centro em planta no eixo do centroide, largura, altura e distância do topo pela referência D-49);
  pilar inclinado com o centro de cada lance no nível da planta e a base (`inclinado`). Aberturas e furos de viga saem
  de `FORA_DA_FATIA`; o aviso de trecho «à mão» sai da ida.
- `tools/tqs_ponte/montar_no_tqs.py`: `viga_trechos` (geometria por trecho depois de `DoIntersections`, casada pelo
  meio do trecho, `geometria_por_no`), `viga_rampa` (DFS do fim na seção variável, só 3D, com aviso), carga em trecho
  como `carga_linear` partida nos vértices (`pedacos_do_trecho`), `furo_viga` (`CreateBeamOpening`, conserto da classe
  `BeamOpening` do pacote), aberturas como furo de laje e pilar inclinado (`columnSloped`, seção própria na planta do
  nascimento). D-1172.
- `estructo/tqs/ldf.py` e `importar_ldf.py`: BURACO lido e importado como abertura na laje que contém o centro.
- `estructo/tqs/atualizar_original.py`: perfil de seção/DFS ao longo do eixo (indiferente à seção predominante e aos nós
  das interseções), DFS do fim só quando o TQS o traz, cargas em trecho juntadas por caso e valor, aberturas movidas,
  novas e apagadas (furo do contorno da laje casado e mantido).
- `tools/tqs_ponte/rodada_pb5.py`: preparar/conferir EST-PB5 e EST-PB5-INC.
- Testes: `tests/test_tqs_ponte_pb5.py` (10) e `tests/test_tqs_atualizar_pb5.py` (8), oráculos à mão nos cabeçalhos;
  `test_d798_desnivel_por_trecho` passa a cobrar a falta do aviso «à mão».

Pendências: rodada no TQS (EST-PB5, EST-PB5-INC); PB.5b (volta do furo em viga e do pilar inclinado pelo LDF).
