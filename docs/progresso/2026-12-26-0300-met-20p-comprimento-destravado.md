## 26/12/2026 — MET.20p: comprimento destravado na flexão dos perfis de aço

- Balanço reto: Cb = 1 no trecho da ponta livre (NBR 8800:2024, 5.4.2.3-b). Antes valia o Cb do diagrama, contra a segurança.
- Pilar partido por viga que não o segura de lado: o Lb da flexão vai até a contenção lateral, com Cb = 1. Antes valia a altura do lance.
- O relatório passa a mostrar esse Lb.
- Testes em `tests/test_verificacao_metalica_met21.py`, com o momento crítico do balanço pela energia (Timoshenko e Gere, 6.3).
- Pendências: D-3509. As barras retas emendadas em linha seguem em outro PR.
