"""IFC das outras disciplinas carregados para a compatibilização (thread «Visualizador 3D», pedido do Eng. Rodrigo de
27/11/2026). Sem Qt e sem cálculo.

Cada IFC (arquitetura, hidráulica, sanitário, elétrica…) entra de forma independente, com o seu estilo (cor,
transparência, arestas, visível), e todos aparecem juntos na mesma vista 3D da estrutura, na MESMA origem: as
coordenadas do IFC (convertidas para m) vão direto para o sistema do edifício, sem deslocamento. O arquivo IFC fica
onde está; o projeto guarda o caminho e o estilo. Documentação, fora da assinatura do modelo (D-16).
"""
from __future__ import annotations

from dataclasses import dataclass, field

from estructo.modelo.anotacoes import DISCIPLINAS
from estructo.modelo.elementos import _novo_id

# cor de cada disciplina ao carregar (o usuário troca no estilo): tons claros e distintos do cinza do concreto
COR_DISCIPLINA = {"EST × ARQ": "#D9CBB0", "EST × HID": "#3D8BD9", "EST × SAN": "#8A6E3B", "EST × ELE": "#F2C230",
                  "EST × CLI": "#5FBFB0", "EST × INC": "#D9473D", "EST × FUN": "#9C8F80"}
OPACIDADE_PADRAO = {"EST × ARQ": 0.35}      # a arquitetura envolve a estrutura: transparente para ver dentro


@dataclass
class ModeloIFC:
    caminho: str = ""                 # arquivo .ifc (absoluto, ou relativo à pasta do projeto)
    disciplina: str = DISCIPLINAS[0]
    nome: str = ""                    # vazio = nome do arquivo
    visivel: bool = True
    cor: str = ""                     # #RRGGBB; vazio = cores do próprio IFC
    opacidade: float = 1.0            # 0 (invisível) a 1 (opaco)
    arestas: bool = True              # contorno das arestas vivas (ângulo ≥ 30°)
    id: str = field(default_factory=_novo_id)


def novo_modelo(caminho: str, disciplina: str, nome: str = "") -> ModeloIFC:
    """Modelo recém-carregado com o estilo padrão da disciplina."""
    return ModeloIFC(caminho=caminho, disciplina=disciplina, nome=nome, cor=COR_DISCIPLINA.get(disciplina, ""),
                     opacidade=OPACIDADE_PADRAO.get(disciplina, 1.0))


def _cor_valida(cor) -> bool:
    return (isinstance(cor, str) and len(cor) == 7 and cor[0] == "#"
            and all(c in "0123456789abcdefABCDEF" for c in cor[1:]))


def validar_modelo_ifc(m: ModeloIFC) -> list[str]:
    rotulo = m.nome or m.caminho or "IFC"
    if not isinstance(m.caminho, str) or not m.caminho.strip():
        return ["IFC de disciplina sem arquivo."]
    erros = []
    if m.disciplina not in DISCIPLINAS:
        erros.append(f"{rotulo}: disciplina desconhecida ({m.disciplina}).")
    if not isinstance(m.nome, str):
        erros.append(f"{rotulo}: nome inválido.")
    if m.cor and not _cor_valida(m.cor):
        erros.append(f"{rotulo}: cor inválida ({m.cor}); use #RRGGBB ou vazio.")
    if isinstance(m.opacidade, bool) or not isinstance(m.opacidade, (int, float)) or not 0.0 <= m.opacidade <= 1.0:
        erros.append(f"{rotulo}: opacidade fora de 0 a 1.")
    if not isinstance(m.visivel, bool) or not isinstance(m.arestas, bool):
        erros.append(f"{rotulo}: visível e arestas são sim ou não.")
    return erros
