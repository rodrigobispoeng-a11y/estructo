## 20/12/2026 — JA.15: Dados do edifício montada de fora para dentro

Medida da nuvem (OBRA-7, xvfb, `medir_aberturas.py janelas,propriedades`, main d190681): acima de 0,2 s ficaram
Dados do edifício 289 ms, Durabilidade 298, propriedades do edifício 354 (as três são a `JanelaEdificio`), Esquema de
plotagem 240, Critérios 223, DWG 222, Critérios de pranchas 198. As janelas de inserir pilar, viga e laje
(`JanelaInsercao`) gastam ~20 ms no construtor; o resto dos ~120–185 ms é o início do comando (barra de opções, 3D).

- `JanelaEdificio`: as 8 abas entram no QTabWidget antes de encher; grupos (obra, modelo, corpos e juntas, aterro,
  sobrecarga, casos de vento), layouts de botões e formulários entram no de cima antes de receber os widgets; a
  coluna da aba Vento nasce dentro da rolagem. Mesmos widgets, mesma ordem.
- Roteiros novos em `tools/bench/`: `telas_iguais_janela.py` (captura de cada aba sobre a principal e comparação
  pixel a pixel) e `ab_construtor_janela.py` (A/B alternado no mesmo processo de duas versões da classe);
  `perfil_comando_janela.py` ganhou `CLASSE=` (separa o construtor do resto).

Telas iguais pixel a pixel nas 8 abas e na abertura. OBRA-7 (nuvem, A/B, P50 de 15): construtor 204 → 131 ms; com o
show e a 1ª volta 357 → 281 ms. Testes: os 378 testes que usam a janela do edifício.
