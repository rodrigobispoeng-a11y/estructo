## 22/12/2026 — PL.6: eixo local da CARPIL em L de abas desiguais

**Item:** PL.6 (docs/roadmap/38-pl.md), thread «Calcular pilares L e U como o CARPIL».

**O que mudou.** `relatorios_pilares_tqs.angulo_local_secao`: eixo de maior inércia horizontal dá 0ø (era 180ø) e o
retângulo descrito por polígono segue o retangular, 180° + a direção de b (D-2580). O L e o U não mudam.

**Prova.** L de abas desiguais do TQS iguais (353ø, 187ø e 204ø) e U horizontal (0ø): D-2380 fechada. Testes com o Ang.L
das listagens do TQS como oráculo. A afirmação antiga «U a +90° → 180ø» do teste do PL.5 era hipótese, sem referência do
TQS, e passou a 0ø pela referência nova.

**Pendências.** Retangular girado de 90° entre lances mostra o ângulo do primeiro lance (D-2580).
