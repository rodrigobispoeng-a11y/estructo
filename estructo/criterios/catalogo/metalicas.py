"""Critérios do catálogo: Estrutura metálica (MET.21, D-3075). Sem Qt."""
from __future__ import annotations

from estructo.aco.materiais import NomesDosAcos
from estructo.criterios.base import _DIM, DefinicaoCriterio

_G = "Estrutura metálica"
_ESC = ("escritório", "edifício")
_ACOS = NomesDosAcos()
SIM, NAO = "Sim", "Não"
EXCENTRICIDADE = "metalicas_excentricidade_no_portico"
VAO_INTEIRO, NAS_PECAS = "Vão inteiro sem travamento", "Travado nas peças que chegam"


def _aco(chave: str, produto: str, padrao: str) -> DefinicaoCriterio:
    return DefinicaoCriterio(chave, f"Metálicas: aço dos {produto}", _G, padrao, 0.0, 0.0, "adimensional", "D-3075", _ESC, _DIM,
                             tipo="escolha", opcoes=_ACOS)


def _numero(chave: str, rotulo: str, padrao: float, minimo: float, maximo: float, item: str) -> DefinicaoCriterio:
    return DefinicaoCriterio(chave, f"Metálicas: {rotulo}", _G, padrao, minimo, maximo, "adimensional", item, _ESC, _DIM)


def _escolha(chave: str, rotulo: str, padrao: str, opcoes: tuple) -> DefinicaoCriterio:
    return DefinicaoCriterio("metalicas_detalhe_" + chave, f"Metálicas: detalhe, {rotulo}", _G, padrao, 0.0, 0.0, "adimensional", "D-3160",
                             _ESC, _DIM, tipo="escolha", opcoes=opcoes)


def _medida(chave: str, rotulo: str, padrao: float, minimo: float, maximo: float) -> DefinicaoCriterio:
    return DefinicaoCriterio("metalicas_detalhe_" + chave, f"Metálicas: detalhe, {rotulo}", _G, padrao, minimo, maximo, "adimensional",
                             "D-3160", _ESC, _DIM)


# AS.2 (D-3491): o prefixo da marca pela função da peça ou da chapa; o que não tem linha própria sai como «outras barras»
PREFIXOS: dict[str, tuple[str, str]] = {
    "pilar": ("pilares", "PL"), "viga": ("vigas", "VG"), "barra": ("outras barras", "BR"), "terca": ("terças", "TR"),
    "viga_cobertura": ("vigas de cobertura", "VC"), "contraventamento": ("contraventamentos", "CV"), "tirante": ("tirantes", "TI"),
    "corrente": ("linhas de corrente", "BR"), "longarina": ("longarinas", "BR"), "montante": ("montantes de fechamento", "BR"),
    "mao_francesa": ("mãos-francesas", "BR"), "tesoura": ("tesouras", "TS"), "pilar_trelicado": ("pilares treliçados", "PT"),
    "conjunto": ("conjuntos só de chapas", "CJ"), "cantoneira": ("cantoneiras de ligação", "CL"),
    "chapa": ("chapas lançadas no modelo", "CH"), "chapa_base": ("chapas de base", "B"),
    "chapa_topo": ("chapas de topo e emendas", "TP"), "chapa_ligacao": ("chapas de ligação", "LT"), "enrijecedor": ("enrijecedores", "ER"),
    "arruela": ("arruelas de chapa", "AR")}


def _prefixo(chave: str, quais: str, padrao: str) -> DefinicaoCriterio:
    return DefinicaoCriterio("metalicas_prefixo_" + chave, f"Metálicas: prefixo da marca, {quais}", _G, padrao, 0.0, 0.0, "adimensional", "D-3491",
                             _ESC, (), tipo="texto")


