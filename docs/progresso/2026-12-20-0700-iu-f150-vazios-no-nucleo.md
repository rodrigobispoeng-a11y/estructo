## 20/12/2026 — IU.F150: vazios da nervurada copiados no núcleo compilado

Frente do modelador. Depois do IU.F149, a cópia que mais sobrava no apagar viga do LAZER (OBRA-7 importada) era a da
nervura da L407 (1.387 vazios), feita 3 vezes por Delete (ajuste das lajes, «depois» do J.22, `aplicar`); o laço da
`_copia_dos_vazios` (IU.F107) custava 0,72 ms por cópia na nuvem.

**O que mudou:** `nucleo/src/copias.rs::copiar_vazios`, o mesmo laço da referência em Python (memo pelo `id` antes;
`VazioLaje` simples ganha objeto novo pelo `tp_new` do `object` com o mesmo `__dict__`; o resto vai ao
`copy.deepcopy(item, memo)`; a lista nova entra no `memo` antes do laço). `_copia_dos_vazios` usa o núcleo quando ele
tem a função (e a `VazioLaje` não tem `__new__` próprio); sem ele, o laço em Python, que continua sendo a referência.

**Medidas (nuvem):** 0,72 → 0,27 ms por cópia; domínio do apagar V423, A/B × main (com o IU.F149): 19,0 → 13,6 ms.

**Provas:** `tests/test_copia_vazios_nucleo_iu_f150.py` (núcleo × referência em 6 listas sorteadas com vazios simples,
átomos de outros tipos, centro em lista, número do numpy, atributo extra, subclasse, campo faltando, outros objetos,
repetidos e item já no `memo`: mesmos tipos, bits, partilha e `memo`); entra no job «núcleo Rust» do CI.
`tools/bench/copias_iguais_f149.py` × main igual nas 11 obras.

**Pendências:** o notebook pega o núcleo novo pela versão «nucleo-windows» publicada depois da mescla (o atalho
instala); até lá, o laço em Python. Sobra o `ajustar_lajes` (~7 ms na nuvem).
