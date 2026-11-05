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

## Roteiro de aceite de cada etapa
Cada item `[validação]` de aceite traz aqui o roteiro: o que clicar e o que conferir.
