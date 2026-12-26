## 26/12/2026 — VI.11g6: as doze linhas que restavam na EST-OP-NUCLEO (D-3515 e D-3516)

Item: VI.11g6 (`docs/roadmap/23-vi.md`).

- **Vigas (cinco linhas), só na comparação (D-3515):** no Modelo VI, o TQS lê o ponto até 1 cm depois do nó da malha na barra anterior. As forças de barra dos dois
  programas já eram iguais. As vigas da EST-OP-NUCLEO ficam com as 342 linhas de esforço dentro de 5 %.
- **Pilares P5, P8 e P13 (sete linhas), no cálculo (D-3516):** a laje do Modelo VI passa a ter a inércia inteira no plano do piso, como nos arquivos do TQS; a redução de
  0,3 fica só na flexão. Critério `portico_vi_laje_inercia_no_plano`, ligado por padrão.
- **Placar:** EST-OP-NUCLEO de 12 linhas de esforço acima de 5 % para uma: P13, lance 6, 1,27 kN·m no TQS e 1,09 no Estructo, dentro da folga das três casas do .GRE. Fora do
  placar de esforços continua a escolha de barras do P2, que é detalhamento livre.
- **Outras obras do Modelo VI, sem piora nos placares:** na protendida 5VI, a soma das diferenças dos momentos dos pilares cai de 22,0 para 18,1 kN·m e a dos 13 pontos
  das vigas de 25,8 para 12,9; na transição de 5 andares, os 13 pontos caem de 42,6 para 35,5 kN·m. Na de 16 andares, os momentos
  dos pilares caem de 81,4 para 69,2, os 13 pontos de 136,4 para 106,4 e resta uma linha de aço fora (Cobertura V5, 2,69 × 2,35 cm², igual a antes). As obras do Modelo IV não mudam.
- `tools/bench/portico_se_tqs.py` deixa de falhar na planta sem barras (Fundação).
- Teste de equilíbrio de `test_modelo_vi_montagem`: fica no critério desligado, em que foi escrito, porque com a inércia inteira o arredondamento do solver vai a 1,4·10⁻⁶ kN em
  100 kN e passa do limite de 10⁻⁶ do teste. O limite não foi mudado; o equilíbrio com o padrão novo tem teste próprio, com o resíduo relativo que o solver aceita (D-1443).
- Recalcular: edifícios no Modelo VI (décimos de kN·m nos momentos dos pilares).