CRITERIOS: tuple[DefinicaoCriterio, ...] = (
    _aco("metalicas_perfil_w", "perfis W e HP", "ASTM A572 Gr. 50"),
    _aco("metalicas_perfil_u_l", "perfis U e cantoneiras laminados", "ASTM A36"),
    _aco("metalicas_perfil_soldado", "perfis soldados", "ASTM A572 Gr. 50"),
    _aco("metalicas_perfil_tubo", "tubos", "ASTM A500 Gr. B"),
    _aco("metalicas_perfil_redondo", "barras redondas dos tirantes", "ASTM A36"),
    _aco("metalicas_perfil_dobrado", "perfis dobrados", "NBR 6649/6650 CF-26"),
    DefinicaoCriterio("metalicas_travamento_lateral", "Metálicas: travamento lateral das barras", _G, VAO_INTEIRO, 0.0, 0.0, "adimensional",
                      "D-3075 (NBR 8800:2024, 5.4.2)", _ESC, _DIM, tipo="escolha", opcoes=(VAO_INTEIRO, NAS_PECAS)),
    DefinicaoCriterio(EXCENTRICIDADE, "Metálicas: excentricidade das barras deslocadas no pórtico", _G, SIM, 0.0, 0.0,
                      "adimensional", "D-3390", _ESC, _DIM, tipo="escolha", opcoes=(SIM, NAO)),
    _numero("metalicas_gama_peso_proprio", "γ do peso próprio do aço", 1.25, 1.0, 2.0, "NBR 8800:2024, Tabela 1"),
    _numero("metalicas_gama_permanente", "γ das outras permanentes", 1.50, 1.0, 2.0, "NBR 8800:2024, Tabela 1"),
    _numero("metalicas_gama_variavel", "γ das variáveis", 1.50, 1.0, 2.0, "NBR 8800:2024, Tabela 1"),
    _numero("metalicas_gama_vento", "γ do vento", 1.40, 1.0, 2.0, "NBR 8800:2024, Tabela 1"),
    _numero("metalicas_flecha_viga", "flecha das vigas, vão dividido por", 350.0, 100.0, 1000.0, "NBR 8800:2024, Tabela B.1"),
    _numero("metalicas_flecha_cobertura", "flecha das terças e vigas de cobertura, vão dividido por", 250.0, 100.0, 1000.0,
            "NBR 8800:2024, Tabela B.1"),
    # MET.22 (D-3160): as ligações típicas e as bases do detalhe de fabricação, em mm
    _escolha("escala_pilar", "escala dos conjuntos de pilar, a maior", "10", ("5", "10", "15", "20", "25")),
    _escolha("escala_viga", "escala dos conjuntos de viga, a maior", "5", ("5", "10", "15", "20", "25")),
    _escolha("escala_ligacao", "escala dos detalhes de ligação", "10", ("2", "5", "10", "15", "20", "25")),
    _escolha("escala_base", "escala dos detalhes de base", "20", ("5", "10", "15", "20", "25")),
    _escolha("ligacao", "ligação da viga no pilar", "Pela vinculação do modelo",
             ("Pela vinculação do modelo", "Chapa simples na alma", "Chapa de topo")),
    _escolha("aco_chapas", "aço das chapas", "ASTM A36", _ACOS),
    _escolha("classe_parafuso", "parafusos", "ASTM A325", ("ASTM A325", "ASTM A490")),
    _escolha("parafuso", "diâmetro dos parafusos", '3/4"', ('1/2"', '5/8"', '3/4"', '7/8"', '1"', '1 1/4"')),
    _medida("chapa_simples", "espessura da chapa simples (mm)", 9.5, 4.75, 50.0),
    _medida("chapa_topo", "espessura da chapa de topo e das emendas (mm)", 16.0, 6.35, 75.0),
    _medida("folga", "folga entre a viga e a face do apoio (mm)", 10.0, 0.0, 50.0),
    _medida("passo", "distância entre linhas de parafusos (mm)", 75.0, 40.0, 200.0),
    _medida("chapa_base", "espessura da chapa de base (mm)", 25.0, 9.5, 100.0),
    _escolha("chumbador", "diâmetro dos chumbadores", '1"', ('5/8"', '3/4"', '7/8"', '1"', '1 1/4"', '1 1/2"', '2"')),
    _escolha("chumbadores", "chumbadores por base", "4", ("4", "6", "8", "10")),
    _medida("embutimento", "embutimento dos chumbadores (mm)", 500.0, 150.0, 2000.0),
    _medida("grout", "espessura do grout sob a base (mm)", 50.0, 0.0, 100.0),
    _medida("barra_maxima", "maior barra sem emenda (mm)", 12000.0, 3000.0, 24000.0),
    _medida("emenda", "altura da emenda do pilar acima do piso (mm)", 500.0, 0.0, 1500.0),
    *(_prefixo(chave, quais, padrao) for chave, (quais, padrao) in PREFIXOS.items()),
    # MET.22b (D-3400 e D-3401)
    _escolha("no_trelica", "nós das tesouras e dos pilares treliçados", "Barras soldadas nos banzos",
             ("Barras soldadas nos banzos", "Chapa de nó em todos os nós")),
    _escolha("ponto_de_trabalho", "ponto de trabalho do contraventamento sob a viga", "Junto da viga, com a chapa menor",
             ("Junto da viga, com a chapa menor", "No eixo da viga")),                       # MET.22b11 (D-3751)
    _escolha("parafusos_contraventamento", "parafusos em cada ponta do contraventamento", "2", ("2", "3", "4", "5", "6")),
)

ELEMENTOS = {c.chave: ("Metálicas",) for c in CRITERIOS}
