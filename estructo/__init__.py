"""Estructo: domínio e cálculo. Este pacote não importa Qt."""


def __getattr__(nome: str):
    # versão lida do git na primeira consulta (estructo/versao.py), para "import estructo" não rodar o git
    if nome == "__version__":
        from estructo import versao
        return versao.atual().numero
    raise AttributeError(nome)
