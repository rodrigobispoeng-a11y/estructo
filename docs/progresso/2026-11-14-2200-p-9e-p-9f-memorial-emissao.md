## 14/11/2026 — P.9e e P.9f Memorial nos critérios e no fluxo de emissão

Pedido do coordenador (14/11/2026 21h05 UTC): seguir com P.9e e P.9f na hipótese provisória, com o formato isolado
para trocar quando vier o modelo do Eng. Rodrigo (D-267).

- P.9e: quatro critérios na categoria Emissão da Central, nos escopos escritório e edifício:
  - `memorial_nivel`: Resumido ou Detalhado; padrão Resumido;
  - `memorial_agrupamento`: por tipo de elemento ou por pavimento; padrão por tipo;
  - `memorial_secoes`: seções do detalhado; padrão todas;
  - `memorial_formato`: só PDF.
- P.9f: o memorial é um item «Memorial de cálculo» da lista de emissão (`emissao.CONTEUDO_MEMORIAL`), do edifício
  ou de um pavimento.
  - Emitir grava o PDF com a revisão desta emissão. Pedido só em DXF, a emissão avisa.
  - As memórias vêm dos documentos do projeto feitos por aplicação (sapata, alavanca, muro), refeitas dos dados
    gravados (`memorias.memorias_do_edificio`).
  - Alterar um desses documentos deixa o memorial «Atualizar», com a descrição «Alterado detalhamento da sapata S1»
    (`invalidacao._marcar_documentacao`).
  - Na janela Emitir, a coluna «Sai como» mostra «Memorial em PDF».
- `estructo/desenho/memorial_pdf.py`: FORMATO PROVISÓRIO, isolado.
  - Segue o essencial do `PADRAO-MEMORIAL-PDF`: capa com identificação e revisões, 1 Síntese das verificações por
    grupo, 2 Hipóteses e pendências, 3 Memória por elemento (só no Detalhado), cabeçalho e rodapé com «X / Y».
  - Usa Helvetica em vez da Arial embutida, com os glifos que faltam trocados.
- Testes: `tests/test_memorial_p9e_p9f.py`. `test_janela_criterios` passou a contar 136 critérios (+4).
- Captura: `docs/capturas/P9f-memorial-pdf.png` (memorial detalhado de uma sapata e um muro, 4 páginas).

Pendências:
- o formato final e a parte descritiva esperam o modelo do Eng. Rodrigo (D-267);
- a Arial embutida;
- a primeira revisão do memorial diz «Emissão inicial da prancha», o texto comum das folhas;
- as verificações chegam com o dimensionamento.
