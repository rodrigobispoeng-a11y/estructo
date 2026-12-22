## 14/12/2026 — GD.10a folhas de fôrmas e cabos enquanto os processos refazem os textos das lajes

Meta do Eng. Rodrigo (cartão de 14/12/2026 13h10 UTC): «Gerar detalhamento» da OBRA-3 fora do render ≤ 20 s.

Depois do GD.15 (28 s na nuvem, 4 núcleos), a linha da tela ficava parada enquanto os processos refaziam os textos das
lajes (só os cabos rodavam ao lado) e depois montava as folhas de fôrmas sozinha (~10 s). A planta de fôrmas não lê as
plantas de lajes nem os cabos.

O que mudou:
- `detalhar.encomendar_textos`: os processos com as plantas de lajes encomendadas, criados antes por quem chama e
  fechados pelo `otimizar_textos_lajes(encomendados=)`; o executor fica à mão para outra conta.
- `etapas_detalhamento.protensao_no_processo`: os cabos num desses processos (o mesmo edifício de antes, GD.8).
- `gerar_folhas.gerar(so_formas=True)` faz os cortes automáticos e as folhas de fôrmas e devolve `FormasProntas`
  (o edifício volta como estava); `gerar(..., formas=)` entrega essa parte pronta e segue com as outras categorias.
- «Gerar detalhamento»: encomenda os textos e os cabos, monta as fôrmas na tela, recebe textos e cabos, monta o resto.

Resultado (OBRA-3, importada e processada com este código, sem render): 28 → 22,8 s. As 37 folhas, as plantas de
lajes, os cabos, as RPUs e as vigas iguais aos do GD.15 (comparados sem os ids). Teste: `gerar` em duas partes igual
ao de uma vez (folha nova e folha existente).

Falta ~3 s para a meta: as folhas que não são de fôrmas (~5 s) e o pavimento mais lento dos textos.
