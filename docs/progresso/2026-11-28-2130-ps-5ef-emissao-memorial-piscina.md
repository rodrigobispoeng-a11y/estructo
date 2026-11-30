## 28/11/2026 — PS.5e e PS.5f Emissão e memorial da piscina

- PS.5e, `tests/test_piscina_ps5e_emissao.py`: os três detalhes da piscina vão para as folhas.
  - As paredes (pasta Contenções) vão para uma folha de «Armação de fundações».
  - As plantas do fundo vão para uma folha de «Armação de lajes».
  - A montagem cabe sem sobra. A relação do aço das duas folhas, somada N a N, é igual à armação da piscina, e cada
    folha tem o seu resumo.
- PS.5f, `estructo/piscinas/memoria_piscina.py`, que gera a memória da piscina para o memorial:
  - dados de entrada, modelo e combinações;
  - verificações globais: σ máxima × σadm (NBR 6122, 6.2), base sem tração e flutuação;
  - flexão por face: As,nec = máx(ELU; mín; retração) ≤ As,ef (NBR 6118, 17.3.5.2);
  - wk por face (EN 1992-3, tab. 7.105);
  - cortante sem estribo (VRd1, NBR 6118, 19.4.1);
  - a armadura adotada com a massa da NBR 7480.

  A memória fica gravada no detalhe das paredes, em `aplicacao["memoria"]`. `memorias.memoria_do_documento` a lê
  sem refazer as cascas. As plantas do fundo não repetem a piscina.
- Teste `tests/test_piscina_ps5f_memoria.py`, com a massa linear à mão (ø16 1,578 kg/m; ø10 0,617 kg/m) e os números
  do cálculo. O memorial da seleção gera o PDF com a piscina (11 páginas no exemplo).
- O PR #720 (memorial M.1–M.7, aberto) mexe em `memorias.py`. A integração da piscina aqui é um ramo novo de 5 linhas
  em `memoria_do_documento`, para o conflito ser simples.
