## 25/12/2026 — PRE.11e: a junta da viga pré-moldada com a capa só dispensa armadura quando a norma deixa

Achado da revisão da laje π (PRE.23a): com pouca solicitação, a junta da viga saía sem armadura contada, sem conferir as condições da NBR 9062:2017, 6.3.5. Contra a segurança.

- `estructo/vigas/peca_unica.py` e `peca_etapas.py`: a junta estreita (menos de duas almas, contada a parte engrossada das pontas) e a de viga com engaste levam pelo menos 0,2 % em
  estribo que a atravessa; a junta larga sem engaste leva o cortante todo no estribo, sem a parcela do concreto.
- `estructo/vigas/ponta_pre_moldada.py`: no dente, o cortante todo com a altura útil do dente mais a capa.
- Hipóteses na D-3347. O concreto moldado no local, o protendido e a peça sem capa não mudam.
- Revisor independente: reprovou a primeira rodada por dois casos nas pontas (alma engrossada e dente), corrigidos, e aprovou a segunda.
- `tools/bench/capturar_pre11e.py` faz as pranchas de antes e depois.

Pendências: os edifícios pré-moldados com capa já calculados precisam ser processados de novo. Ok visual do Eng. Rodrigo.
