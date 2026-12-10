## 10/12/2026 — Memória dos pilares: a seção não leva o cache da integração no pickle

Achado do M5c (#1254): na OBRA-4 (pilares com a 2ª ordem forçada, 3 processos) o processo principal passava de 10 GB
perto do fim dos lances e a nuvem (15 GB) matava a rodada, também na main.

Causa: `integracao._geometria` guarda na própria seção (`_geometria_integracao`) os dados fixos e a memória dos planos
de ruína (até 100 mil entradas, ~25 MB). Cada `ResultadoPilar` devolvido por um processo de trabalho vinha com as suas
seções e esse cache dentro do pickle; no processo principal ele nem servia (a chave é pela identidade dos objetos, que
muda ao desserializar).

Correção (`concreto/secao/geometria.py`): `SecaoConcreto.__getstate__` deixa o cache de fora. A seção recalcula os
mesmos dados quando precisa; nenhuma conta muda.

Medido:
- OBRA-4, mesma rodada: o processo principal chega no máximo a 2,5 GB (antes 4 GB no lance 239 e > 10 GB perto do fim,
  morto por falta de memória); a rodada termina na nuvem, pilares 858 s.
- Edifício-modelo, global com 2 processos, as duas rodadas ao mesmo tempo contra a main 8742842: texto do global IGUAL
  (endereços normalizados); pilares 170 → 152 s (menos dados indo e voltando dos processos).

Teste: `tests/test_secao_pickle_sem_cache.py` (pickle do tamanho de uma seção nova depois de muitas integrações;
resultantes da seção desserializada iguais bit a bit às da original e às de uma seção nova).
