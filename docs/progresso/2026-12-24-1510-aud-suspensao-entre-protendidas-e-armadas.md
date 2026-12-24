## 24/12/2026 — AUD: armadura de suspensão entre vigas protendidas e armadas

Leitura linha a linha dos módulos de cálculo (pedido do Eng. Rodrigo de 24/12). Três erros no passo da suspensão das vigas
(NBR 6118, 18.3.6):

- **Protendidas sem suspensão:** elas são calculadas depois das vigas armadas, e a suspensão só rodava antes. A viga armada
  que recebe uma protendida, e a protendida que recebe outra viga, saíam sem grampos e sem aviso. Agora a suspensão roda
  de novo depois das protendidas e acrescenta só o que falta (repetir o cálculo não dobra as peças).
- **Critério sem efeito:** «grampos de suspensão da bitola de menor peso» (D-2002) não chegava ao cálculo. Desligado, que é o
  padrão, nada muda.
- **Aviso perdido:** no global com processos, o aviso da protendida detalhada como armada (D-1542) sumia na troca pelos
  esforços do pórtico.

**Testes:** `tests/test_vigas_suspensao_protendidas_aud.py` (4, conta à mão dos grampos).

**Pendência:** ok visual do Eng. Rodrigo (aparecem grampos onde faltavam).
