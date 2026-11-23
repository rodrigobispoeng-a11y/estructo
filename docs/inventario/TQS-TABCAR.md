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
