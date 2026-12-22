"""Paredes pré-definidas para a carga linear (frente de cargas, 22/11/2026, pedido do Eng. Rodrigo; D-463).

O usuário escolhe a parede e informa só a altura; a carga linear sai de peso × altura:

    q (kN/m) = γ_parede (kN/m²) × h (m)

Pesos por área de parede da NBR 6120:2019 (tabela de pesos de alvenarias, Tabela 2, coluna de 2 cm de revestimento por
face). Simplificação do escritório (22/11/2026): só paredes de 14 cm e 19 cm, cerâmicas ou de concreto, com 2 cm de
revestimento em cada lado, e PIOR CASO: linhas de alvenaria ESTRUTURAL (decisão do Eng. Rodrigo, D-463). Os valores são
citados pelo número (não se reproduz o texto da norma):

- bloco cerâmico 14 cm → 2,7 kN/m² (vazado com paredes maciças, o maior dos cerâmicos de 14 cm);
- bloco cerâmico 19 cm → 3,1 kN/m² (vazado com paredes vazadas, único cerâmico estrutural de 19 cm);
- bloco de concreto vazado, classes A e B: 14 cm → 2,7 kN/m²; 19 cm → 3,4 kN/m².

Acrescentados no mesmo dia (pedido do Eng. Rodrigo): NBR 6120:2019, Tabela 3 (divisórias e caixilhos): drywall
0,5 kN/m²; caixilho de alumínio 0,2, de ferro 0,3 e de piso a piso (h ≤ 4,0 m) 0,5 kN/m²; e o parapeito, em bloco de
concreto de 19 cm (3,4 kN/m², Tabela 2) com altura padrão de 1,10 m.

A carga lançada guarda a escolha em `origem` ({"alvenaria": código, "altura": m, "peso": kN/m², "fonte": ...}), para
a janela reabrir com a mesma parede e a mesma altura; mudar esta tabela depois não muda a carga já lançada.

CT.1 (22/12/2026): as paredes do catálogo de cargas por código (TABCAR.DAT, tipo 1) entram na mesma lista, depois
destas, com o código `CAT:<código>` (`usar_catalogo`). A origem delas guarda também a descrição: o projeto aberto num
computador sem o catálogo continua reconhecendo e editando a parede.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from estructo.unidades import formatar_numero

FONTE = "NBR 6120:2019, Tabela 2 (alvenaria estrutural, pior caso; 2 cm de revestimento por face)"
FONTE_DIVISORIAS = "NBR 6120:2019, Tabela 3 (divisórias e caixilhos)"
ALTURA_PADRAO = 2.80          # m, sugestão da janela para paredes (o usuário digita a do projeto)


@dataclass(frozen=True)
class Alvenaria:
    codigo: str
    descricao: str
    espessura_cm: float           # espessura nominal do bloco (sem revestimento)
    peso: float                   # kN/m² de parede, já com 2 cm de revestimento em cada face
    altura_padrao: float = ALTURA_PADRAO
    fonte: str = FONTE


ALVENARIAS = (
    Alvenaria("CER14", "Bloco cerâmico 14 cm", 14.0, 2.7),
    Alvenaria("CER19", "Bloco cerâmico 19 cm", 19.0, 3.1),
    Alvenaria("CON14", "Bloco de concreto 14 cm", 14.0, 2.7),
    Alvenaria("CON19", "Bloco de concreto 19 cm", 19.0, 3.4),
    Alvenaria("PARAP", "Parapeito, bloco de concreto 19 cm", 19.0, 3.4, 1.10),
    Alvenaria("DRY", "Drywall", 0.0, 0.5, fonte=FONTE_DIVISORIAS),
    Alvenaria("CXALU", "Caixilho de alumínio", 0.0, 0.2, fonte=FONTE_DIVISORIAS),
    Alvenaria("CXFER", "Caixilho de ferro", 0.0, 0.3, fonte=FONTE_DIVISORIAS),
    Alvenaria("CXPP", "Caixilho de piso a piso (h ≤ 4,0 m)", 0.0, 0.5, fonte=FONTE_DIVISORIAS),
)
POR_CODIGO = {a.codigo: a for a in ALVENARIAS}
PREFIXO_CATALOGO = "CAT:"
SEPARADOR_PESO = "|"            # «CAT:BLOCO14|2.9»: o mesmo código com o peso guardado na carga, diferente do catálogo
FONTE_CATALOGO = "Catálogo de cargas por código"
_DO_CATALOGO: dict[str, Alvenaria] = {}


def usar_catalogo(paredes) -> None:
    """Põe na lista as paredes do catálogo por código: (código, descrição, kN/m²) de cada uma. As que já estavam
    ficam (podem ter vindo de uma carga do projeto); a de mesmo código passa a valer pelo catálogo."""
    for codigo, descricao_, peso in paredes:
        _DO_CATALOGO[PREFIXO_CATALOGO + codigo] = _parede_do_catalogo(PREFIXO_CATALOGO + codigo, descricao_, peso)


def _parede_do_catalogo(codigo: str, descricao_: str, peso: float) -> Alvenaria:
    return Alvenaria(codigo, descricao_, 0.0, peso,
                     fonte=f"{FONTE_CATALOGO}: {_codigo_visivel(codigo)}")


def _codigo_visivel(codigo: str) -> str:
    base, separador, _peso = codigo.removeprefix(PREFIXO_CATALOGO).partition(SEPARADOR_PESO)
    return base + (" (peso da carga lançada)" if separador else "")


def paredes_disponiveis() -> tuple[Alvenaria, ...]:
    """As paredes que as janelas oferecem: as pré-definidas e as do catálogo por código."""
    return (*ALVENARIAS, *_DO_CATALOGO.values())


def alvenaria(codigo: str) -> Alvenaria:
    a = POR_CODIGO.get(codigo) or _DO_CATALOGO.get(codigo)
    if a is None:
        raise ValueError(f"parede desconhecida: {codigo}")
    return a


def carga_linear(codigo: str, altura: float) -> float:
    """q = γ × h (kN/m), altura em metros (positiva e finita)."""
    if not (isinstance(altura, (int, float)) and math.isfinite(altura) and altura > 0.0):
        raise ValueError("a altura da parede precisa ser positiva")
    a = alvenaria(codigo)
    if codigo == "CXPP" and altura > 4.0:
        raise ValueError("caixilho de piso a piso só até 4,0 m de altura (NBR 6120:2019, Tabela 3)")
    return a.peso * float(altura)


def origem(codigo: str, altura: float) -> dict:
    a = alvenaria(codigo)
    o = {"alvenaria": a.codigo, "altura": float(altura), "peso": a.peso, "fonte": a.fonte}
    return {**o, "descricao": a.descricao} if codigo.startswith(PREFIXO_CATALOGO) else o


def descricao(codigo: str, altura: float) -> str:
    """«Bloco cerâmico 14 cm, h = 2,80 m» (vírgula decimal, como os campos da tela)."""
    return f"{alvenaria(codigo).descricao}, h = {altura:.2f} m".replace(".", ",")


def rotulo(a: Alvenaria) -> str:
    """O texto da lista das janelas; a do catálogo leva o código na frente e o peso com duas casas (2,55 kN/m²)."""
    if a.codigo.startswith(PREFIXO_CATALOGO):
        return f"{_codigo_visivel(a.codigo)}: {a.descricao} ({formatar_numero(a.peso, 2)} kN/m²)"
    return f"{a.descricao} ({formatar_numero(a.peso, 1)} kN/m²)"


def da_origem(origem_carga) -> tuple[str, float] | None:
    """(código, altura) se a carga veio de uma parede pré-definida ou do catálogo por código; None se não. A parede do
    catálogo que esta instalação não tem volta à lista com o peso e a descrição guardados na própria carga; se o
    catálogo daqui tem o mesmo código com outro peso, a da carga entra como item próprio (vale o peso da carga)."""
    if not isinstance(origem_carga, dict):
        return None
    codigo = origem_carga.get("alvenaria")
    try:
        altura = float(origem_carga.get("altura", 0.0))
        if codigo in POR_CODIGO:
            return codigo, altura
        if isinstance(codigo, str) and codigo.startswith(PREFIXO_CATALOGO):
            peso = float(origem_carga["peso"])
            if not (math.isfinite(peso) and peso > 0):
                return None
            do_catalogo = _DO_CATALOGO.get(codigo)
            if do_catalogo is not None and not math.isclose(do_catalogo.peso, peso, rel_tol=1e-9):
                codigo = f"{codigo.split(SEPARADOR_PESO)[0]}{SEPARADOR_PESO}{peso!r}"
            if codigo not in _DO_CATALOGO:
                _DO_CATALOGO[codigo] = _parede_do_catalogo(codigo, str(origem_carga.get("descricao") or codigo), peso)
            return codigo, altura
    except (KeyError, TypeError, ValueError):
        return None
    return None
