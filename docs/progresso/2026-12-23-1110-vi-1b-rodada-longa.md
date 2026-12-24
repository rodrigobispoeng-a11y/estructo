## 23/12/2026 — VI.1b: rodada longa das propriedades volta a terminar (D-2750)

- O limite de 10 min por teste do `pytest.ini` derrubava os processos nas propriedades de pilares; a rodada longa tem o
  próprio limite (1 h por teste, 150 min no job) e mostra o nome de cada teste. À mão, roda também no Windows do GitHub.
- Empuxo do muro: nível d'água no pé do plano (até 1e-12 m) vale como solo seco; contraexemplo virou teste fixo, com ½·Ka·γ·H²
  à mão (Das, cap. 7).
- O relatório de cobertura normativa não cai mais no console cp1252.
- Pendência: a propriedade do engaste da escada lisa (D-2751), num PR próprio, porque muda o enunciado do teste.
