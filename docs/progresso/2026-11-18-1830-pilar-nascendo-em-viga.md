## 18/11/2026 — Pilar nascendo em viga no detalhe (casos de vigas)

- `vigas.processamento.pilares_nascendo` (passo 5c): os pilares que nascem em viga na planta, dentro da largura da
  viga, com as faces em s pela projeção da seção no eixo. Fica em `ArmacaoViga.pilares_nascendo` (`PilarNascendo`).
- `viga_desenho.elevacao`: trecho de pilar de 15 cm acima da viga, com a quebra no alto e o nome (D-410).
- Teste `test_vigas_pilar_nascendo.py` (oráculo à mão: 20 × 30 em x = 2,00 → faces 1,90/2,10; girado 90° →
  1,85/2,15; fora da largura e vinculado no solo não entram; o nome sai no DXF acima da viga).
- Captura: `/mnt/project-files/estructo/fatia-viga-continua/pilar-nascendo/V1-P3.png`.

Pendências: D-410 aguarda o Eng. Rodrigo; variação de seção é o próximo item.
