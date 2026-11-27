## 27/11/2026 — VI.1: infraestrutura da validação independente

Thread «Executar a validação independente VI.1», pedido do Eng. Rodrigo de 27/11/2026 («comece pela 2»). Plano em
`docs/validacao/PLANO-VALIDACAO-INDEPENDENTE.md` (aprovado no VI.0, #617), seção 8, passo 2.

O que mudou:
- **Gerador pairwise/t-wise** (`tools/validacao/pairwise.py`, camada C5): determinístico (semente fixa 20261126),
  com restrições declaradas (função dos fatores que lê, descrição gravada na matriz), 3-wise opcional por grupo,
  combinações proibidas só pelas restrições juntas detectadas por busca exaustiva e listadas como impossíveis. Níveis a
  partir do catálogo de critérios pela regra do plano (escolha, sim/não, número mínimo/padrão/máximo). Matriz em JSON
  com ordem fixa, para `docs/validacao/pairwise/<elemento>.json` no VI.5. Medido: 30 fatores de 3 níveis → 24 casos
  (mínimo teórico 9; o plano estima 25 a 45 por elemento); 4 fatores 3×2×2×3 → 9 casos (o mínimo).
- **Hypothesis** (camada C6): perfis em `tests/conftest.py`. «padrao» (suíte e CI do PR): 200 exemplos, sorteio
  derivado do teste, sem banco, sem prazo por exemplo. «longa»: 20 000 exemplos, semente pela linha de comando.
  Marcadores novos no `pytest.ini`: `propriedade` e `norma(norma, item, fronteira=False)`.
- **Rodada longa fora do CI do PR:** workflow `.github/workflows/validacao-longa.yml` (02h de Cuiabá e à mão, runner
  do Predator, só os testes `propriedade` no perfil longa + relatório de cobertura como artefato) e
  `tools/validacao/rodada_longa.cmd [semente]` para rodar à mão (log em `logs/`).
- **Relatório de cobertura normativa** (`tools/validacao/cobertura_normativa.py`, camadas C1 e C9): lê as citações
  «NBR nnnn[:aaaa][,] [item] x.y.z [e tabela n.n]» em `estructo/`, as fichas de `docs/validacao/matriz-normativa/`
  (formato no README da pasta) e o marcador `norma` dos testes (árvore sintática). Primeira saída versionada em
  `docs/validacao/relatorios/cobertura-normativa.md`: 188 itens distintos citados com número (154 da NBR 6118),
  993 citações com item e 626 genéricas; 0 fichas, portanto 188 lacunas. As fichas começam no VI.2.
- **Propriedades-piloto** dos empuxos (muros, plano seção 5): Ka ≤ K0 ≤ Kp; Coulomb com δ = β = θ = 0 igual a
  Rankine; Coulomb vertical com δ = β igual ao Rankine inclinado; Ka não cresce com φ'; E ∝ H²; E com sobrecarga;
  a água não reduz o empuxo total; e as duas implementações independentes do Ka (motor do MuroCalc em graus e
  `estructo.analitico.empuxo_muro` em rad) concordam (N versões, plano C5 item 4).
- `requirements-dev.txt` e `docs/inventario/LICENCAS.md`: hypothesis 6.170.18 (MPL-2.0, só desenvolvimento) e
  sortedcontainers 2.4.0 (Apache-2.0).
- `docs/validacao/LEVANTAMENTO-FONTES.md`: normas disponíveis no escritório (a NBR 8681 é a de 2025, o código cita a
  de 2003), livros não achados nas pastas acessíveis (pedido), programas (adotada a recomendação do plano: FTOOL,
  OpenSees, CAST), edifícios do C10 (escolha do Eng. Rodrigo, para o VI.9).
- D-663 (decidida pelo Eng. Rodrigo em 27/11, «ok»): horário e tamanho da rodada longa e gerador próprio em vez do PICT/allpairspy.

Achado da primeira rodada (C6 funcionando): o `ka_rankine` do motor dos muros perde precisão com φ' → 0 (subtração
cos²β − cos²φ' cancela): φ' = 1,2e-7° dá Ka = 1 em vez de 1 − 4e-9. Erro absoluto abaixo de 1e-7, sem efeito em
projeto. A tolerância das propriedades que usam esse Ka foi fixada em 1e-7 pela análise do arredondamento, com a
nota no teste. Melhoria possível, fora deste item: escrever a raiz como √(sen(φ' − β)·sen(φ' + β)), sem cancelamento.
A rodada longa (perfil «longa», semente 20261126, 6 min no Linux da nuvem, um processo) achou o mesmo cancelamento no
outro extremo, β → φ' (φ' = 16°, β = φ'·(1 − 1e-16)): Rankine 0,96126170 contra 0,96126169 do Coulomb e da forma
com senos (erro 1,1e-8). A propriedade passou a usar a mesma tolerância de 1e-7. O teste do próprio gerador pairwise
leva 4 min dos 6 nessa rodada.
Outro achado, do próprio teste: `estructo.analitico.empuxo_muro` usa ângulos em rad e o motor em graus (a 1ª versão do
teste chamou o K0 com graus; corrigido no teste, o código está certo e documentado).

Testes (só os do item, sem a suíte completa até o ok do Eng. Rodrigo): `tests/test_vi1_pairwise.py`,
`tests/test_vi1_cobertura_normativa.py`, `tests/test_vi1_propriedades_empuxo.py`: 38 passaram. Rodada longa: 6 min no Linux da
nuvem; 1 contraexemplo (o cancelamento acima), corrigida a tolerância e repetida.

Pendências: livros para o VI.2 (Araújo v. 3, Carvalho e Pinheiro v. 2, IBRACON); três edifícios do C10.
