## 28/11/2026 — PG.1 a PG.3: processamento global mais rápido, mesmo resultado bit a bit

Pedido do Eng. Rodrigo (28/11, 18h31 Cuiabá): «precisamos reduzir o tempo de processamento», «sem comprometer
completamente o uso do PC», «esse mesmo edifício no TQS não passa de 5 min». Caso medido: Guilherme-Anna importado do
TQS (thread «Importar edifício detalhado do TQS», branch local/t1b2 com a main trazida), na nuvem, 1 processo.

Perfil (cProfile) antes:
- Os 14 min do pórtico e vigas eram da branch sem o #728: flechas viga a viga (49 grelhas não lineares). Com a main
  (uma grelha por pavimento, D-825), pórtico e vigas = 104 s. Recomendado à frente de importação trazer a main.
- Global completo (pórtico, vigas, pilares, sapatas, detalhamento): 860 s, pilares 715 s (83 %). Dos pilares, os 15
  circulares (método geral oblíquo) eram 75 %; a integração do concreto (`integracao._integrais_concreto`), 62 %.
- No pórtico e nas grelhas, 26 % era o J por elementos finitos dos pilares poligonais, refeito a cada geração do
  pórtico (7 vezes: o pórtico e as mesas de cada grelha) e na mola do P1.
- Na leitura dos esforços de cada viga, `combinar` somava a grelha inteira por viga e por combinação só para ler o
  conjunto e os avisos.

O que mudou:
- PG.1 `geometria.secoes.j_integracao_numerica`: o J fica guardado por polígono (vértices exatos e número de
  triângulos); a conta virou `_j_integracao_numerica`. Teste `test_j_guardado_por_poligono_igual_bit_a_bit`.
- PG.2 `combinacoes.conferir(resultados, c)` → (conjunto, avisos), as recusas de `combinar` sem a soma; usado em
  `vigas.leitura.esforco_do_solver`, `lajes.esforcos.momentos` e no visualizador da grelha. Teste
  `test_conferir_da_as_mesmas_recusas_e_avisos_que_combinar`.
- PG.3 `integracao._integrais_tensao_e_tangente`: tensão e tangente do concreto numa passada pelos lados (a
  geometria de cada trecho e as potências de u e v saem uma vez), cada operação igual à de `_integrais_concreto`.
  `esforcos` usa esta. 30 % mais rápido por chamada. Teste `test_esforcos_numa_passada_igual_bit_a_bit` (N, M e a
  matriz tangente em bytes, todas as seções do teste do ES.4).

Resultado (Guilherme-Anna, nuvem, 1 processo, sem cProfile): 860 s → 520 s (pórtico 35 → 14 s, vigas 68 → 38 s,
pilares 715 → 427 s). Impressão digital do `ResultadoGlobal` inteiro (vigas, pilares, sapatas, blocos, detalhes,
avisos; floats em hexadecimal, uuid semeado, chaves por id() trocadas pelos valores) IGUAL antes e depois. Edifício-modelo:
mesma conferência contra a main.

Pendências (fila no HANDOFF, seção «Processamento global mais rápido»): grelhas dos pavimentos em paralelo, sapatas
em paralelo, pórtico gerado uma vez para as mesas das grelhas, número de processos que não trave o PC.
