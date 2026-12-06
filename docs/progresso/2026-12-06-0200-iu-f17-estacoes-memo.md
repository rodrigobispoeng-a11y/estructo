## 06/12/2026 — IU.F17 vigas: esforço de cada caso uma vez por estação

Pedido do Eng. Rodrigo (05/12, 18h46 Cuiabá): reduzir o tempo do processamento global. Perfil (py-spy) do global só
com grelhas, pórtico, lajes e vigas no edifício-modelo: depois do pórtico, a troca dos esforços das vigas pelos do
pórtico (`vigas.processamento.trocar_pelo_portico`, D-379) roda na linha principal, e `esforcos_combinados` refazia
o esforço de cada caso na estação para cada combinação que tem o caso.

- `combinacoes.esforcos_combinados(..., memo)`: com o dict de quem chama, o esforço de cada caso (pelo objeto do
  resultado) na estação (barra, x exato em hexadecimal, lado) sai uma vez; a soma das parcelas é a mesma, na mesma
  ordem. Usado em `vigas.leitura.esforco_do_solver`, `combinacoes.envoltoria` e `esforcos_de_pilares`.
- Edifício-modelo, 4 processos: passo das vigas 86 → 59 s; vigas comparadas campo a campo, floats bit a bit
  (iguais); pilares com o MESMO pickle, byte a byte.
- Testes: `tests/test_estacoes_memo_iuf17.py`; leituras das vigas e combinações existentes passam.
