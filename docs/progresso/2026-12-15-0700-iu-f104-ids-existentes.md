## 15/12/2026 — IU.F104: conferência da seleção no redesenho mais leve

Continuação dos cortes do modelador (Eng. Rodrigo, 14/12/2026: metas de desempenho avançadas).

A cada redesenho, `_ids_existentes` junta os ids que a seleção pode guardar (figuras do ativo visíveis, cortes,
desenhos, volumetria, eixos e cargas) para tirar da seleção o que sumiu. Perguntava a visibilidade do modelo de vista a
cada uma das ~3.400 figuras (OBRA-7 LAZER). Agora pergunta uma vez por tipo, e a conta não sai quando a seleção está
vazia (nada a conferir), no redesenho e na troca de cena.

Medida (tempo de parede no programa, OBRA-7 LAZER, mover pilar): 3,9 → 1,8 ms por comando. Testes da planta por
partes, da seleção e do redesenho adiado passam (com `ESTRUCTO_CONFERIR_PLANTA=1`).
