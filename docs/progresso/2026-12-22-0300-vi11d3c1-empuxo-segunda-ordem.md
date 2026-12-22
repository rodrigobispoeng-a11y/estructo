## 22/12/2026 — VI.11d3c1: empuxo fora da 2ª ordem global, como o TQS (D-2451)

- Sintoma no 1º placar do EST-OP-CARGAS-16B: Mk das V6/V7 dos Tipos 8 % abaixo do TQS (Tipo 1 V6: −375,2 × −345,5 e
  237,2 × 218,9 kN·m) e As positivo 42 × 18 cm².
- Conferido no notebook, só leitura: forças de vento por piso iguais às do PORFOR do TQS (S2 desde a cota inicial 6,00,
  q, F e Σ 215,9 tf); casos simples do pórtico VTN iguais barra a barra (`tools/bench/momentos_vigas_rsx.py`, que
  ganhou `--ocorrencia` para planta repetida e o caso de empuxo ao lado); empuxo com a mesma resultante (470,16 tf).
- Causa: o caso «Empuxo» (só horizontal) contava como ação horizontal da 2ª ordem global: combinações de vento sem
  FAVt, M1 com o empuxo (γz 1,157 a 90°; ≤ 1,1 a 270° → fator 1) e o empuxo × 0,95·γz. O TQS majora só o vento
  (MultH 1,117 a 90°, 1,107 a 270°, PRJ-0005.TEV).
- Agora (`desaprumo.empuxos`/`horizontais`/`gama_z`): o empuxo de terra fica fora do M1 e da majoração; o deslocamento
  dele entra no ΔM como permanente. Teste com oráculo à mão (`tests/test_empuxo_segunda_ordem_d2451.py`).
- Pendências: placar com o código novo (conferir o FAVt por combinação × PORALF e a fração do deslocamento do empuxo);
  R mín das vigas, pilares (80/460), PP −0,3 %.
