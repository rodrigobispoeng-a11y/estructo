## 24/12/2026 — IU.F164: o 3D em dia ao apagar pilar no canto das vigas

Defeito antigo, achado na PRE.4c: ao apagar um pilar que só tocava o canto fechado de duas vigas, o recorte dele ficava na
viga até a obra ser reaberta.

**Causa:** o recorte estica as vigas até a face de fora do canto em L (`fechar_cantos`), mas a procura dos elementos a refazer
usava a viga sem esticar. O mesmo erro deixava velha a laje ou a viga que só tocava o canto de uma viga desfeito por outra.

**O que mudou**
- `encontros.CantosGuardados`: as vigas esticadas de toda a cena, postas em dia a cada comando só para as que tocam as mudadas. A
  conta de um pavimento vale para todas as repetições dele.
- `Cena3D.aplicar`: o índice dos vizinhos e os alterados usam as vigas esticadas, e as vigas cujo canto mudou entram no recorte.
- O índice nasce com a montagem do 3D noutra linha; antes o 1º comando o montava na linha da tela (~50 ms na OBRA-7).

**Tempo** (nuvem, `Cena3D.aplicar` na linha da tela, antes → depois): OBRA-7, mover ou apagar viga 1–2 → 2–4 ms, pilar igual.
Malha sintética de 144 vigas com 20 repetições: 1 viga 1 → 4 ms, 5 vigas 6 → 11, 20 vigas 27 → 36, 60 vigas 50 → 77.

**Testes:** `tests/test_vizinhos_cantos_iu_f164.py` (área do canto à mão; edições sorteadas iguais a abrir de novo, no núcleo Rust e
no Python). Revisão independente: geometria aprovada; reprovou o tempo com muitas repetições, corrigido (conta única por pavimento).
Sorteio do revisor refeito depois: 8.388 comandos, 0 divergências (antes da correção, 110 obras divergentes em 3.290 comandos).

**Pendências**
- Acima de ~30 vigas mudadas de uma vez num pavimento com 20 repetições a conta passa de 50 ms (já ficava perto antes).
- Empilhado no PRE.4c (#2122): a peça pré-moldada não fecha canto e as peças vizinhas também entram na conta.
- Não medido no notebook. Ok visual do Eng. Rodrigo.
