# Dúvidas abertas

Normas ambíguas, dados faltando e bloqueios. Formato de cada entrada: data, item do ROADMAP,
pergunta, hipótese conservadora adotada (e onde ela está marcada no código), estado (aberta /
respondida em <data>).

Perguntas de produto ainda abertas no PLANEJAMENTO (seção 21): tipo de acesso à V25 do TQS (P13).

---

## D-01 — Itens de materiais na NBR 6118:2026 (aberta)
- Data: 05/11/2026. Item: C.4.
- Pergunta: as fórmulas de Eci, Ecs (8.2.8) e fct (8.2.5), o Es do aço (8.3.5) e os pesos específicos (8.2.2) mudaram na edição 2026? O agente não tem o texto da 2026.
- Hipótese adotada: usar as fórmulas da NBR 6118:2014 também no perfil 2026. Cada valor calculado mostra a origem "NBR 6118:2014 <item> (perfil NBR 6118:2026: a conferir, DUVIDAS D-01)" na janela de materiais e no arquivo (`estructo/normas/materiais_6118.py`).
- Resolve com: o Eng. Rodrigo confere os itens na 2026 (vale entrar na lista do E.4, delta 2014→2026).

## D-03 — fck entre 50 e 55 MPa (aberta)
- Data: 05/11/2026. Item: C.4 (achado da revisão independente).
- Pergunta: os itens 8.2.5 (fct,m) e 8.2.8 (Eci) da NBR 6118:2014 dão uma expressão até C50 e outra de C55 a C90. Para 50 < fck < 55 a norma não diz qual usar, e a NBR 8953 só tem classes de 5 em 5 MPa. Vale aceitar fck fora das classes padronizadas?
- Hipótese adotada: rejeitar 50 < fck < 55 como erro de validação ("use C50 ou C55"), em `estructo/modelo/__init__.py` (validar) e `estructo/normas/materiais_6118.py` (FAIXA_INDEFINIDA). Valores intermediários fora dessa faixa (ex.: 32 MPa) continuam aceitos, com a expressão da faixa a que pertencem.
- Resolve com: decisão do Eng. Rodrigo (aceitar só classes da NBR 8953, ou definir um critério para a faixa).
