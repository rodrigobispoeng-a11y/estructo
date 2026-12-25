"""Item 8 da revisão de otimização: catálogo de critérios em um arquivo por categoria.

Oráculo: a regra de onde cada grupo da Central mora, escrita aqui à mão (não lida do código), e a contagem de
219 critérios do catálogo antes da divisão (conferida em 24/11/2026 com o `criterios.py` de um arquivo só).
"""
from pathlib import Path

from estructo import criterios as cr
from estructo.criterios import catalogo

ARQUIVO_DO_GRUPO = {
    "Coeficientes de ponderação": "gerais", "Serviço": "gerais", "Cargas": "gerais",
    "Análise global": "analise", "Modelo de grelha": "analise", "Pórtico espacial": "analise",
    "Blocos sobre estacas": "fundacoes", "Sapatas": "fundacoes", "Muros de arrimo": "muros", "Cortinas de estacas": "muros", "Escadas": "escadas",
    "Piscinas": "piscinas",   # PS.1 (28/11/2026)
    "Incêndio": "incendio",   # INC.2 (23/12/2026)
    "Reservatórios": "reservatorios",   # RS.1 (23/12/2026)
    "Pré-moldados": "pre_moldados",   # PRE.3 (24/12/2026)
    "Estrutura metálica": "metalicas",   # MET.21 (25/12/2026)
    "Aparência": "modelagem", "Formas": "modelagem", "Modelagem": "modelagem",
    "Detalhamento": "detalhamento", "Emissão do memorial": "emissao",
    "Custo estimado": "emissao",   # grupo novo de 28/11/2026 (preços do Resumo estrutural)
    "Carbono incorporado": "emissao",   # R.6c (05/12/2026)
    "Avaliação prévia": "emissao",   # FR.9b (06/12/2026, França 9503)
}


def _arquivo_esperado(grupo: str) -> str:
    for prefixo in ("Vigas", "Pilares", "Lajes"):
        if grupo.startswith(prefixo + ":"):
            return prefixo.lower()
    return ARQUIVO_DO_GRUPO[grupo]


def test_cada_criterio_esta_no_arquivo_da_sua_categoria():
    for m in catalogo.ARQUIVOS:
        nome = m.__name__.rsplit(".", 1)[1]
        for d in m.CRITERIOS:
            assert _arquivo_esperado(d.grupo) == nome, (d.chave, d.grupo, nome)
        for chave in m.ELEMENTOS:
            assert chave in {d.chave for d in m.CRITERIOS}, (chave, nome)


def test_catalogo_e_a_soma_dos_arquivos_sem_repeticao():
    soma = [d.chave for m in catalogo.ARQUIVOS for d in m.CRITERIOS]
    assert [d.chave for d in cr.CATALOGO] == soma
    assert len(soma) == len(set(soma))   # nenhuma chave repetida entre arquivos
    assert set(cr.POR_CHAVE) == set(soma)


def test_todo_arquivo_do_catalogo_entra_na_soma():
    pasta = Path(catalogo.__file__).parent
    arquivos = {p.stem for p in pasta.glob("*.py") if p.stem != "__init__"}
    assert arquivos == {m.__name__.rsplit(".", 1)[1] for m in catalogo.ARQUIVOS}


def test_elementos_vem_dos_arquivos():
    assert cr.POR_CHAVE["gama_c"].elementos == ("Gerais", "Vigas", "Pilares", "Lajes", "Fundações")
    assert cr.POR_CHAVE["bitolas_disponiveis"].elementos == ("Armações", "Preferências do usuário")
    assert cr.POR_CHAVE["memorial_nivel"].elementos == ("Emissão",)
