"""Critérios do catálogo: Estrutura metálica (MET.21, D-3075). Sem Qt."""
from __future__ import annotations

from estructo.aco.materiais import ACOS, CLASSES, DIAMETROS
from estructo.criterios.base import _DIM, DefinicaoCriterio

_G = "Estrutura metálica"
_ESC = ("escritório", "edifício")
_ACOS = tuple(a.nome for a in ACOS)
SEM_PARAFUSO = "Não verificar"
CHAPA_AUTOMATICA = "Automática"
CHAPAS_DO_SUPORTE = tuple((f"{t:.2f} mm".replace(".", ","), t / 1000) for t in (4.75, 6.30, 8.00, 9.50, 12.50, 16.00, 19.00))      # nome, m
SEM_TELHA, TELHA_NA_MESA, TELHA_COM_ANEXO_F = "Não conta", "Segura a mesa de cima", "Segura a mesa de cima e Anexo F na sucção"
VAO_INTEIRO, NAS_PECAS = "Vão inteiro sem travamento", "Travado nas peças que chegam"


def _aco(chave: str, produto: str, padrao: str) -> DefinicaoCriterio:
    return DefinicaoCriterio(chave, f"Metálicas: aço dos {produto}", _G, padrao, 0.0, 0.0, "adimensional", "D-3075", _ESC, _DIM,
                             tipo="escolha", opcoes=_ACOS)


def _numero(chave: str, rotulo: str, padrao: float, minimo: float, maximo: float, item: str) -> DefinicaoCriterio:
    return DefinicaoCriterio(chave, f"Metálicas: {rotulo}", _G, padrao, minimo, maximo, "adimensional", item, _ESC, _DIM)


CRITERIOS: tuple[DefinicaoCriterio, ...] = (
    _aco("metalicas_perfil_w", "perfis W e HP", "ASTM A572 Gr. 50"),
    _aco("metalicas_perfil_u_l", "perfis U e cantoneiras laminados", "ASTM A36"),
    _aco("metalicas_perfil_soldado", "perfis soldados", "ASTM A572 Gr. 50"),
    _aco("metalicas_perfil_tubo", "tubos", "ASTM A500 Gr. B"),
    _aco("metalicas_perfil_dobrado", "perfis dobrados", "NBR 6649/6650 CF-26"),
    DefinicaoCriterio("metalicas_travamento_lateral", "Metálicas: travamento lateral das barras", _G, VAO_INTEIRO, 0.0, 0.0, "adimensional",
                      "D-3075 (NBR 8800:2024, 5.4.2)", _ESC, _DIM, tipo="escolha", opcoes=(VAO_INTEIRO, NAS_PECAS)),
    DefinicaoCriterio("metalicas_telha_nas_tercas", "Metálicas: telha como travamento das terças", _G, SEM_TELHA, 0.0, 0.0, "adimensional",
                      "D-3321 (NBR 14762:2010, Anexo F)", _ESC, _DIM, tipo="escolha", opcoes=(SEM_TELHA, TELHA_NA_MESA, TELHA_COM_ANEXO_F)),
    _numero("metalicas_gama_peso_proprio", "γ do peso próprio do aço", 1.25, 1.0, 2.0, "NBR 8800:2024, Tabela 1"),
    _numero("metalicas_gama_permanente", "γ das outras permanentes", 1.50, 1.0, 2.0, "NBR 8800:2024, Tabela 1"),
    _numero("metalicas_gama_variavel", "γ das variáveis", 1.50, 1.0, 2.0, "NBR 8800:2024, Tabela 1"),
    _numero("metalicas_gama_vento", "γ do vento", 1.40, 1.0, 2.0, "NBR 8800:2024, Tabela 1"),
    _numero("metalicas_flecha_viga", "flecha das vigas, vão dividido por", 350.0, 100.0, 1000.0, "NBR 8800:2024, Tabela B.1"),
    _numero("metalicas_flecha_cobertura", "flecha das terças e vigas de cobertura, vão dividido por", 250.0, 100.0, 1000.0,
            "NBR 8800:2024, Tabela B.1"),
    DefinicaoCriterio("metalicas_terca_parafuso", "Metálicas: parafuso das terças com transpasse e dos suportes", _G, '1/2"', 0.0, 0.0, "adimensional",
                      "D-3068", _ESC, _DIM, tipo="escolha", opcoes=(SEM_PARAFUSO, *(nome for nome, _d in DIAMETROS))),
    DefinicaoCriterio("metalicas_terca_parafuso_classe", "Metálicas: classe do parafuso das terças", _G, "ASTM A307", 0.0, 0.0, "adimensional",
                      "D-3068", _ESC, _DIM, tipo="escolha", opcoes=tuple(CLASSES)),
    _numero("metalicas_terca_parafusos_ponta", "parafusos em cada ponta do transpasse", 2.0, 1.0, 6.0, "D-3068"),
    _numero("metalicas_terca_parafusos_suporte", "parafusos da terça em cada suporte", 2.0, 1.0, 6.0, "D-3068"),
    _numero("metalicas_terca_parafuso_borda", "do parafuso à ponta da terça (mm)", 40.0, 15.0, 300.0, "D-3068"),
    DefinicaoCriterio("metalicas_suporte_chapa", "Metálicas: chapa do suporte das terças de perfil dobrado", _G, CHAPA_AUTOMATICA, 0.0, 0.0,
                      "adimensional", "D-3324", _ESC, _DIM, tipo="escolha",
                      opcoes=(CHAPA_AUTOMATICA, SEM_PARAFUSO, *(nome for nome, _t in CHAPAS_DO_SUPORTE))),
    _numero("metalicas_suporte_folga", "da viga à terça, no suporte (mm)", 10.0, 0.0, 100.0, "D-3324"),
)

ELEMENTOS = {c.chave: ("Metálicas",) for c in CRITERIOS}
