## 10/12/2026 — Detalhe com objeto repetido não barra mais o detalhamento inteiro

OBRA-7: a positiva do 03-TOPO-FUND2 tinha um objeto de pilar (nível 254) posto duas vezes com o mesmo id; a validação
recusava o comando inteiro do detalhamento («identificador de objeto repetido») e nenhuma viga, laje ou pilar entrava
no projeto (sem folhas na emissão). `aplicacoes.detalhar.ids_unicos`: a cópia ganha outro id antes de aplicar, com
aviso. Teste `tests/test_detalhes_ids_repetidos.py`. Pendência: achar onde a positiva repete a peça do pilar.
