## 13/12/2026 — PG.55: memória do global da OBRA-7 e emissão em processos

Item: PG.55 (3º ranking de desempenho, itens 13, 9 e 10b; pedido do Eng. Rodrigo: «Pode delegar as correções»).

Diagnóstico (nuvem, 4 CPUs, 15 GB, OBRA-7 sem pilares, 3 processos)
- Não eram as flechas: o processo do pórtico morria por falta de memória (5–7 GB nas resoluções e no hiperestático),
  com os processos das plantas parados segurando 2,3–2,8 GB cada (memórias de conta presas entre tarefas) e o
  principal com 2,8 GB. Depois, ao voltar, o pórtico existia duas vezes (no processo dele e no principal), e nas
  flechas o principal tinha 9,4 GB.
- Os resultados do pórtico são tuplas de `numpy.float64`: o pickle levava 78 s e 604 MB (+4,5 GB no caminho).

O que mudou
- `processos_trabalho.soltar_memorias_de_conta` / `soltando_memorias`: as memórias de conta (hash do contrato, geometria,
  rigidez e elementos do solver, eixos locais) esvaziadas ao fim de cada tarefa do global; `malloc_trim` no Linux.
  `esquecer_executores_herdados`: o processo filho (fork) não trava na saída acordando executores do pai.
- `ResultadoSnapshot.__reduce__`: dicionários grandes de tuplas do mesmo tipo (float ou numpy.float64) vão em bloco;
  bit a bit iguais (teste com NaN, infinitos, −0,0 e tipos misturados). Resultados do pórtico 604 → 311 MB, 78 → 4 s.
- Memória dos eixos locais pelo maior problema (`nucleo._limite`); o pórtico solta as grelhas da transferência.
- Global: pórtico num processo só dele, que grava o resultado num arquivo e fecha antes de o principal ler; os processos
  das plantas fecham quando elas acabam e os novos nascem antes de o pórtico voltar; a troca pelo pórtico (D-379) e o
  refazer do pilar nascendo rodam no principal quando o pórtico não cabe nos processos; as flechas de pavimento só
  começam com memória livre (`MEMORIA_POR_FLECHA_MB`), e sem memória o pórtico sai do principal durante as flechas e
  volta do arquivo.
- Cabos (item 9): a grelha do global dos pavimentos com RPU tem o PP de outro snapshot; a elevação recusava o caso e os
  cabos saíam sem força nem alongamento quando o «Gerar detalhamento» vinha depois de um global na mesma sessão. A
  etapa resolve essa grelha de novo (`gerar_cabos.grelha_coerente`). O ganho de tempo do item 9 fica para quando a
  grelha do global vier coerente.
- Emissão (item 10b): DXF e PDF das folhas com vistas e o PDF das plantas em processos de trabalho; perspectivas e o
  DXF das plantas no principal; mesma ordem de arquivos, avisos e revisões.

Medidas
- OBRA-7 (formas, grelhas, pórtico, vigas; 3 proc.): antes morria no pórtico; agora termina em 1897 s, pico 12,1 GB.
- OBRA-3 R02 global inteiro: sha 2fbfd33f9cf1 igual à base (192 × 202 s).
- OBRA-3 emissão (emitir_obra, spawn como no Windows): 48 → 25 s; só a emissão 31,7–33,6 → 12,7 s, PDFs iguais, DXF
  com a mesma variação que duas rodadas numa linha só já têm (ordem das classes e dos tipos de linha).

Testes: `test_memoria_global_pg55.py`, `test_emitir_paralelo_pg55.py`, `test_cabos_grelha_coerente_pg55.py`.

Pendências
- Item 4 (memória entre processamentos) no PR seguinte.
- Troca pelo pórtico da OBRA-7 no principal: ~8 min em série (mandar só as barras de cada planta aos processos).
- Grelha do global com casos de outro snapshot (protensão): investigar na frente de lajes protendidas.
