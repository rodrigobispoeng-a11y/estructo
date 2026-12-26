## 28/11/2026 — U.15d (M.2b): estabilidade global no memorial

### O que mudou

- `memorial_descritivo.estabilidade_global(relatorio)` monta a seção «Estabilidade global» a partir do relatório da
  frente S.11 (`analitico.estabilidade.do_edificio`). A seção traz:
  - o limite de nós fixos;
  - o maior γz das combinações de ELU e a classificação (15.4.2 ou 15.7.2);
  - o maior FAVt;
  - se as ações horizontais entram no dimensionamento;
  - a tabela de γz, α e α1 por caso de vento.
- Sem o relatório (a estabilidade não foi calculada na sessão), a seção traz um aviso e não inventa valores.
- A janela principal guarda o último relatório de cada edifício (`relatorios_estabilidade`).
  `_processamentos_do_memorial` o passa à emissão e ao memorial da seleção.
- Teste com um relatório montado à mão: formatação, classificação e pior FAVt.

### Pendências

- U.15e: corte esquemático como figura no memorial (com as figuras da M.8).
- O relatório de estabilidade vive só na sessão. Guardá-lo no projeto fica com a M.7.
