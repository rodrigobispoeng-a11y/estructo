## 13/12/2026 — PG.54: memória das seções de 2ª ordem na busca do arranjo poligonal/circular

Item: PG.54 (frente «processamento quase instantâneo»; pedido do coordenador: pilares da OBRA-7 no notebook passaram de
3 h 44 min, commit e4a294f, para mais de 6 h 20 min, commit a125edb).

Diagnóstico (nuvem, main, núcleo Rust, entradas dos 710 lances da OBRA-7 capturadas e refeitas uma a uma)
- O lance que prende um processo é o do P404 (circular, D = 45 cm): a busca roda o método geral inteiro em cada
  arranjo do catálogo. Lance sozinho: main 2315 s; sem a D-2060 (`pilares_folga_bitola_maior` = 0) 812 s; sem a
  D-2021 2319 s (sem efeito). Mesmo resultado (sha 153554222235) com e sem a D-2021.
- A D-2060 (#1429, entre os dois commits) repete a busca para cada bitola maior; a busca poligonal/circular não
  guardava os arranjos já avaliados (o retângulo guarda desde o PG.22) e refazia o método geral deles.
- O notebook roda os pilares sem o núcleo Rust (só a reserva em Python): o mesmo lance leva horas lá.

O que mudou
- `arranjo_poligonal.menor_arranjo_poligonal`: as seções da 2ª ordem de cada arranjo (ou o ForaDoDominio) ficam na
  memória do PG.22 (`arranjos._avaliados`, pela impressão exata dos argumentos). Os filtros (`aceita`, `aceita_secao`
  e a prévia das faixas, que tem estado) continuam chamados na mesma ordem.
- Medida: P404 2315 → 1937 s (4 processos dividindo 4 núcleos), mesmo resultado (sha 153554222235).
- Teste: `tests/test_pilar_poligonal_memoria_pg54.py` (mesmo resultado com e sem memória, menos método geral).

Pendências
- O resto do tempo do P404 é o custo da D-2060 em arranjos novos (bitolas maiores até +10 % de área): decisão do Eng.
  Rodrigo (cartão).
- Memória do processo principal da OBRA-7: 7,2 GB antes dos lances; com 3 processos falta memória (15 GB).
