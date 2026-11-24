## 24/11/2026 10h00 — Revisão de otimização: pilares 3× mais rápidos (memória das integrações da seção)

**Medida que motivou.** No Predator (24/11, `tools/medir_desempenho.py`), o global do edifício-modelo levou 2 614 s,
dos quais 2 343 s (90 %) nos pilares. O perfil de um lance mostrou que 2/3 das integrações da seção
(`integracao.resultantes`) repetiam um plano já integrado: as 13 amostras de t de uma direção θ servem a todo N, e a
direção achada pela busca é recalculada no fim.

**O que mudou.**
- `concreto/secao/integracao.py`: `_geometria(secao)` guarda na seção a escala, os lados de cada anel (sem `np.roll`
  a cada plano), as barras por aço e um dicionário de memória; a chave é a identidade do concreto, dos anéis, das
  barras e o desconto do concreto nas barras (trocar qualquer um zera tudo).
- `concreto/secao/elu.py`: `_ruina(secao, θ, t)` (resultantes do plano de ruína), `_t_para_normal` e `_faixa` usam a
  memória; até 100 000 entradas por seção, depois recomeça.
- Nenhuma conta mudou: mesmos resultados, bit a bit.

**Conferência.** Seis lances do edifício-modelo (P1, P3, P5, P7, P10, P12), dimensionados com o código antigo e o
novo a partir dos mesmos esforços (gravados em arquivo, porque o pórtico varia em 1e-13 de uma execução a outra):
`repr` dos resultados idêntico; tempo de 211,5 s para 68,9 s na nuvem (3,1×).

**Testes.** `tests/test_secao_memoria.py`: igualdade bit a bit com a conta direta (C30 e C70), aproveitamentos com e
sem memória, invalidação ao trocar barras, concreto e anel, limite da memória e integração contra fibras de 2 mm
(oráculo independente). Testes de seção, ELU e pilares passando.

**Pendências.** Medir de novo no Predator depois do merge. O resto do tempo está no custo de cada integração (numpy
em vetores pequenos); próximo passo possível, se ainda for pouco: integração dedicada ao grau 1 ou compilação.
