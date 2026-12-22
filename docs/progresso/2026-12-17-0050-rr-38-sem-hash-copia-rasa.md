## 17/12/2026 — RR.38: caminho incremental sem o hash do caso e cópia rasa direta da barra

Frente «Cortar o tempo do processamento global (8)». Base: RR.37 (#1758, empilhado).

**Causa:** na flecha da 06-LAZER da OBRA-7 (contagem com cProfile), `com_hash` rodava 2 vezes por flecha: uma no
caso da combinação em `_preparar` (o hash de `s0` não entra em conta nenhuma: o texto canônico não leva o hash e o
snapshot final faz o dele em `_com_fatores`) e outra no fim; e as 229 mil cópias da barra com o fator novo passavam
por `copy.copy` (__reduce_ex__ e `_reconstruct`).

**O que mudou:** `_preparar(..., hash_=False)` no caminho incremental (`_resolver_caminho`); `_barra_com_fator` faz o
objeto novo da classe e copia o __dict__ (o mesmo que `copy.copy` faz numa dataclass sem cópia, estado ou slots
próprios, conferido por `_copia_simples`; senão, o `replace`).

**Medidas (nuvem, OBRA-7):** 14 flechas com os hashes iguais aos da main e do global; contagem: `com_hash` 2 → 1 por
flecha, `_barra_com_fator` 3,4 → 2,7 s de cProfile na LAZER. Na medida sem perfil o ganho (~3 %) fica dentro do ruído
da nuvem (A/B alternado da LAZER: 46,4/49,2/46,6 × 47,7/45,2/49,0 s).

**Descartado:** reaproveitar a `_Rigidez` dos elementos trocados entre as etapas: a flecha da LAZER tem só 3 etapas
(`dados_dos_elementos` 3 vezes), e só ~4 mil das 170 mil rigidezes saíam de lá (~0,2 s), contra 130 mil refeitas nas
iterações (`dados_trocando_rigidez`).

**Prova:** `tests/test_copia_barra_rr38.py` (caminho incremental de 5 etapas fissurando, com o hash e o `copy.copy` de
antes: o mesmo `repr`), `test_novos_em_vetores_rr37.py`, `test_flechas_grelha_nl.py`, `test_flechas_remontagem_fl1.py`.
