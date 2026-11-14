"""Central de avisos e erros (P.13, regra do Eng. Rodrigo de 13/11/2026 14h22 Cuiabá, para o app todo). Sem Qt.

- **Erro grave** (`ERRO_GRAVE`): consistência que impede o processamento global, como laje sem viga de apoio (C-03) ou
  viga solta no espaço (C-04). O elemento fica lançado, mas o Processar não roda enquanto houver um.
- **Erro** (`ERRO`) e **aviso** (`AVISO`): vêm depois do processamento, numa lista única, a Central, que indica os
  pontos a mudar no projeto. Erro: o resultado não serve como está (viga não dimensionada, taxa de armadura elevada);
  aviso: serve, mas pede atenção (escada fora do conforto).

Formato comum a todas as frentes (`Aviso`): código estável, gravidade, mensagem, elemento (o link: clicar seleciona e
leva a ele), origem (a frente ou etapa que gerou), e, quando houver, planta e ponto para o marcador. Cada frente
entrega a sua lista com `Central.registrar(origem, avisos)`, que troca a lista anterior daquela origem (o processamento
refeito não acumula avisos velhos). O contrato para as frentes está em `docs/interface/CENTRAL-AVISOS.md`.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field

ERRO_GRAVE, ERRO, AVISO = "erro grave", "erro", "aviso"
GRAVIDADES = (ERRO_GRAVE, ERRO, AVISO)          # em ordem: a lista da Central sai nessa ordem

# origens conhecidas (a lista é aberta: uma frente nova usa o nome dela)
CONSISTENCIA, ANALISE, LAJES, VIGAS, PILARES, FUNDACOES, ESCADAS, MUROS = (
    "consistência", "análise", "lajes", "vigas", "pilares", "fundações", "escadas", "muros")


@dataclass(frozen=True)
class Aviso:
    """Uma linha da Central. `elemento_id` None = aviso do edifício (sem link); `pavimento_id` e `ponto` (m, planta)
    dão o marcador na planta, quando a frente sabe onde."""
    codigo: str
    gravidade: str
    mensagem: str
    elemento_id: str | None
    origem: str
    pavimento_id: str | None = None
    ponto: tuple[float, float] | None = None

    def __post_init__(self) -> None:
        if self.gravidade not in GRAVIDADES:
            raise ValueError(f"gravidade desconhecida: {self.gravidade!r} (use {', '.join(GRAVIDADES)})")
        if not self.codigo or not self.mensagem or not self.origem:
            raise ValueError("aviso sem código, mensagem ou origem")

    @property
    def chave(self) -> str:
        """Identidade estável (para lembrar o que o usuário já viu ou marcou como ciente)."""
        return ":".join((self.origem, self.codigo, self.elemento_id or "", self.pavimento_id or ""))

    def para_dicionario(self) -> dict:
        d = asdict(self)
        d["ponto"] = list(self.ponto) if self.ponto is not None else None
        return d

    @staticmethod
    def de_dicionario(d: dict) -> "Aviso":
        campos = {"codigo", "gravidade", "mensagem", "elemento_id", "origem", "pavimento_id", "ponto"}
        if not isinstance(d, dict) or set(d) - campos:
            raise ValueError(f"aviso inválido: {d!r}")
        ponto = d.get("ponto")
        return Aviso(d["codigo"], d["gravidade"], d["mensagem"], d.get("elemento_id"), d["origem"],
                     d.get("pavimento_id"), tuple(ponto) if ponto is not None else None)


def bloqueia_processamento(avisos) -> bool:
    """Há erro grave: o processamento global não roda."""
    return any(a.gravidade == ERRO_GRAVE for a in avisos)


@dataclass
class Central:
    """As listas de avisos por origem; a ordem de exibição é gravidade, origem, código, elemento."""
    por_origem: dict[str, list[Aviso]] = field(default_factory=dict)

    def registrar(self, origem: str, avisos) -> None:
        lista = list(avisos)
        if any(a.origem != origem for a in lista):
            raise ValueError(f"aviso de outra origem registrado como {origem}")
        if lista:
            self.por_origem[origem] = lista
        else:
            self.por_origem.pop(origem, None)

    def limpar(self, origem: str | None = None) -> None:
        if origem is None:
            self.por_origem.clear()
        else:
            self.por_origem.pop(origem, None)

    def avisos(self, gravidade: str | None = None, origem: str | None = None, elemento_id: str | None = None,
               pavimento_id: str | None = None) -> list[Aviso]:
        saida = [a for lista in self.por_origem.values() for a in lista
                 if (gravidade is None or a.gravidade == gravidade) and (origem is None or a.origem == origem)
                 and (elemento_id is None or a.elemento_id == elemento_id)
                 and (pavimento_id is None or a.pavimento_id == pavimento_id)]
        return sorted(saida, key=lambda a: (GRAVIDADES.index(a.gravidade), a.origem, a.codigo, a.elemento_id or ""))

    def contagem(self) -> dict[str, int]:
        todos = self.avisos()
        return {g: sum(a.gravidade == g for a in todos) for g in GRAVIDADES}

    def bloqueia_processamento(self) -> bool:
        return bloqueia_processamento(self.avisos())

    def para_dicionario(self) -> dict:
        return {o: [a.para_dicionario() for a in lista] for o, lista in self.por_origem.items()}

    @staticmethod
    def de_dicionario(d: dict) -> "Central":
        c = Central()
        for origem, lista in (d or {}).items():
            c.registrar(origem, [Aviso.de_dicionario(x) for x in lista])
        return c


def marcadores_da_central(central: "Central", pavimento_ids=None) -> list:
    """P.13b: os erros e avisos da Central com lugar na planta (`pavimento_id` e `ponto`) no formato dos marcadores da
    consistência (`modelo.consistencia_planta.Marcador`: "erro" vermelho, "aviso" âmbar), para a planta e o 3D. Os da
    própria consistência ficam de fora (a planta já os marca pela consistência, J.6). `pavimento_ids` limita às plantas
    de um edifício (None: todas)."""
    from estructo.modelo.consistencia_planta import Marcador
    saida = []
    for a in central.avisos():
        if a.origem == CONSISTENCIA or a.pavimento_id is None or a.ponto is None:
            continue
        if pavimento_ids is not None and a.pavimento_id not in pavimento_ids:
            continue
        saida.append(Marcador(a.codigo, "aviso" if a.gravidade == AVISO else "erro", a.mensagem, a.pavimento_id,
                              (float(a.ponto[0]), float(a.ponto[1])), (a.elemento_id,) if a.elemento_id else ()))
    return saida


# --- conversores das verificações que já existem --------------------------------------------------------------------
def avisos_de_consistencia(edificio) -> list[Aviso]:
    """As regras C-01 a C-11 da planta (`modelo.consistencia_planta`) no formato da Central: o erro da consistência é
    erro grave (bloqueia o processamento); o aviso dela é aviso."""
    from estructo.modelo import consistencia_planta as cp
    saida = []
    for m in cp.ocorrencias(edificio):
        saida.append(Aviso(m.codigo, ERRO_GRAVE if m.severidade == cp.ERRO_C else AVISO, m.mensagem,
                           m.ids[0] if m.ids else None, CONSISTENCIA, m.pavimento_id, tuple(m.ponto)))
    return saida


def avisos_das_escadas(projeto, edificio) -> list[Aviso]:
    """K.10j/P.13 (pedido de 13/11/2026 14h22): escada fora das faixas de conforto dos critérios (Blondel, espelho,
    piso; `modelo.escadas.limites_de_conforto`) vira aviso na Central depois do processamento."""
    from estructo.modelo import escadas as esc
    saida = []
    for pav in edificio.pavimentos:
        for e in pav.escadas:
            try:
                n = esc.numero_de_espelhos(e)
                lim = esc.limites_de_conforto(projeto, edificio, e.id)
            except (TypeError, ValueError, ZeroDivisionError):
                continue
            if n < 2:
                continue
            espelho, piso = float(e.espelho), float(e.piso)
            blondel = 2 * espelho + piso
            fora = []
            if not lim["blondel_min"] - 1e-9 <= blondel <= lim["blondel_max"] + 1e-9:
                fora.append(f"2e + p = {_cm(blondel)} cm (faixa {_cm(lim['blondel_min'])} a {_cm(lim['blondel_max'])})")
            if not lim["espelho_min"] - 1e-9 <= espelho <= lim["espelho_max"] + 1e-9:
                fora.append(f"espelho {_cm(espelho)} cm (faixa {_cm(lim['espelho_min'])} a {_cm(lim['espelho_max'])})")
            if not lim["piso_min"] - 1e-9 <= piso <= lim["piso_max"] + 1e-9:
                fora.append(f"piso {_cm(piso)} cm (faixa {_cm(lim['piso_min'])} a {_cm(lim['piso_max'])})")
            ajuste = esc.ajuste_do_piso(e)               # K.10l: a sobra da linha no primeiro ou último piso
            if ajuste is not None and not lim["piso_min"] - 1e-9 <= ajuste <= lim["piso_max"] + 1e-9:
                fora.append(f"piso de ajuste ({e.ajuste_piso.lower()}) {_cm(ajuste)} cm "
                            f"(faixa {_cm(lim['piso_min'])} a {_cm(lim['piso_max'])})")
            if fora:
                pts = e.pontos if len(e.pontos) == 2 else [(0.0, 0.0), (0.0, 0.0)]
                meio = ((pts[0][0] + pts[1][0]) / 2, (pts[0][1] + pts[1][1]) / 2)
                saida.append(Aviso("ESC-01", AVISO, f"{e.nome} ({pav.nome}) fora do conforto: " + "; ".join(fora) + ".",
                                   e.id, ESCADAS, pav.id, meio))
    return saida


def _cm(v: float) -> str:
    return f"{v * 100:.1f}".replace(".", ",")
