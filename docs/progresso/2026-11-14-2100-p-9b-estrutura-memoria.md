## 14/11/2026 — P.9b Estrutura comum da memória de cálculo

- `estructo/memoria.py` (domínio, sem Qt):
  - `Memoria` de um elemento: id igual ao da Central de avisos, categoria, pavimento, seções, hipóteses e pendências;
  - seções com blocos tipados, pelo modelo do MuroCalc (`REFERENCIA-MEMORIAIS.md`): parágrafo, aviso, chave e valor,
    fórmulas, tabela e `Verificacao` (solicitante, resistente, unidade, item da norma, situação, combinação e razão);
  - situação por extenso pelo padrão da família, e `pior` escolhe a pior; sem verificação, NÃO VERIFICADO;
  - `limpar` tira as referências internas do texto; `resumo` monta o quadro do memorial resumido;
  - ida e volta em dict/JSON.
- `estructo/aplicacoes/memorias.py`: memória da sapata, da viga alavanca e do trecho de muro com o objeto, os dados, o
  quadro do aço adotado (comprimento total e massa nominal pela NBR 7480) e os avisos. Os três ficam NÃO VERIFICADO,
  com a pendência do dimensionamento escrita, até os esforços chegarem (G04T/G10A, dimensionamento do muro).
- Testes: `tests/test_memoria_p9b.py`. Oráculo da massa da S1 calculado à mão; comprimentos do caso já conferidos em
  `test_aplicacao_sapata`.

Pendências:
- P.9c (memorial resumido em PDF) espera o modelo do Eng. Rodrigo (D-267);
- as verificações da sapata, da alavanca e do muro entram com o dimensionamento;
- vigas, blocos e pilares entregam pela mesma estrutura nas frentes deles.
