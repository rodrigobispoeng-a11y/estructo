"""Os capítulos do manual e as abas do programa que cada um descreve."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

PASTA = Path(__file__).parent
CAPITULOS = PASTA / "capitulos"
FIGURAS = PASTA / "figuras"


@dataclass(frozen=True)
class Capitulo:
    numero: str                                  # "1", "2"… e "A", "B" nos apêndices
    chave: str                                   # nome do arquivo em `capitulos/` e dos links internos
    titulo: str
    resumo: str
    abas: tuple[tuple[str, ...], ...] = ()       # (etapa, aba) ou (etapa, aba, grupo) do registro de comandos
    pronto: bool = True                          # falso: só o resumo e os comandos, com o aviso de redação

    @property
    def arquivo(self) -> Path:
        return CAPITULOS / f"{self.chave}.md"

    @property
    def nome(self) -> str:
        return f"{'Apêndice ' if self.numero.isalpha() else ''}{self.numero}. {self.titulo}"


def _cap(numero, chave, titulo, resumo, *abas, pronto=True) -> Capitulo:
    return Capitulo(str(numero), chave, titulo, resumo, tuple(tuple(a.split("/")) for a in abas), pronto)


PARTES: tuple[tuple[str, tuple[Capitulo, ...]], ...] = (
    ("Começar", (
        _cap(1, "primeiros_passos", "Primeiros passos", "O que o programa faz, o caminho do projeto e o primeiro arquivo."),
        _cap(2, "tela", "A tela do programa", "Barras, abas, painéis, busca, linha de comando e ajuda.",
             "/Arquivo", "/Barra superior", "/Barra de etapas", "/Linha de contexto", "/Planta", "/Barra de estado"),
        _cap(3, "exemplo_sobrado", "Exemplo guiado: um sobrado", "Do projeto vazio ao relatório do processamento."),
    )),
    ("Modelo", (
        _cap(4, "projeto", "Projeto, edifício e critérios", "Obra, pavimentos, materiais, cobrimentos e critérios.",
             "Projeto/Projeto", "/Modificar | Edifício", "/Modificar | Pavimento", "/Modificar | Material",
             "/Modificar | Seção"),
        _cap(5, "planta", "Trabalhar na planta", "Navegar, capturar pontos, selecionar e modificar.", "Modelo/Modelo"),
        _cap(6, "pilares", "Pilares", "Lançar, variar a seção e dizer onde o pilar nasce e morre.",
             "Modelo/Pilares", "/Modificar | Pilar", "/Modificar | Colocar pilar"),
        _cap(7, "vigas", "Vigas", "Lançar, alinhar, apoiar, articular, furar e carregar.",
             "Modelo/Vigas", "/Modificar | Viga", "/Modificar | Colocar viga"),
        _cap(8, "lajes", "Lajes, escadas e rampas", "Tipos de laje, cargas, aberturas, enchimentos, escadas e rampas.",
             "Modelo/Lajes", "/Modificar | Laje", "/Modificar | Colocar laje"),
        _cap(9, "fundacoes", "Fundações", "Sapatas, blocos sobre estacas, tubulões e radier na planta.",
             "Modelo/Fundações", pronto=False),
        _cap(10, "desenho", "Desenho, anotações e instalações", "Linhas, textos, cotas, símbolos e passagens de instalações.",
             "Modelo/Desenho", "Modelo/Instalações", pronto=False),
        _cap(11, "vistas", "Vista 3D e consultas", "Estilos do 3D, janelas lado a lado, plotagem e consultas.",
             "/Ver", pronto=False),
    )),
    ("Cálculo", (
        _cap(12, "cargas", "Cargas", "Cargas verticais, vento, desaprumo, casos e combinações.", "Cargas/Cargas", pronto=False),
        _cap(13, "analise", "Análise", "Processamento, pórtico, grelhas, esforços e deslocamentos.",
             "Análise/Análise", pronto=False),
        _cap(14, "dimensionamento", "Dimensionamento", "Vigas, pilares, lajes e fundações: resultados e avisos.",
             "Dimensionamento/Vigas", "Dimensionamento/Pilares", "Dimensionamento/Lajes", "Dimensionamento/Fundações",
             "Dimensionamento/Outros", pronto=False),
    )),
    ("Entrega", (
        _cap(15, "armaduras", "Armaduras", "Detalhamento automático e os editores de armadura.", "Armaduras/Armaduras",
             pronto=False),
        _cap(16, "documentacao", "Documentação", "Folhas, plantas de fôrmas, tabelas, emissão e memorial.",
             "Documentação/Documentação", pronto=False),
        _cap(17, "bim", "BIM e troca com outros programas", "IFC, volumetria, compatibilização e outros programas.",
             "BIM/IFC e coordenação", "BIM/Volumetria", "BIM/Tekla", "BIM/TQS", pronto=False),
    )),
    ("Estruturas especiais", (
        _cap(18, "metalica", "Estrutura metálica", "Pórticos, cobertura, fechamento, pisos e escadas de aço.",
             "Modelo/Estrutura metálica", pronto=False),
        _cap(19, "ligacoes", "Ligações e fabricação", "Ligações parafusadas e soldadas, marcas, listas e arquivos de fábrica.",
             "Modelo/Ligações e fabricação", pronto=False),
        _cap(20, "pre_moldado", "Pré-moldado", "Painéis, consolos, ligações e etapas de montagem.",
             "Modelo/Modelo/Pré-moldado", "Modelo/Lajes/Pré-moldados", "Modelo/Vigas/Consolos", pronto=False),
        _cap(21, "geotecnia", "Geotecnia", "Sondagens, contenções e piscinas.",
             "Geotecnia/Contenções", "Geotecnia/Sondagens", "Geotecnia/Piscinas", pronto=False),
        _cap(22, "protensao", "Protensão", "Vigas e lajes protendidas: cabos, perdas e dimensionamento.",
             "Protensão/Vigas protendidas", "Dimensionamento/Protensão", pronto=False),
    )),
    ("Apoio", (
        _cap(23, "calculadoras", "Calculadoras", "Verificação de um elemento isolado, sem montar o edifício.",
             "Ferramentas/Calculadora", pronto=False),
        _cap(24, "ferramentas", "Ferramentas e preferências", "Compactar, versões, bibliotecas, carimbos e preferências.",
             "Ferramentas/Ferramentas", pronto=False),
        _cap("A", "atalhos", "Atalhos e linha de comando", "Todos os atalhos, as abreviaturas e as teclas da planta."),
        _cap("B", "problemas", "Solução de problemas", "As dúvidas e os avisos mais comuns, com o que fazer."),
    )),
)
SUMARIO: tuple[Capitulo, ...] = tuple(c for _parte, capitulos in PARTES for c in capitulos)
# aba que não está em nenhum capítulo (aba nova no ribbon): entra no capítulo da etapa
_DA_ETAPA = {"Projeto": "projeto", "Modelo": "planta", "Cargas": "cargas", "Análise": "analise",
             "Dimensionamento": "dimensionamento", "Armaduras": "armaduras", "Documentação": "documentacao", "BIM": "bim",
             "Geotecnia": "geotecnia", "Protensão": "protensao", "Ferramentas": "ferramentas"}


def capitulo(chave: str) -> Capitulo:
    for c in SUMARIO:
        if c.chave == chave:
            return c
    raise KeyError(f"capítulo inexistente: {chave}")


def capitulo_do_comando(comando) -> Capitulo:
    """O primeiro capítulo que descreve a aba do comando; sem nenhum, o da etapa (ou o da tela, fora das etapas)."""
    lugar = (comando.etapa_nome, comando.aba, comando.grupo)
    for c in SUMARIO:
        if any(lugar[:len(aba)] == aba for aba in c.abas):
            return c
    return capitulo(_DA_ETAPA.get(comando.etapa_nome, "tela"))


def comandos_do_capitulo(c: Capitulo, comandos) -> list:
    """Os comandos da tabela do capítulo, na ordem do registro."""
    return [x for x in comandos
            if any((x.etapa_nome, x.aba, x.grupo)[:len(aba)] == aba for aba in c.abas) or capitulo_do_comando(x) is c]
