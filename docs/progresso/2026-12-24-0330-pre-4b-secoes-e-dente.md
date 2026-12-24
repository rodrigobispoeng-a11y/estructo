## 24/12/2026 — PRE.4b: seções I, T, L e calha e o dente na ponta da peça

**O que mudou**
- Viga pré-moldada com seção I, T, T invertido, L, L invertido ou calha, e com dente (rebaixo do fundo) em cada ponta. Campos no painel da viga, grupo
  «Peça pré-moldada», com a figura da seção acompanhando os valores; só aparecem as medidas da seção escolhida.
- `estructo/geometria/secoes_pecas.py`: contorno das seções e recorte do dente; área e inércia pelo polígono que já existia.
- Volume e peso da peça pela seção real, com a alma engrossada na ponta do I e o dente.
- Prancha: mesas, alma e degraus nas vistas, com as arestas encobertas tracejadas (`geometria/arestas_peca.py`); corte de cada seção com abas, alma, mesas e
  mísulas cotadas; rebaixo e altura do dente cotados na ponta. O degrau no fundo da viga de altura variável passou a sair tracejado na vista superior.
- Avisos PRE-11 (o cálculo ainda usa o retângulo b × h) e PRE-12 (dente que não cabe). O detalhe de armadura dessas vigas leva a
  tarja «SEÇÃO NÃO CALCULADA».
- Espelhar a viga troca o dente de ponta. No padrão, os campos novos não mudam as assinaturas já gravadas. Decisões na D-2787.

- Dividir e unir vigas levam os dentes certos para cada ponta (regra na D-2787).
- Corrigido um erro herdado da PRE.4a (#2105): o tipo de estrutura entrou no meio da chave da árvore e a janela falhava (`IndexError`) ao apagar, criar ou
  renomear uma viga. Foi para o fim da chave.

**Revisão independente:** a primeira passada reprovou por três pontos (tarja ausente com a seção só numa repetição; unir e dividir vigas perdiam ou
criavam dentes); corrigidos, com teste para cada um. A segunda confirmou
esses três e achou um resto na união (dente do meio da viga sumia sem aviso): agora é recusada, com teste.

**Testes:** `tests/test_secoes_pecas_pre4b.py` (áreas, inércia, volumes e pesos conferidos à mão).

**Pendências**
- O cálculo com a seção real é da PRE.6 e da PRE.11; o 3D com a seção real, da PRE.4c.
- Conferir na PRE.2 de onde o TQS mede o comprimento do dente (D-2787).
- Ok visual do Eng. Rodrigo para a prancha e o painel.
