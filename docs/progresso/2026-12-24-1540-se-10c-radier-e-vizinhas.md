## 24/12/2026 — SE.10c: efeito mútuo entre o radier e as outras fundações na bacia de recalques

- O radier passa a recalcar as sapatas e os blocos vizinhos, e a receber o recalque que eles causam, com a rigidez da laje (`interacao/radier_vizinhas.py`, D-2862).
  Antes a bacia só avisava (REC-05). As estacas do radier entram como as dos blocos.
- Exemplo com radier de 7,5 × 7 m e duas sapatas a 2,7 m da borda: as sapatas passam de 3,55 para 4,07 mm (15 % a mais) e o pilar do radier perto delas, de 3,88 para
  3,94 mm. Bacia em 0,2 s.
- Testes com oráculo: Boussinesq camada a camada, corpo rígido sobre molas e viga sobre base elástica por diferenças finitas.
- O REC-05 fica só para o radier sem sondagem que sirva. O par de pilares dentro do radier vai à Central quando há outra fundação no edifício.
- Junta a SE.5d (#2173), de que o cálculo das estacas do radier depende.
- Pendente: SE.10b (tubulões, depois da SE.6b) e SE.10d (a mesma bacia no visualizador de esforços).
- Revisor: aprovado na 1ª rodada, sem erro de cálculo. Dos menores: o aviso da laje que não fecha vem sempre da envoltória, os avisos da sondagem das estacas do
  radier chegam à janela, e testes novos (solo que desce por igual, dois radiers, mola por nó).
- Capturas: `docs/capturas/SE.10c-*.png` (`tools/bench/capturar_se10c.py`), sem e com o efeito, em areia com kv de 8.000 kN/m³: sapatas de 4,5 para 8,0 mm.
