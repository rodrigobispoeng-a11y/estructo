"""Estilo de visualização do 3D (I.6c e I.6d, pedidos VIS-06 e VIS-07 de 09/11/2026). Sem Qt e sem VTK.

Fica no projeto e vale para todas as vistas 3D:
- cor e transparência por tipo de elemento: valem para todo o modelo, inclusive para os elementos lançados depois;
- estilo da seção cortada pelo plano ou pela caixa de corte: cor de preenchimento, hachura, cor da hachura e
  espaçamento das linhas (em metros do modelo, como o padrão de modelo do Revit: acompanha o zoom).

A cor e a transparência dos elementos escolhidos um a um continuam sendo de cada vista (D-27), na `Cena3D`.
"""
from __future__ import annotations

from dataclasses import dataclass, field

Cor = tuple[float, float, float]

TIPOS_ESTILO = ("Pilar", "Viga", "Laje")
CORES_TIPO: dict[str, Cor] = {"Pilar": (0.765, 0.749, 0.718), "Viga": (0.784, 0.769, 0.737),
                              "Laje": (0.835, 0.824, 0.800)}
HACHURAS = ("Sem hachura", "Diagonal", "Diagonal cruzada", "Horizontal", "Vertical", "Concreto")
OPACIDADE_MINIMA = 0.05        # abaixo disso o elemento sumiria; para tirar da vista existe o Ocultar
ESPACAMENTO_MIN, ESPACAMENTO_MAX = 0.005, 1.0     # m


def _cor(valor) -> Cor:
    return tuple(float(c) for c in valor)


def cor_valida(cor) -> bool:
    try:
        return len(cor) == 3 and all(0.0 <= float(c) <= 1.0 for c in cor)
    except (TypeError, ValueError):
        return False


@dataclass
class EstiloCorte:
    preenchimento: Cor = (0.62, 0.62, 0.62)
    hachura: str = "Diagonal"
    cor_hachura: Cor = (0.22, 0.22, 0.22)
    espacamento: float = 0.05          # m entre as linhas da hachura, no modelo
    contorno: bool = True              # linha escura em volta da seção

    def validar(self) -> list[str]:
        erros = []
        if not cor_valida(self.preenchimento):
            erros.append("Corte: cor de preenchimento inválida (três componentes de 0 a 1).")
        if not cor_valida(self.cor_hachura):
            erros.append("Corte: cor da hachura inválida (três componentes de 0 a 1).")
        if self.hachura not in HACHURAS:
            erros.append(f"Corte: hachura '{self.hachura}' desconhecida.")
        if not (isinstance(self.espacamento, (int, float)) and ESPACAMENTO_MIN <= self.espacamento <= ESPACAMENTO_MAX):
            erros.append(f"Corte: espaçamento da hachura fora de {ESPACAMENTO_MIN * 100:g} a "
                         f"{ESPACAMENTO_MAX * 100:g} cm.")
        return erros


@dataclass
class EstiloVisualizacao:
    cores: dict[str, Cor] = field(default_factory=lambda: dict(CORES_TIPO))
    opacidades: dict[str, float] = field(default_factory=lambda: {t: 1.0 for t in TIPOS_ESTILO})
    corte: EstiloCorte = field(default_factory=EstiloCorte)
    perfis: dict[str, dict] = field(default_factory=dict)   # perfis do usuário (10/11/2026): nome → dados do estilo

    def cor(self, tipo: str) -> Cor:
        return _cor(self.cores.get(tipo, CORES_TIPO.get(tipo, CORES_TIPO["Viga"])))

    def opacidade(self, tipo: str) -> float:
        return float(self.opacidades.get(tipo, 1.0))

    def validar(self) -> list[str]:
        erros = []
        for tipo, cor in self.cores.items():
            if tipo not in TIPOS_ESTILO:
                erros.append(f"Estilo 3D: tipo '{tipo}' desconhecido.")
            elif not cor_valida(cor):
                erros.append(f"Estilo 3D: cor de {tipo} inválida (três componentes de 0 a 1).")
        for tipo, op in self.opacidades.items():
            if tipo not in TIPOS_ESTILO:
                erros.append(f"Estilo 3D: tipo '{tipo}' desconhecido.")
            elif not (isinstance(op, (int, float)) and OPACIDADE_MINIMA <= op <= 1.0):
                erros.append(f"Estilo 3D: opacidade de {tipo} fora de {OPACIDADE_MINIMA:g} a 1.")
        for nome, dados in self.perfis.items():
            if not str(nome).strip() or nome in PERFIS_PRE_DEFINIDOS:
                erros.append(f"Estilo 3D: nome de perfil '{nome}' vazio ou igual a um pré-definido.")
                continue
            try:
                erros += [f"Perfil {nome}: {m}" for m in _construir_estilo(dados).validar()]
            except (TypeError, ValueError) as erro:
                erros.append(f"Perfil {nome}: {erro}")
        return erros + self.corte.validar()


