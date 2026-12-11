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
- Depois da primeira medida, a conta noutra linha passou a começar só depois que o comando termina na tela
  (`Vista3D._iniciar_segundo_plano` num `singleShot(0)`): a linha do recorte disputava o interpretador com a planta
  (`planta.aplicar` 0,20 → 0,54 s quando o recorte rodava junto). O que não começou e é pedido (captura, `exibidos`)
  é feito na hora. Janela: mover pilar 962 → 606 ms, Ctrl+Z 524 → 336, Ctrl+Y 482 → 301, mover viga 611 → 534.
  A parada que sobra logo depois (até 0,65 s no xvfb) é o desenho do VTK em software (`Render` 70–200 ms por quadro).
- IU.F54 (mesmo lote): `consistencia_planta.vigas_soltas` separa o apoio em viga (regras 1 e 3 do C-04, só das
  vigas, guardado por `_apoiadas_em_vigas` pelo valor das vigas) do apoio em pilar; o resultado é o mesmo (o C-04 é
  «nenhum apoio»). Conferido com `igual.py` em OBRA-7, OBRA-3 e uma terceira obra (87 comandos, listas idênticas).
- IU.F54, mais: `protensao_lajes.regiao_do_pavimento(perto=)` junta só as partes (lajes, vigas, pilares) cuja caixa
  chega a 2·FOLGA_REGIAO das caixas das RPUs (a região dentro delas é a mesma); `posicao.ContornosDosPilares.vazios`
  guarda as aberturas e os furos com a caixa de cada um, e `onde_cai` só percorre os lados quando o ponto está na
  caixa (fora dela não é DENTRO). Listas idênticas em OBRA-7, OBRA-2 e numa terceira obra (90 comandos).
