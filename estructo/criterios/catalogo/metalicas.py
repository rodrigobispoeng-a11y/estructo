"""Critérios do catálogo: Estrutura metálica (MET.21, D-3075). Sem Qt."""
from __future__ import annotations

from estructo.aco.materiais import CLASSES, DIAMETROS, DOS_CABOS, PARAFUSOS, NomesDosAcos, NomesDosMeios
from estructo.criterios.base import _DIM, DefinicaoCriterio

_G = "Estrutura metálica"
_ESC = ("escritório", "edifício")
_ACOS = NomesDosAcos()
SEM_PARAFUSO = "Não verificar"
CHAPA_AUTOMATICA = "Automática"
NERVURA_QUANDO_PRECISA, SEM_NERVURA = "Quando a chapa sozinha não passa", "Sem nervura"
NERVURA_CENTRAL, NERVURA_CENTRAL_SEMPRE = "Central, quando a chapa sozinha não passa", "Central, em todos"
ENRIJECER_QUANDO_PRECISA, ENRIJECER_SEMPRE, SEM_ENRIJECEDOR = "Quando a alma ou a mesa não passa", "Em todos", "Sem enrijecedor"
CHAPAS_DO_SUPORTE = tuple((f"{t:.2f} mm".replace(".", ","), t / 1000) for t in (4.75, 6.30, 8.00, 9.50, 12.50, 16.00, 19.00))      # nome, m
SEM_TELHA, TELHA_NA_MESA, TELHA_COM_ANEXO_F = "Não conta", "Segura a mesa de cima", "Segura a mesa de cima e Anexo F na sucção"
SIM, NAO = "Sim", "Não"
EXCENTRICIDADE = "metalicas_excentricidade_no_portico"
TUBO_A_FRIO, TUBO_ALIVIADO = "Formados a frio", "Laminados a quente ou aliviados de tensões"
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
# AS.2z (D-4586): o conjunto em maiúsculas com ponto, PM.1; a peça simples em minúsculas sem ponto, pm1
PREFIXOS: dict[str, tuple[str, str]] = {
    "pilar": ("pilares", "PM."), "viga": ("vigas", "VM."), "barra": ("outras barras", "BR."), "terca": ("terças", "TÇ."),
    "viga_cobertura": ("vigas de cobertura", "VC."), "contraventamento": ("contraventamentos", "CV."), "contraventamento_cobertura": ("contraventamentos da cobertura", "CC."),
    "tirante": ("tirantes", "TI."),
    "corrente": ("linhas de corrente", "CR."), "longarina": ("longarinas", "LG."), "montante": ("montantes de fechamento", "MT."),
    "mao_francesa": ("mãos-francesas", "MF."), "tesoura": ("tesouras", "TS."), "pilar_trelicado": ("pilares treliçados", "PT."),
    "conjunto": ("conjuntos só de chapas", "CJ."), "cantoneira": ("cantoneiras de ligação", "CL."),
    "perfil": ("perfis dos conjuntos soldados", ""),                    # AS.2w (D-4570); vazio: o da peça, em minúsculas e sem ponto
    "chapa": ("chapas lançadas no modelo", "ch"), "chapa_base": ("chapas de base", "b"),
    "chapa_topo": ("chapas de topo e emendas", "tp"), "chapa_ligacao": ("chapas de ligação", "lt"), "enrijecedor": ("enrijecedores", "er"),
    "arruela": ("arruelas de chapa", "ar"), "longarina_escada": ("longarinas de escada", "LE."),
    "travessa_escada": ("travessas de escada", "TE."), "guarda_corpo": ("peças de guarda-corpo", "GC."), "grade": ("grades de piso", "gr"),
    "nervura_piso": ("nervuras de piso", "NV."), "requadro_piso": ("requadros de piso", "RQ."),
    "marinheiro": ("peças de escada marinheiro", "EM."), "barra_chata": ("barras chatas curvadas", "bc"),
    "helicoidal": ("peças de escada helicoidal", "EH."), "madeira": ("pranchas de madeira", "md"),
    "esticador": ("esticadores dos tirantes", "es"), "manilha": ("manilhas dos cabos", "ma"), "laco": ("laços dos cabos, com sapatilho e grampos", "lc")}
