## 28/11/2026 — L.6m: desempenho da grelha não linear

Perfil na laje 4 × 16 m (incremental, 10 etapas, 57 resoluções): a bisseção do estádio II era ~1/5 do tempo, o hash
do caso de cada etapa ~1/7, e a última resolução repetia a da etapa λ = 1. Mudanças em `analitico/els_grelha.py`, sem
tocar no solver:

- `fator_branson(..., cache)`: a inércia III de cada (seção, sentido, αe, armaduras) sai uma vez e vale para todas as
  iterações e etapas (o estádio II não depende do momento);
- `_caso_da_combinacao(..., hash_=False)` nas etapas intermediárias; a etapa λ = 1 usa o caso já preparado;
- o resultado final reaproveita a resolução da última iteração (mesmos fatores), só com o hash do snapshot final.

Tempos (s, antes → depois): incremental 10 etapas 11,6 → 9,3; 1 etapa 3,0 → 2,4; taxa mínima 3 etapas 6,1 → 4,9;
secante 5,1 → 4,2; fluência 3,0 → 2,2. Igualdade conferida bit a bit (fatores, deslocamentos, esforços, etapas, curva
carga × flecha e flechas das vigas) com ids fixos (uuid semeado), antes e depois: tudo igual. Teste novo:
`test_cache_do_estadio2_da_o_mesmo_fator_bit_a_bit`.

O que sobra: ~70 % do tempo é o solver (`nucleo._montar`, refaz a geometria e a rigidez local de cada barra a cada
iteração, quando só a inércia muda). Reaproveitar isso é mudança no solver: vai a cartão do Eng. Rodrigo.
