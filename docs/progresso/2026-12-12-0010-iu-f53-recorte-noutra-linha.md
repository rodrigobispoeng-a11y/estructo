## 11/12/2026 — IU.F53 recorte dos encontros da edição noutra linha (MS.4b)

- Continuação da MS.4 (modelador sem travar). Depois da IU.F52, o 3D no mover pilar da OBRA-7 era o recorte dos
  encontros dos elementos tocados (`Cena3D.aplicar` → `recortar_encontros(prismas, somente)`, 0,3–0,5 s:
  `recortar` 234 prismas, `marcar_emendas`).
- `Cena3D.recorte_em_segundo_plano` (ligado pela `Vista3D` na tela; fora da tela tudo na hora): os sólidos dos
  elementos da diferença e os vizinhos saem na hora (`por_elemento`, que vale para seleção, caixa e enquadrar); o
  recorte é função só dos prismas (imutáveis) e vai para a linha «recorte-3d». `concluir_recorte` (relógio da vista)
  aplica o que chegou e o renderer refaz os lotes (malhas também noutra linha). Duas edições antes de o recorte chegar
  viram um recorte só com os elementos das duas (o que ainda não começou é cancelado).
- `exibidos` virou propriedade: quem lê (IFC, DXF 3D, interferências, viewer, `carregar_como` da miniatura) espera o
  recorte pendente. A captura espera pelo `RendererVTK.antes_de_colher`.
- Memórias lidas pelas duas linhas com trava: `encontros._ULTIMO`, `recorte_malha._CORTADORES`.
- Teste: a mesma sequência de comandos (com edições antes de o recorte chegar) dá os mesmos prismas exibidos e as
  mesmas malhas que a cena recortando na hora; ler `exibidos` com recorte pendente dá o mesmo que abrir de novo.
- Janela (xvfb, 3D aberto), IU.F52 → IU.F53: `3d.aplicar` no mover pilar 837 → 46 ms; mover pilar 1126 → 962 ms,
  mover viga 719 → 611, lançar pilar 708 → 660, Ctrl+Y 558 → 482. O que sobra no mover pilar: planta 535 ms
  (redesenhar 243), validação 231 ms (consistência das plantas por onde o pilar passa).