# os de antes da AS.2z, que a obra já numerada com eles continua usando
PREFIXOS_ANTIGOS = {"pilar": "PL", "viga": "VG", "barra": "BR", "terca": "TR", "viga_cobertura": "VC", "contraventamento": "CV", "tirante": "TI",
                    "corrente": "BR", "longarina": "BR", "montante": "BR", "mao_francesa": "BR", "tesoura": "TS", "pilar_trelicado": "PT", "conjunto": "CJ",
                    "cantoneira": "CL", "perfil": "PF", "chapa": "CH", "chapa_base": "B", "chapa_topo": "TP", "chapa_ligacao": "LT", "enrijecedor": "ER",
                    "arruela": "AR", "longarina_escada": "LE", "travessa_escada": "TE", "guarda_corpo": "GC", "grade": "GR", "nervura_piso": "NV",
                    "requadro_piso": "RQ", "marinheiro": "EM", "barra_chata": "BC", "helicoidal": "EH", "madeira": "MD", "esticador": "ES", "manilha": "MA",
                    "laco": "LC"}


def _prefixo(chave: str, quais: str, padrao: str) -> DefinicaoCriterio:
    return DefinicaoCriterio("metalicas_prefixo_" + chave, f"Metálicas: prefixo da marca, {quais}", _G, padrao, 0.0, 0.0, "adimensional", "D-3491",
                             _ESC, (), tipo="texto")


