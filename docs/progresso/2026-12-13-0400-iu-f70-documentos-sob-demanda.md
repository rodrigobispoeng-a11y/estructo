## 13/12/2026 — IU.F70 (M10): documentos de desenho sob demanda

Frente «Modelador sem travar». Item M10 do 2º diagnóstico de desempenho (RANKING-DESEMPENHO-2026-12-12: «abrir 3,3 s,
72 % é montar e validar os 509 desenhos»). D-1950 reaberta e decidida pelo Eng. Rodrigo (13/12 00h08 UTC): «Sim, sob
demanda». Empilhado no IU.F69 (PR #1522).

## O que mudou

- `estructo/modelo/documentos_sob_demanda.py` (novo, sem Qt): `ListaDocumentos`, uma `list` cujos itens lidos do
  arquivo ficam como `Pendente` (o dicionário lido e o caminho) e só se montam (`documento.de_dict`, que também
  confere) quando pedidos: índice, fatia, percorrer, `in`, `index`, `pop`, `remove`, `sort`, comparação. Cópia rasa,
  cópia profunda e pickle levam os pendentes sem montar; depois da cópia profunda o dicionário é dividido entre as duas
  listas e a montagem copia antes (mudar o documento de uma lista não muda a outra). Trava única: a linha de leitura e
  a tela não montam o mesmo documento duas vezes. Funções que não montam: `itens_crus`, `montado`, `ids_dos_documentos`,
  `campo_do_item`, `documentos_onde` (monta só os que passam no teste), `pendentes_no_projeto`.
- `arquivo_provisorio`: os documentos do edifício viram `ListaDocumentos` na leitura; a forma (lista de objetos)
  continua conferida ao abrir. A cópia de recuperação grava o dicionário lido dos pendentes.
- `arquivo`: a linha do edifício grava o dicionário lido dos pendentes (`_texto`), também sem memorando de textos;
  `aquecer_textos` não monta.
- `modelo.validar`/`conferir_documentos`: só os documentos montados se conferem aqui (os pendentes se conferem ao
  montar); os ids dos documentos das vistas de folha sem montar.
- `comandos.localizar` (conferência dos apoios das escadas) procura o id nos documentos sem montar os outros: era o
  que montava todos ao abrir.
- `perspectivas_folha.imagens_para_gravar` (todo Ctrl+S) monta só as perspectivas.
- Comportamento novo (decisão da D-1950): documento corrompido não recusa mais o arquivo; o erro, com o caminho do
  documento, aparece quando ele é pedido (folha, editor, emissão) e volta a cada pedido.

## Conferência

- `tests/test_documentos_sob_demanda_m10.py` (10 casos). Oráculos: `documento.de_dict` aplicado à mão às linhas do
  SQLite (documentos montados iguais ao caminho antigo, e o mesmo objeto nas leituras seguintes); as linhas do banco
  gravado com tudo montado, linha a linha, contra as do banco gravado sem montar nada e com metade montada; `validar`
  com tudo montado; a mesma operação numa `list` comum. Também: textos do Ctrl+S, cópia de recuperação de volta,
  `localizar`, cópias, pickle, dicionário dividido, documento corrompido abre e acusa ao pedir, forma da lista.
- `tests/test_abrir_sem_bloqueio_m11.py`: o caso da conferência na leitura passa a exigir os documentos pendentes depois
  de ler (D-1950) e a mesma lista de ocorrências antes e depois de montar.
- Testes que citam documentos ou abrem arquivo (≈ 230 arquivos, 4 linhas): verdes depois da correção das perspectivas.
- OBRA-7 (`BOTANIQUE.estr`, gravada antes da versão atual): regravada pela base e regravada de novo sem montar e com
  tudo montado: linhas do banco iguais. Caminho real da janela (abrir, modelador no maior pavimento, Ctrl+S, cópia de
  recuperação, 25 s de interface parada): 509 de 509 documentos continuam pendentes.
- Arquivo gravado por versão anterior: o documento não montado sai como foi lido (sem os campos novos com valor
  padrão); monta igual na próxima abertura. Arquivo gravado por esta versão sai igual byte a byte na linha.

## Medida (nuvem, 4 processadores, OBRA-7)

| | Base (#1522) | IU.F70 |
|---|---|---|
| `arquivo.abrir` sozinho, 3 rodadas | 4,2–4,6 s | 1,6–1,7 s |
| Memória do projeto aberto (RSS depois da coleta) | 460 MB | 353 MB |
| Na janela («Abrir» com andamento, linha de leitura), 3 rodadas | 2,8–3,0 s | 1,2–1,3 s |
| Bloqueios da tela durante a abertura (soma) | 0,97–1,01 s | 0,84–0,89 s |

O tempo total do «Abrir» na nuvem (8,5 s) agora é quase todo o preparo do 3D em Python (`cena3d.preparar` 6,8 s sem
o núcleo Rust neste ambiente), que já corre em segundo plano.

## Pendências

- O `json.loads` da linha do edifício (60 MB, segura o GIL ~0,6 s) continua: tirá-lo pede documentos em linhas
  próprias no arquivo, mudança de formato (ADR-0004), fora desta fatia.
- O dicionário lido ainda ocupa parte dos 353 MB (não medido à parte); guardar o texto de cada documento em vez do dicionário
  pede a mesma mudança de formato.
- Folhas e emissão montam os documentos que pedem (por id, percorrendo a lista até achar); se alguma tela ficar lenta
  na primeira abertura de uma folha, trocar a busca por `documentos_onde`/`ids_dos_documentos`.
