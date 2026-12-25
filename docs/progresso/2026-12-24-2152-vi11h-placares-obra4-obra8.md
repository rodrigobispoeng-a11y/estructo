## 24/12/2026 — VI.11h: placares da OBRA-4 e da OBRA-8, seis causas de diferença corrigidas

As duas obras são o mesmo prédio e a mesma rodada do TQS (Modelo IV); a OBRA-8 traz também o aço das vigas do Tipo 2.

**O que mudou, sempre como o TQS**
- D-2296: ponta curta de viga além do apoio parava a grelha com engaste parcial. Lazer e Reserva ficavam fora do pórtico.
- D-2297: viga entre blocos apoia no contorno deles, com a mola do bloco. A planta da fundação ficava fora do pórtico.
- D-2298: o engastamento parcial vale também no pilar largo.
- D-2990: a reação que o VGESFS repete zerada conta uma vez no placar (116 linhas).
- D-2991: a inércia do pilar-parede pelas faixas (D-2080) vale só no Modelo VI.
- D-2992: no pórtico do Modelo IV, só o cabo da própria viga dá momento hiperestático a ela; antes, todo cabo de laje que passasse
  sobre uma viga dava.

**Oráculos:** `.GRE`, `.POR`, `.RSX` e VGESFS do TQS V26 (só leitura), estática e conta à mão das molas. Três rodadas de revisão independente.

**Placar da OBRA-8, na meta, antes → depois:** esforços 1.520 de 3.606 → 2.430 de 4.512 (diferença média 20,1 → 12,4 %); reações 281 de 936 →
441 de 1.112; aço 144 de 206 → 167 de 232. Carga total: −8 % → −0,7 %. γz: 1,267 × 1,285 e 1,331 × 1,355 no TQS (1,4 e 1,8 % abaixo).
OBRA-2 e OBRA-3 sem piora com as quatro primeiras.

**Ferramentas:** `tools/bench/grelhas_fora_do_portico.py`, `engaste_vigas_gre.py` e `rigidez_pilares_por_caso_tqs.py`.

**Pendências:** fila no VI.11h2. Reprocessar: obras com engastamento parcial de vigas (OBRA-3, 4, 7 e 8), com viga entre blocos, e as do
Modelo IV com pilar-parede de torção aproximada ou cabo de laje sobre viga paralela.
