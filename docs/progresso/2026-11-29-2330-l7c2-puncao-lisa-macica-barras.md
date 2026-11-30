## 29/11/2026 — L.7c2 punção da laje lisa maciça com ρ pelas barras reais

Thread «Calcular punção da laje lisa com barras reais». Empilhado sobre o PR #830 (L.7c1).

O que mudou:
- `estructo/puncao/do_modelo.py`: `_taxas_pelas_barras` (no lugar de `_taxas_pelo_capitel`) usa a mesma contagem do
  capitel (D-506) também no pilar interno da laje lisa maciça que recebeu o negativo da L.7c1; `positivo_sobre` dá a
  camada de baixo que atravessa o pilar e entra no colapso progressivo do CalcPunc (19.5.4). `processar_pavimento`
  arma uma vez as lajes maciças com pilar candidato sem viga. `PuncaoPilar.origem_taxas` diz de onde vieram as taxas.
- Memória de punção: texto da taxa pela origem e as barras do As,ccp por face.
- Critério `puncao_rho_pelas_barras`: descrição cobre a laje lisa maciça (sem critério novo).
- Hipóteses na D-495.

Resultado (Piso 1 do edifício de teste do TQS): ρ de 0,15 % (mínima) para 0,86 a 1,48 %; d pela bitola real
(ø 16 e ø 20). Colapso progressivo agora verificado: positiva ø 8 c/10 dá 6,03 cm² contra 16,5 a 18,3 cm²
necessários; P7, P8 e P9 «Não atende» até a L.7c3 (barras contra colapso progressivo, D-495 item 4).

Testes: `tests/test_puncao_lisa_macica_l7c2.py` (oráculos à mão) e os arquivos de punção, laje lisa e memória.
Pendências: L.7c3.
