## 16/12/2026 — Sapata: geometria íntegra ao mover

Eng. Rodrigo (16/12, 19h25 Cuiabá): «mover uma sapata ainda causa um bug na geometria da sapata». A SB1 (80/80,
HF=40/H0=30) movida sem o PB1 ficava com a base num lugar e um retângulo do lado do pilar, ligados por uma diagonal.
O caso de 14/12 (IU.F86, «desenho estranho ao mover uma sapata») tinha sido atribuído à placa de vídeo; não era.

Causa: `sapatas.plataforma` limitava a caixa do pilar (± folga) à base com `max`/`min`; com o pilar fora da base a
caixa saía invertida (um canto do lado do pilar, o outro do lado oposto) e a planta e o 3D ligavam a base a ela.

O que mudou:
- `plataforma`: pilar fora da base → None (prisma reto), nunca caixa invertida. Pilar meio dentro: caixa ordenada.
- `comandos.mover` (cartão do Eng. Rodrigo, 16/12 19h49: «Mover e soltar do pilar»): a sapata pode ficar excêntrica
  enquanto a base cobre o pilar; se o pilar sai da base (sapata movida sem ele, ou ele sem a sapata), a sapata se
  solta (sai de `pilares`) e guarda a plataforma que tinha em `Sapata.plataforma_solta` (campo novo), continuando
  chanfrada com a mesma forma. Levada de volta para debaixo de um pilar sem fundação, volta a ser dele. A Central
  avisa «sapata sem pilar». Ctrl+Z devolve o pilar. A sapata de obra antiga que já não cobria continua ligada.
- Planta: o «/H0=» vem da sapata chanfrada (h0 ≠ h1), não da existência da plataforma.
- Copiar a sapata sozinha já não leva o pilar (cópia sem pilares, prisma reto): conferido em teste.

Testes: `tests/test_sapata_mover_geometria.py` (casos à mão no cabeçalho); `test_sapata_p6i1` passa a mover a S1 com o
P1 (1 m soltaria a S1 do pilar). Sapatas, blocos e afins: 797 passando.

Pendências: girar e espelhar a sapata sozinha ainda não a soltam do pilar (a plataforma já não inverte).
