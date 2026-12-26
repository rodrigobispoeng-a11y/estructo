# Dúvidas (um arquivo por dúvida)

Desde 12/11/2026 cada dúvida nova é um arquivo próprio nesta pasta, `D-<número>.md` (por exemplo `D-187.md`), para que
as frentes em paralelo não disputem o topo de `docs/DUVIDAS.md`. As dúvidas registradas até essa data continuam em
`docs/DUVIDAS.md`; responder ou atualizar uma delas é editar a entrada lá, no lugar onde ela está.

## Numeração

Cada frente usa a sua faixa (ver o cabeçalho de `docs/DUVIDAS.md`), então dois PRs não criam o mesmo arquivo. O teste
`tests/test_registros_docs.py` recusa número repetido entre esta pasta e `docs/DUVIDAS.md`.

## Conteúdo

O mesmo formato de antes: título `## D-<n> — <assunto> (<estado>, <data>, <item>)`, data, item, código marcado com a
hipótese, pergunta, hipótese conservadora adotada, lado conservador e estado (aberta / respondida em <data>).
Respondida, a dúvida continua no arquivo dela, com a resposta e a data.