# --- perfis (pedido de 10/11/2026: padrões pré-definidos que o usuário aplica ou personaliza) ---------------------
def _perfil(cores=None, opacidades=None, **corte) -> EstiloVisualizacao:
    e = EstiloVisualizacao()
    e.cores.update(cores or {})
    e.opacidades.update(opacidades or {})
    for chave, valor in corte.items():
        setattr(e.corte, chave, valor)
    return e


PERFIS_PRE_DEFINIDOS: dict[str, EstiloVisualizacao] = {
    "Padrão": EstiloVisualizacao(),
    "Cores por tipo": _perfil({"Pilar": (0.80, 0.33, 0.16), "Viga": (0.20, 0.45, 0.75), "Laje": (0.78, 0.78, 0.72)}),
    "Lajes transparentes": _perfil(opacidades={"Laje": 0.35}),
    "Raio X": _perfil(opacidades={t: 0.35 for t in TIPOS_ESTILO}),
    "Apresentação": _perfil({t: (0.95, 0.95, 0.95) for t in TIPOS_ESTILO}, hachura="Sem hachura",
                            preenchimento=(0.30, 0.30, 0.30)),
}


def dados_do_estilo(estilo: EstiloVisualizacao) -> dict:
    """Cores, opacidades e corte (sem os perfis), no formato do arquivo."""
    from dataclasses import asdict
    dados = asdict(estilo)
    dados.pop("perfis", None)
    return dados


def nomes_dos_perfis(estilo: EstiloVisualizacao) -> list[str]:
    return list(PERFIS_PRE_DEFINIDOS) + sorted(estilo.perfis)


def aplicar_perfil(estilo: EstiloVisualizacao, nome: str) -> EstiloVisualizacao:
    """Estilo novo com cores, opacidades e corte do perfil; os perfis do usuário ficam."""
    import copy
    if nome in PERFIS_PRE_DEFINIDOS:
        novo = copy.deepcopy(PERFIS_PRE_DEFINIDOS[nome])
    elif nome in estilo.perfis:
        novo = _construir_estilo(estilo.perfis[nome])
    else:
        raise KeyError(f"perfil '{nome}' não existe")
    novo.perfis = copy.deepcopy(estilo.perfis)
    return novo


def salvar_perfil(estilo: EstiloVisualizacao, nome: str) -> None:
    """Guarda o estilo atual como perfil do usuário (substitui um de mesmo nome; pré-definido não)."""
    nome = nome.strip()
    if not nome or nome in PERFIS_PRE_DEFINIDOS:
        raise ValueError(f"nome de perfil '{nome}' vazio ou igual a um pré-definido")
    estilo.perfis[nome] = _como_json(dados_do_estilo(estilo))


def _como_json(dados: dict) -> dict:
    """Na forma em que volta do arquivo (tuplas viram listas), para o projeto salvo e relido ser igual."""
    import json
    return json.loads(json.dumps(dados))


def construir_estilo(dados) -> EstiloVisualizacao:
    """Do dicionário gravado no arquivo (as cores voltam como listas no JSON)."""
    try:
        return _construir_estilo(dados)
    except ValueError as erro:          # a leitura do arquivo trata TypeError como arquivo inválido
        raise TypeError(f"estilo_3d: {erro}") from erro


def _construir_estilo(dados) -> EstiloVisualizacao:
    if not isinstance(dados, dict):
        raise TypeError("estilo_3d: esperado objeto")
    corte = dict(dados.get("corte") or {})
    desconhecidos = set(corte) - set(EstiloCorte.__dataclass_fields__)
    desconhecidos |= set(dados) - set(EstiloVisualizacao.__dataclass_fields__)
    if desconhecidos:
        raise TypeError(f"estilo_3d: campos desconhecidos {sorted(desconhecidos)}")
    for chave in ("preenchimento", "cor_hachura"):
        if chave in corte:
            corte[chave] = _cor(corte[chave])
    estilo = EstiloVisualizacao(corte=EstiloCorte(**corte))
    if "cores" in dados:
        estilo.cores = {str(t): _cor(c) for t, c in dict(dados["cores"]).items()}
    if "opacidades" in dados:
        estilo.opacidades = {str(t): float(o) for t, o in dict(dados["opacidades"]).items()}
    if "perfis" in dados:
        perfis = dict(dados["perfis"] or {})
        for nome, d in perfis.items():
            _construir_estilo(d)                       # perfil ilegível: arquivo inválido
        estilo.perfis = {str(n): _como_json(dict(d)) for n, d in perfis.items()}
    return estilo
