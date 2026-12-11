# TQS — pasta do edifício: listagem da planta e TABCAR.DAT (T.1, 22/11/2026)

Estudado em dois edifícios da V22 (Mod-Padrão e um edifício real do escritório; os arquivos ficam fora do
repositório). Leitura liberada pelo Eng. Rodrigo em 22/11/2026 (CLAUDE.md); só leitura, nunca gravar na pasta do TQS.

## Pasta
- Raiz: `EDIFICIO.DAT` (binário, não usado), `TABCAR.DAT` (tabela de cargas, abaixo), uma subpasta por planta.
- Subpasta da planta: `<planta>.LDF` (geometria e cargas, texto, leitor `estructo/tqs/ldf.py`) e `<planta>.LST`
  (listagem, texto).

## `<planta>.LST` (texto, ISO-8859-1)
- Cabeçalho com campos `Edifício ....: <nome>`, `Planta ....: <nome>`, título; o campo exige pontos (a linha
  «Planta lida do edifício» não é campo).
- «Definição de Pisos»: linhas `piso  título  cota  pé-direito` (m). Usada em D-520.
- «Tipos de cargas»: linhas `nome  permanente  acidental  tf/m[2|3]  descrição`. Usada em D-521.

## `TABCAR.DAT` (binário)
- Registros de 128 bytes; os dois primeiros são cabeçalho (contagens).
- +0 int16 LE: tipo (0 por área tf/m²; 1 alvenaria tf/m² de parede, vezes a altura no LDF; 2 parapeito;
  3 concentrada tf; 255 separador).
- +2 nome, 10 bytes ASCII terminado em zero; +12 descrição, 40 bytes ISO-8859-1; +52 float32 LE permanente e acidental.
- O mesmo nome aparece em mais de um bloco (tabela do edifício e cópia da geral): fica o primeiro, aviso se diferir.
- Conferência: as cargas por nome avaliadas com a tabela batem com o caso 1 do próprio LDF; e com a tabela da listagem.

Testes com arquivos sintéticos em `tests/test_tqs_edificio_pasta.py`.

## Outros arquivos vistos no T.1b (23/11/2026)
- `MODELPAVX.DAT` (raiz, XML): modelo de cada pavimento (`m_nompav`, `m_inclinado`, `m_edifpaxlis` com `m_dfspiso`).
  Nos dois edifícios do T.1b só trazia o piso 0. (12/12/2026, D-2017) É a lista dos pisos auxiliares: item 0 = o piso,
  item k = desnível do PAX k em m, positivo para baixo. Conferido na OBRA-4 (lazer: PAX 1 0,45 m = nós do .POR a 2,56 m;
  PAX 2 1,555 m = «Cota Z» do patamar no ESCADAS.DAT; tipo 1 1,71 m; reserva 1,80 m). O arquivo guarda também plantas
  que já não existem (nomes antigos): vale o nome da subpasta. Lido em `edificio_pasta.ler_pisos_auxiliares`.
- `ESPACIAL/<edifício>.E3D` (binário): modelo 3D. Cada peça tem n vértices (int32 n, depois n x, n y e n z em
  float64, cm) seguida do nome (`L1`, `V5`...) e do piso (`Tipo-001`). Usado só para conferir a cota do patamar do
  Mod-Padrão (z = 160 cm no Tipo de 300 cm).
- LDF, eixo de viga: `FIC a b` no começo; nó com `PF b0 b1 b h ang` (pilar fictício) e `DFS x` (desnível do topo no
  nó, cm); nó repetido com dois sufixos (`3RP301 3RV303`) = trecho nulo, sem seção em DIMENSOES.
