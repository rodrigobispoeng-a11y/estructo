## 15/12/2026 — RR.8: protendidas da planta refeita calculadas uma vez no global

No global com processos, a planta com pilar nascendo em viga refaz a grelha com o pórtico (S.13c) e calculava as
vigas protendidas duas vezes no processo principal: na grelha sem o pórtico (conta jogada fora) e na refeita. Agora a
1ª conta fica adiada; a planta que não refizer (sem pórtico ou com falha) faz a conta na grelha que ficou, como antes.

- OBRA-3 (nuvem, 4 CPUs, núcleo Rust, sem perfilador): protendidas no principal 16,6 → 9,5 s; global 133,2/135,1 →
  127,1/131,5 s (main já com RR.7). Vigas processadas iguais às da main nas 93 vigas (`tools/bench/global_assinatura.py`).
- Teste: `tests/test_rr8_protendidas_adiadas.py` (uma conta por planta, na grelha que fica; o caminho sem refazer).
