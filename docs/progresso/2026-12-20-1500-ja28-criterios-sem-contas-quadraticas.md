## 20/12/2026 — JA.28: Central de critérios sem contas quadráticas na abertura

No notebook (OBRA-7), a Central aberta em «Alterados do padrão» ainda levava ~0,7 s depois do JA.18 e do JA.26. A
obra importada traz muitas sobrescritas (valores por pavimento). Perfil na nuvem com sobrescritas sintéticas
(`tools/bench/medir_criterios_alterados.py`, PAVS=1): ~45 % da abertura em contas de Python que crescem com
685 × nº de sobrescritas (o `any` do filtro, 170 mil passos; as assinaturas por chave) e na lista de critérios
refeita 3 vezes por atualização, com um uuid novo sorteado para cada sobrescrita e logo trocado pelo original.

- `estructo_ui/janelas/criterios.py`: o filtro «Alterados» usa as chaves que têm linha nas tabelas (mais as
  sobrescritas que a tela não mostra); `chaves_alteradas(novos=None)` agrupa as assinaturas por chave numa passada e
  recebe a lista já feita pelo `_atualizar`; `criterios()` cria o `Criterio` já com o id do original.
- `tools/bench/medir_criterios_alterados.py`: roteiro novo (N critérios sobrescritos, PAVS=1 por pavimento, PERFIL=1).

Medidas (nuvem, xvfb, Mod-Padrao, 400 critérios / 744 sobrescritas, 3 pares de processos alternados): cProfile da
abertura 224 mil → 35 mil chamadas (129 → 102 ms com o perfil); construtor P50 main 111–139, novo 72–108 ms. Teste
novo com oráculo da conta direta antiga (filtro e chaves alteradas iguais, ids preservados, uma lista por
atualização: falha na main). Testes da Central (70) passam. Sem mudança de tela.

Pendência: remedir no notebook com a OBRA-7 (o resto é a montagem das 20 linhas no Qt do Windows).
