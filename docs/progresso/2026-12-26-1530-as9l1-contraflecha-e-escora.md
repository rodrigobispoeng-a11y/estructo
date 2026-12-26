## 26/12/2026 — AS.9l1: contraflecha e viga mista escorada

**O que mudou**
- Viga de aço e barra com função Barra ou Viga de cobertura têm «Contraflecha», no painel Propriedades. A flecha desconta a parábola dela até a flecha das cargas
  permanentes, sem a fluência (NBR 8800:2024, B.3.2).
- O relatório Perfis de aço sugere a contraflecha de cada viga mista e a adota em todas com um clique, com Ctrl+Z. Na viga sem laje, sugere quando a flecha não
  atende sem ela (D-4121).
- Steel deck: «Vigas escoradas até a cura». Sem a verificação de concretagem, com cp = 1,0 na interação mínima e tudo na seção mista (D-4120).
- Fabricação: a peça com contraflecha tem marca própria, a nota na folha dela e «CF 25» depois da marca nas plantas de montagem. A nota da escora na prancha das vigas
  mistas diz quais vigas são escoradas.
- De partida nada muda: sem escora e sem contraflecha, com as mesmas assinaturas.

**Testes:** `tests/test_contraflecha_e_escora_as9l.py`, com as contas à mão.

**Pendências:** visual aprovado pelo Eng. Rodrigo em 26/12. A pilha do steel deck entra antes. Fila: AS.9i (carga concentrada e punção), AS.9l2 (vibração), AS.9l3 (viga contínua).

Capturas: `docs/capturas/AS.9l-*.png`, por `tools/bench/capturar_as9l.py`.
