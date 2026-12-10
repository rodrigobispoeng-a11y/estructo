## 10/12/2026 — A1 (revisão do código): rigidez e fatoração uma vez por conjunto de rigidez

Item A1 do relatório «Revisão do código inteiro, etapa 1» (lote 2, aprovado pelo Eng. Rodrigo em 10/12/2026).

O que mudou (`estructo/analitico/solver/nucleo.py`):
- A memória dos elementos (ES.5) tinha a carga na chave: cada caso de carga refazia eixos, rotação, rigidez e condensação
  de todos os elementos, embora sejam os mesmos no conjunto. Agora a geometria (`_geometria`) e a rigidez
  (`_Rigidez`, memória `_MEMORIA_RIGIDEZ`) têm chave sem as cargas; só as cargas nodais equivalentes
  (`_cargas_locais`) e a condensação delas são feitas por caso. As contas são as mesmas, na mesma ordem.
- A fatoração (Cholesky em banda ou SuperLU) fica guardada pela matriz exata (bytes dos valores e índices, BLAKE2b de
  256 bits), até 2 matrizes; o caso seguinte do mesmo conjunto só faz a substituição. Mecanismo não se guarda.

Medido no edifício-modelo (`exemplos/Edificio-exemplo-completo.estr`, nuvem com 4 processadores):
- resultado do pórtico, das vigas e dos pilares IGUAL bit a bit ao da main 59b784b (texto canônico, mesmo SHA-256
  24e72552…, 330 MB);
- `portico_resolvido` (transferência das grelhas + pórtico): 24,1/24,5 s → 19,3/21,6 s.

Testes: `tests/test_solver_memoria_elementos.py` (4 novos: rigidez e fatoração reaproveitadas com resultado bit a bit
igual ao resolvido do zero; flechas 5qL⁴/384EI e PL³/48EI com a fatoração guardada, Timoshenko & Gere; rigidez
diferente não usa a fatoração; limite da memória). `tests/test_flechas_grelha_nl.py`: a geometria guardada não tem mais
as cargas (o vetor de cargas só de leitura passa a ser conferido no elemento). Nenhum oráculo alterado.