CRITERIOS: tuple[DefinicaoCriterio, ...] = (
    _aco("metalicas_perfil_w", "perfis W e HP", "ASTM A572 Gr. 50"),
    _aco("metalicas_perfil_u_l", "perfis U e cantoneiras laminados", "ASTM A36"),
    _aco("metalicas_perfil_soldado", "perfis soldados", "ASTM A572 Gr. 50"),
    _aco("metalicas_perfil_tubo", "tubos", "ASTM A500 Gr. B"),
    _aco("metalicas_perfil_redondo", "barras redondas dos tirantes", "ASTM A36"),
    DefinicaoCriterio("metalicas_perfil_cabo", "Metálicas: classe dos cabos de aço dos tirantes", _G, tuple(DOS_CABOS)[0], 0.0, 0.0, "adimensional",
                      "D-4304", _ESC, _DIM, tipo="escolha", opcoes=tuple(DOS_CABOS)),
    _aco("metalicas_perfil_dobrado", "perfis dobrados", "NBR 6649/6650 CF-26"),
    DefinicaoCriterio("metalicas_tubo_fabricacao", "Metálicas: fabricação dos tubos, para a flambagem", _G, TUBO_A_FRIO, 0.0, 0.0, "adimensional",
                      "D-4420 (NBR 16239:2013, 5.2)", _ESC, _DIM, tipo="escolha", opcoes=(TUBO_A_FRIO, TUBO_ALIVIADO)),
    DefinicaoCriterio("metalicas_travamento_lateral", "Metálicas: travamento lateral das barras", _G, VAO_INTEIRO, 0.0, 0.0, "adimensional",
                      "D-3075 (NBR 8800:2024, 5.4.2)", _ESC, _DIM, tipo="escolha", opcoes=(VAO_INTEIRO, NAS_PECAS)),
    DefinicaoCriterio("metalicas_telha_nas_tercas", "Metálicas: telha como travamento das terças", _G, SEM_TELHA, 0.0, 0.0, "adimensional",
                      "D-3321 (NBR 14762:2010, Anexo F)", _ESC, _DIM, tipo="escolha", opcoes=(SEM_TELHA, TELHA_NA_MESA, TELHA_COM_ANEXO_F)),
    DefinicaoCriterio("metalicas_telha_no_giro", "Metálicas: telha como trava ao giro das terças", _G, NAO, 0.0, 0.0, "adimensional",
                      "D-3903 (EN 1993-1-3:2006, 10.1.5.2)", _ESC, _DIM, tipo="escolha", opcoes=(NAO, SIM)),
    DefinicaoCriterio(EXCENTRICIDADE, "Metálicas: excentricidade das barras deslocadas no pórtico", _G, SIM, 0.0, 0.0,
                      "adimensional", "D-3390", _ESC, _DIM, tipo="escolha", opcoes=(SIM, NAO)),
    _numero("metalicas_gama_peso_proprio", "γ do peso próprio do aço", 1.25, 1.0, 2.0, "NBR 8800:2024, Tabela 1"),
    _numero("metalicas_gama_permanente", "γ das outras permanentes", 1.50, 1.0, 2.0, "NBR 8800:2024, Tabela 1"),
    _numero("metalicas_gama_variavel", "γ das variáveis", 1.50, 1.0, 2.0, "NBR 8800:2024, Tabela 1"),
    _numero("metalicas_gama_vento", "γ do vento", 1.40, 1.0, 2.0, "NBR 8800:2024, Tabela 1"),
    _numero("metalicas_flecha_viga", "flecha das vigas, vão dividido por", 350.0, 100.0, 1000.0, "NBR 8800:2024, Tabela B.1"),
    _numero("metalicas_flecha_cobertura", "flecha das terças e vigas de cobertura, vão dividido por", 250.0, 100.0, 1000.0,
            "NBR 8800:2024, Tabela B.1"),
    _numero("metalicas_movimento_na_borda", "movimento do corrimão ou do alto da parede na borda dos vãos, vão da peça dividido por", 250.0, 50.0, 1000.0, "D-4045"),
    DefinicaoCriterio("metalicas_terca_parafuso", "Metálicas: parafuso das terças com transpasse e dos suportes", _G, '1/2"', 0.0, 0.0, "adimensional",
                      "D-3068", _ESC, _DIM, tipo="escolha", opcoes=(SEM_PARAFUSO, *(nome for nome, _d in DIAMETROS))),
    DefinicaoCriterio("metalicas_terca_parafuso_classe", "Metálicas: classe do parafuso das terças", _G, "ASTM A307", 0.0, 0.0, "adimensional",
                      "D-3068", _ESC, _DIM, tipo="escolha", opcoes=NomesDosMeios(PARAFUSOS, tuple(CLASSES))),
    _numero("metalicas_terca_parafusos_ponta", "parafusos em cada ponta do transpasse", 2.0, 1.0, 6.0, "D-3068"),
    _numero("metalicas_terca_parafusos_suporte", "parafusos da terça em cada suporte", 2.0, 1.0, 6.0, "D-3068"),
    _numero("metalicas_terca_parafuso_borda", "do parafuso à ponta da terça (mm)", 40.0, 15.0, 300.0, "D-3068"),
    DefinicaoCriterio("metalicas_suporte_chapa", "Metálicas: chapa do suporte das terças e longarinas de perfil dobrado", _G, CHAPA_AUTOMATICA, 0.0, 0.0,
                      "adimensional", "D-3324", _ESC, _DIM, tipo="escolha",
                      opcoes=(CHAPA_AUTOMATICA, SEM_PARAFUSO, *(nome for nome, _t in CHAPAS_DO_SUPORTE))),
    DefinicaoCriterio("metalicas_suporte_nervura", "Metálicas: nervura na chapa do suporte das terças e longarinas", _G, NERVURA_QUANDO_PRECISA, 0.0, 0.0,
                      "adimensional", "D-3327", _ESC, _DIM, tipo="escolha", opcoes=(NERVURA_QUANDO_PRECISA, NERVURA_CENTRAL, NERVURA_CENTRAL_SEMPRE, SEM_NERVURA)),
    DefinicaoCriterio("metalicas_terca_i_enrijecedor", "Metálicas: enrijecedor da terça de perfil I em cima da viga", _G, ENRIJECER_QUANDO_PRECISA, 0.0, 0.0,
                      "adimensional", "D-4073", _ESC, _DIM, tipo="escolha", opcoes=(ENRIJECER_QUANDO_PRECISA, ENRIJECER_SEMPRE, SEM_ENRIJECEDOR)),
    _numero("metalicas_suporte_folga", "da viga à terça ou do pilar à longarina, no suporte (mm)", 10.0, 0.0, 100.0, "D-3324"),
    # MET.22 (D-3160): as ligações típicas e as bases do detalhe de fabricação, em mm
    _escolha("escala_pilar", "escala dos conjuntos de pilar, a maior", "10", ("5", "10", "15", "20", "25")),
    _escolha("escala_viga", "escala dos conjuntos de viga, a maior", "5", ("5", "10", "15", "20", "25")),
    _escolha("escala_ligacao", "escala dos detalhes de ligação", "10", ("2", "5", "10", "15", "20", "25")),
    _escolha("escala_base", "escala dos detalhes de base", "20", ("5", "10", "15", "20", "25")),
    _escolha("ligacao", "ligação da viga no pilar", "Pela vinculação do modelo",
             ("Pela vinculação do modelo", "Chapa simples na alma", "Chapa de topo")),
    _escolha("aco_chapas", "aço das chapas", "ASTM A36", _ACOS),
    _escolha("classe_parafuso", "parafusos", "ASTM A325", NomesDosMeios(PARAFUSOS, ("ASTM A325", "ASTM A490"))),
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
    _escolha("esticador", "tirantes de barra redonda", "Com esticador", ("Com esticador", "Sem esticador")),                     # MET.39b (D-4303)
)

ELEMENTOS = {c.chave: ("Metálicas",) for c in CRITERIOS}
