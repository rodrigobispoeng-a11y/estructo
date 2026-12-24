## 24/12/2026 — VI.12 TR.1 a TR.3: temperatura e retração dos pavimentos no pórtico, na grelha e na ponte

- **Solver:** `contrato.DeformacaoImposta` (alongamento e curvatura livres da barra) com as forças de engastamento equivalentes; sem
  deformação imposta, o texto e o hash dos modelos não mudam.
- **Modelo:** `Pavimento.temperatura`, `temperatura_2` e `retracao`, vazios por padrão; 7 critérios novos (γ, ψ e α).
- **Análise:** `analitico/temperatura.py` põe os casos nas vigas do pórtico e nas barras da grelha (D-2741); combinações como o TQS (D-2742).
- **Ponte:** importação do .POR e do CARRPOR; na ida, a operação `acoes_indiretas` do montador. A operação ainda NÃO foi executada no
  TQS: a sonda foi montada pelo roteiro anterior, com as mesmas chamadas.
- **Achado dos testes:** a faixa de laje do pilar solto ficava fria e prendia a dilatação do piso (alongamento de 4 % do livre).
- **Comparação com o TQS V25 (EST-TEMP-SONDA):** 390 linhas dentro e 2 fora, do equilíbrio do peso próprio (D-2741); esforços 180/180, reações 48/48.
- **Revisão independente:** reprovou por três consumidores (planta de cargas com as duas temperaturas na mesma chave, flecha só com a
  primeira quase permanente, muro integrado que parava); corrigidos, com teste. Achados menores em D-2741.
- **Pendências:** campos na janela do edifício (TR.4, com ok visual); montagem pelo `acoes_indiretas` no TQS, junto da rodada do NLFG.
