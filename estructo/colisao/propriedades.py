"""Propriedades da barra escolhida no 3D, para o painel da janela «Ferros em 3D» (pedido do Eng. Rodrigo de
27/11/2026: «selecionar uma barra no 3D e as propriedades dela serem mostradas no painel»). Sem Qt.

Comprimento pela curva exata (`barra3d.curva`: retos + arcos no raio do eixo, pino da NBR 6118:2023 9.4.2.3/9.4.6.1);
massa pela massa linear nominal da NBR 7480 (`ferros.massa_linear`)."""
from __future__ import annotations

from estructo.colisao import barra3d as b3
from estructo.desenho import barra as br
from estructo.desenho.ferros import massa_linear

NOMES_ACO = {"50A": "CA-50", "60A": "CA-60"}


def _num(v: float, casas: int | None = None) -> str:
    texto = f"{v:.{casas}f}" if casas is not None else f"{v:g}"
    return texto.replace(".", ",")


def comprimento(b: b3.Barra3D) -> float:
    """m, desenvolvido pela curva exata."""
    return b3.comprimento_desenvolvido(b)


def peso(b: b3.Barra3D) -> float:
    """kg: massa linear nominal (NBR 7480) × comprimento desenvolvido."""
    return massa_linear(b.bitola) * comprimento(b)


def _pino(b: b3.Barra3D) -> str:
    if b.pino is not None:
        return f"{_num(b.pino)} mm"
    uso = "estribo" if b.papel == "estribo" or b.uso == "estribo" else "longitudinal"
    try:
        d = br.pino_minimo(b.bitola, b.aco, uso)
    except ValueError:
        d = None
    return "—" if d is None else f"{_num(round(d, 1))} mm (norma)"


def propriedades(b: b3.Barra3D) -> list[tuple[str, str]]:
    """(rótulo, valor) da barra, na ordem do painel."""
    dobras = sum(1 for t in b3.curva(b) if isinstance(t, b3.Arco))
    forma = f"{'fechada' if b.fechada else 'aberta'}, "
    forma += "reta" if dobras == 0 and not b.fechada else f"{dobras} dobra{'s' if dobras != 1 else ''}"
    return [("Posição", f"N{b.marca}" if b.marca is not None else "—"),
            ("Elemento", b.elemento or "—"),
            ("Bitola", f"ø{_num(b.bitola)} mm"),
            ("Aço", NOMES_ACO.get(b.aco, b.aco)),
            ("Uso", (b.uso or "—").capitalize()),
            ("Forma", forma),
            ("Comprimento", f"{_num(comprimento(b), 3)} m"),
            ("Pino de dobra", _pino(b)),
            ("Diâmetro envolvente", f"{_num(round(b.diametro(True), 2))} mm"),
            ("Peso", f"{_num(peso(b), 2)} kg")]


def resumo(barras) -> tuple[int, float, float]:
    """(quantidade, comprimento total m, peso total kg) de várias barras."""
    barras = list(barras)
    return len(barras), sum(comprimento(b) for b in barras), sum(peso(b) for b in barras)


def iguais(b: b3.Barra3D, barras) -> int:
    """Quantas barras da vista têm a mesma posição (marca) no mesmo elemento."""
    if b.marca is None:
        return 1
    return sum(1 for x in barras if x.marca == b.marca and x.elemento == b.elemento)
