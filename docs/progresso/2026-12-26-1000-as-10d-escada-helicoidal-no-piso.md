## 26/12/2026 — AS.10d: escada helicoidal ligada no piso de cima

- A chegada vai até a viga do piso de cima que estiver de frente para ela: chumbada na face da de concreto ou parafusada em chapas soldadas na alma da de aço. A passagem
  fica aberta e o guarda-corpo fecha o lado que dá para o vazio (D-3718). Sem viga no lugar, a escada fica como na AS.10b, com aviso do que falta.
- Verificação da ligação (`estructo/aco/helicoidal.py`), com a viga rígida e com ela cedendo: nervuras, chapa da frente, costelas, soldas, parafusos, alma da viga e chumbadores.
  Relatório «Perfis de aço»: linha «chegada».
- O pé e a chegada entram na grelha, no pórtico e no somatório como cargas concentradas (`estructo/cargas/escadas_helicoidais.py`, D-3719). O que não tem quem o receba
  segue em aviso.
- Parâmetros novos no grupo «Piso de cima» da macro. Capturas: `tools/bench/capturar_as10d.py`.

Pendências: a sobrecarga de um lado só e a força no corrimão ainda não viram casos do edifício; a flexão de lado e a torção da viga ficam em aviso.
