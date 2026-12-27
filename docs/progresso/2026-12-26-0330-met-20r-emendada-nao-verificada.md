## 26/12/2026 — MET.20r: barra emendada em linha sem pilar na emenda

- A peça sai como não verificada, com o pedido de lançar uma barra só, na Central e no relatório. Nenhuma conta mudou.
- Emenda no pilar, na treliça, sob a terça ou em viga de pilar a pilar segue verificada.
- Testes em `tests/test_verificacao_metalica_met21.py`.
- Pendências: D-3730; a conta da linha inteira é o MET.20q.
- O nó de treliça e a escora só valem como apoio quando algo segura a emenda de lado. As escoras da cobertura das macros não saem mais no aviso.
- Bloqueio: o revisor reprovou nas cinco rodadas; a quarta foi feita sem o ok do Eng. Rodrigo, que liberou a quinta. Todos os achados foram
  corrigidos, com teste; os últimos ficaram sem nova revisão.
- O Eng. Rodrigo liberou a entrada na fila em 26/12/2026, sem nova revisão da última correção.
