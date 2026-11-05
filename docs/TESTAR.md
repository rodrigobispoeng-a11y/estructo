# Como testar o Estructo no seu PC

## Uma vez só
1. Instalar o [Git](https://git-scm.com/download/win) e o [Python 3.13](https://www.python.org/downloads/) (marcar "Add python.exe to PATH" e manter o "py launcher").
2. Clonar o repositório: `git clone https://github.com/rodrigobispoeng-a11y/estructo.git Estructo_v0.1`.

## A cada etapa
- Dar **duplo clique em `Abrir Estructo.cmd`**. Ele:
  1. baixa a versão mais recente do GitHub (`git pull`), a menos que haja alterações locais;
  2. cria o ambiente `.venv` na primeira vez e reinstala as dependências só quando elas mudam;
  3. roda os testes e avisa em vermelho se algum falhar;
  4. abre o Estructo.
- A versão do código aparece na janela do atalho (ex.: `g00-aceito-3-gab12cd`).

## Voltar para uma versão aceita
No PowerShell, na pasta do Estructo:
- `.\iniciar.ps1 -Versao g00-aceito` (ou outra marca `*-aceito`);
- `.\iniciar.ps1 -Versao main` para voltar à mais recente.

## Registrar o hardware de referência (Predator)
Uma vez no notebook de referência (e de novo se trocar RAM, disco, driver de vídeo ou Windows).
Com o notebook **na tomada** e o monitor que será usado nas medições conectado, no PowerShell
(5.1 ou 7), na pasta do Estructo, depois de abrir o Estructo ao menos uma vez (para existir a `.venv`):
1. `.venv\Scripts\python tools\sistema.py --stdout` e conferir na tela (leva alguns segundos);
2. `.venv\Scripts\python tools\sistema.py` grava `docs\hardware\acer-predator-<modelo>.md`;
3. conferir no arquivo: modelo, Windows, CPU, 16 GB de RAM, RTX 3070 com 8 GB de VRAM, escala
   do monitor e o plano de energia (o ideal é "Alto desempenho" ou o modo Turbo do PredatorSense
   durante as medições);
4. abrir o arquivo e confirmar que não aparece seu nome, o nome do computador nem caminhos
   `C:\Users\...` (o script já remove; é só uma conferência) e enviar o arquivo ao agente
   (ou anexar à conversa) para ele entrar no repositório no próximo commit.

Opções: `--saida arquivo.md` grava em outro lugar; `--nome escritorio-01` escolhe o nome do
arquivo (segunda máquina, sem GPU dedicada, do G14V); `--sem-qt` pula os monitores.

## Roteiro de aceite de cada etapa
Cada item `[validação]` de aceite traz aqui o roteiro: o que clicar e o que conferir.
