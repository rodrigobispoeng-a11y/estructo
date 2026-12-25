## 24/12/2026 — VI.10e8: patamar sustentado só pelos lances armado junto com a escada

- O patamar de escada que só os lances sustentam (L101 e L2 do tipo na OBRA-7) sai armado, num detalhe só com os dois lances: planta com os nomes das peças, as duas
  plantas do patamar, os dois cortes e as seções (D-3000). Decisão do Eng. Rodrigo em 25/12/2026.
- O cálculo em cascas aceita patamar com espessura própria e lances de larguras diferentes (D-3001), conferido com pórtico de barras.
- Os apoios das pontas de fora são os lançados ou, sem eles, a viga ou a laje do piso achada no modelo (D-3002).
- O detalhe avisa o empuxo horizontal nas pontas (D-3003).
- A importação completa o patamar que vem do LDF com três vértices (D-3004).
- Relatórios, memorial, IFC, 3D, conferência da fôrma com a armação e folhas desatualizadas tratam o conjunto como um detalhe dos três elementos. No 3D, o estribo
  do fim do lance corre até 6 cm (eram 3) para não cruzar a armadura do patamar.
- OBRA-7: os nove conjuntos passam na resistência com as espessuras lançadas. O L101 fica com flecha de 3,18 cm, acima do limite de 2,51 cm (aviso).
- Revisão independente: reprovou a primeira versão. Corrigidos, com teste: começo das barras curtas de cima no topo dos lances (o corte é fração do vão calculado, n − 1
  pisos); lance mais largo que o patamar, carga linear ou concentrada nele, sobra sem apoio e lance entre dois patamares soltos deixam de passar calados; o conjunto que
  não fecha devolve os lances aos detalhes deles; os detalhes antigos dos lances saem quando entra o do conjunto.
  Segunda rodada: os sete resolvidos; o lance mais estreito que o patamar passou a ser recusado, com teste.
- As escadas em U lançadas inteiras não mudam na armação; no 3D os estribos das pontas dos lances mudam de lugar (até 6 cm), sem choques.
- Testes: `tests/test_escada_com_patamar_vi10e8.py` e `tests/test_escada_com_patamar_modelo_vi10e8.py`.
- Captura: `docs/capturas/VI10e8-patamar-com-a-escada.png`; roteiro: `tools/bench/capturar_vi10e8.py`.
- Pendências menores: no 3D, estribo com 13 mm de cobrimento no encontro quando o patamar é bem mais espesso que o lance (h 12 e 20), e encontros das duas direções
  no patamar do L com espessuras diferentes.
- Pendências: empuxo no pórtico (D-3003); reações do conjunto nas vigas quando os lances são de plantas diferentes (D-3005, VI.10e11).
