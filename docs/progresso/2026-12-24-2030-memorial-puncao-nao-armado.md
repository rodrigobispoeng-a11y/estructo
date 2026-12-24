## 24/12/2026 — AUD: memorial da punção do pilar com vigas nas duas direções

- Erro: com vigas chegando nas duas direções a punção é só informativa (D-491, D54 do CalcPunc) e o pilar «Atende», mas o memorial
  escrevia «NÃO ATENDE» quando τSd passava de τRd1 ou τRd2 e levava a reprovação para a síntese.
- Correção em `puncao/memoria_puncao.py`: nesses pilares o que passa do limite sai como ressalva, com os números à vista. O γf do
  colapso progressivo sai do critério (`gama_f_colapso`), não mais escrito «1,2» fixo.
- Nenhum resultado muda. Reemitir o memorial das obras em que um pilar assim saiu com «NÃO ATENDE».
- Teste: `test_memorial_do_pilar_com_vigas_nas_duas_direcoes_nao_reprova`.
