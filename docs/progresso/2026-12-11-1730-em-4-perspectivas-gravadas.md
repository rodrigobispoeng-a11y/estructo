## 11/12/2026 — EM.4: perspectivas gravadas no arquivo do projeto

- `perspectivas_folha.arquivo_da_figura` guarda cada imagem pela vaga (figura, estilo, pixels) com a chave do modelo;
  `arquivo.salvar` grava as das figuras que ainda existem numa tabela `imagens` (opcional: sem perspectiva, nada
  muda no arquivo; quem não conhece a tabela não a lê; o esquema continua 1) e `abrir` as entrega de volta. Depois de
  reabrir, a figura usa a imagem gravada se a chave for a mesma; modelo mudado renderiza de novo.
- A chave usava o `repr` dos prismas, que muda a cada execução do Python (as `emendas` são um frozenset, ordem pela
  semente do hash): agora os conjuntos entram em ordem. Os prismas do edifício saem uma vez por operação para todas
  as figuras (`memo` em `arquivo_da_figura`; antes um `solidos_do_edificio` + recorte por figura).
- Medida (OBRA-7, sem perfil, 6 figuras na resolução da emissão): Gerar detalhamento › Perspectivas depois de reabrir
  50,8 → 23,8 s, 0 renders; as 6 imagens com os mesmos bytes. Os 24 s que sobram são o recorte dos encontros do
  edifício (`recortar_encontros`), já mais rápido na main (IU.F38) e guardado à parte no EM.5. Arquivo +4,3 MB; salvar
  +0,1 s.
- Teste: `tests/test_em4_perspectivas_gravadas.py` (5 renders antes de salvar, 0 depois de reabrir com os mesmos PNG,
  pilar movido renderiza de novo, figura apagada não volta, a mesma chave em duas execuções com sementes de hash
  diferentes).
