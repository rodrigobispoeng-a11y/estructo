## 16/12/2026 — Sapata: geometria íntegra ao mover

Eng. Rodrigo (16/12, 19h25 Cuiabá): «mover uma sapata ainda causa um bug na geometria da sapata». A SB1 (80/80,
HF=40/H0=30) movida sem o PB1 ficava com a base num lugar e um retângulo do lado do pilar, ligados por uma diagonal.
O caso de 14/12 (IU.F86, «desenho estranho ao mover uma sapata») tinha sido atribuído à placa de vídeo; não era.

Causa: `sapatas.plataforma` limitava a caixa do pilar (± folga) à base com `max`/`min`; com o pilar fora da base a
caixa saía invertida (um canto do lado do pilar, o outro do lado oposto) e a planta e o 3D ligavam a base a ela.

O que mudou:
- `plataforma`: pilar fora da base → None (prisma reto), nunca caixa invertida. Pilar meio dentro: caixa ordenada.
- `comandos.mover`: a sapata pode ficar excêntrica, mas o Mover recusa deixar a base sem cobrir a seção de um pilar
  que nasce nela (sapata movida sem o pilar, ou pilar movido sem a sapata), com «a base da SB1 deixaria de cobrir PB1;
  selecione o pilar e a sapata juntos», como o lançamento. A sapata de obra antiga que já não cobria pode andar.
- Planta: o «/H0=» vem da sapata chanfrada (h0 ≠ h1), não da existência da plataforma.
- Copiar a sapata sozinha já não leva o pilar (cópia sem pilares, prisma reto): conferido em teste.

Testes: `tests/test_sapata_mover_geometria.py` (casos à mão no cabeçalho); `test_sapata_p6i1` passa a mover a S1 com o
P1 (1 m tiraria o pilar da base).

Pendências: girar e espelhar a sapata sozinha não passam pela recusa (a plataforma já não inverte).
