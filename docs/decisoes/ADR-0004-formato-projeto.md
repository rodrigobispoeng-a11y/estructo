# ADR-0004 — Formato do arquivo de projeto
Estado: Aprovado por Eng. Rodrigo em 08/11/2026; extensão `.estr` escolhida em 09/11/2026 (no lugar de `.estructo`) | Proposto em: 08/11/2026 | Gate: G01

## Problema
Hoje o projeto é gravado em JSON provisório (`estructo/modelo/arquivo_provisorio.py`), um arquivo
inteiro reescrito a cada salvamento. Com o modelador (G05A) o projeto passa a ter milhares de
elementos com ID persistente, revisões, diferenças por comando e, depois, resultados de análise
grandes (PLANEJAMENTO 8.2 e 8.4). O formato precisa de:

- gravação atômica e recuperação depois de queda;
- salvar só o que mudou, sem reescrever o edifício;
- revisões e o registro de diferenças, para a invalidação (8.3) e a lista de emissão;
- resultados grandes fora do JSON da interface, em arrays com metadados (8.2);
- migração de esquema testada, sem corrigir em silêncio projeto já emitido (8.4);
- um arquivo único transportável (enviar ao cliente, anexar em e-mail).

## Alternativas consideradas
1. **Pacote SQLite (proposta).** Um arquivo `.estructo` que é um banco SQLite: tabelas de objetos
   (ID, tipo, revisão, dados), revisões, diferenças, critérios e manifesto. Resultados grandes em
   arrays binários (`.npy`) numa pasta de trabalho ao lado, nomeados pelo hash, e copiados para dentro
   do pacote (tabela de blobs) só na emissão ou em "Compactar modelo" (FER-01).
2. **JSON único (atual).** Simples e legível, mas reescreve tudo, não tem transação e não serve a
   arrays grandes.
3. **ZIP de JSONs e arrays.** Transportável, mas gravar uma parte exige reescrever o ZIP; sem
   transação nem consulta.
4. **HDF5 (h5py, BSD).** Ótimo para arrays, fraco para objetos com relações e para gravação
   incremental segura; arquivo corrompido em queda é um risco conhecido.
5. **Banco servidor (PostgreSQL).** Fora do escopo: o Estructo é desktop e local.

## Evidências
- SQLite vem com o Python (`sqlite3`; a versão embutida no Python 3.13 do Windows será registrada no
  H.5), é domínio público e é documentado como formato de arquivo de aplicação (sqlite.org, "SQLite
  As An Application File Format"). A transação do SQLite dá a gravação atômica; o WAL só melhora a
  concorrência; `backup()` cobre "Salvar como".
- `numpy.save` grava arrays com tipo e forma; o hash do conteúdo identifica o resultado (8.3).
- Medição a fazer no H.5: abrir, salvar uma alteração e reabrir um edifício sintético de 10
  pavimentos × 20 pilares × 30 vigas × 15 lajes, com tempos registrados no PROGRESSO.

## Restrições
- Uso comercial fechado: SQLite (domínio público) e numpy (BSD) são compatíveis.
- Windows 11; caminhos com acentos e OneDrive (o escritório trabalha em pastas sincronizadas).
  Com OneDrive o WAL pode ser sincronizado no meio: o arquivo de trabalho fica numa cópia local e o
  salvamento grava o `.estructo` inteiro por `backup()` para um temporário e troca pelo final.
- `estructo/` não importa Qt: a persistência é do domínio. O `QUndoStack` fica na borda (ADR-0002).

## Escolha proposta
Pacote SQLite com:

- **Objetos:** uma linha por elemento físico (`id`, `tipo`, `edificio`, `pavimento`, `revisao`,
  `dados` em JSON validado pelo domínio). Consultas por pavimento e tipo sem ler o edifício.
- **Revisões e diferenças:** cada comando confirmado grava uma diferença (criados, alterados com o
  antes e o depois, apagados). A diferença é a mesma que alimenta planta, 3D e árvore (5.2).
- **Manifesto:** versão de esquema, unidades (ADR-0001), referencial, norma e edição.
- **Resultados:** arrays fora do banco, por hash, com a linha de metadados no banco
  (`ResultManifest`). O 3D e as malhas de exibição são cache local e não vão no arquivo.
- **Migração:** uma função por versão de esquema, com teste de ida e volta. Projeto com emissão
  registrada abre só para leitura numa versão de esquema mais nova até o usuário confirmar a migração.
- **Importação do JSON provisório:** abre e converte, mantendo os IDs.

## Consequências
- O G01 passa a ter dois níveis de teste: domínio em memória e ida e volta pelo arquivo.
- O desfazer não depende do arquivo: vive na memória como lista de diferenças; o arquivo guarda
  as revisões confirmadas.
- Dá para recuperar a sessão depois de uma queda pelo arquivo de trabalho local.

## Condição de revisão
Rever se salvar uma alteração no edifício sintético do H.5 passar de 200 ms no Predator (limite
provisório, não está no PLANEJAMENTO), se o
OneDrive corromper um arquivo nos testes de gravação, ou se a análise exigir arrays que não cabem na
estratégia de pasta ao lado.
