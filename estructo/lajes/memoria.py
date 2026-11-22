"""Memória do dimensionamento de uma laje maciça, passo a passo (fatia 4 de lajes, 22/11/2026). Sem Qt.

Pedido do Eng. Rodrigo: o dimensionamento tem que mostrar com transparência de onde vem cada esforço e como ele é
tratado até a armadura. Para cada camada: as faixas da grelha consideradas, o pico (barra, estação, combinação,
M da barra e largura), o agrupamento das faixas (%M1/%M2, D-444), o Md adotado, a altura útil, As calculada e mínima
(com a regra), a bitola e o espaçamento escolhidos e a As efetiva. Momentos na unidade de apresentação do projeto.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from estructo import unidades as un
from estructo.lajes import dimensionamento as dm
from estructo.lajes import faixas as fx
from estructo.lajes.painel import oposto


@dataclass
class ItemMemoria:
    titulo: str
    linhas: list = field(default_factory=list)
    ok: bool = True
    papel: str = ""
    direcao: str = ""
    lado: str = ""


def _n(v: float, casas: int = 2) -> str:
    return f"{v:.{casas}f}".replace(".", ",")


class _Fmt:
    def __init__(self):
        self.um = un.unidade_de_apresentacao("momento")

    def m(self, v_kn: float, por_metro: bool = True) -> str:
        return f"{_n(un.de_interna(v_kn, 'momento', self.um))} {self.um}" + ("/m" if por_metro else "")


def _faixas_txt(faixas, eixo: str) -> str:
    if not faixas:
        return "nenhuma faixa"
    a, b = faixas[0], faixas[-1]
    larg = sorted({round(f.largura, 3) for f in faixas})
    lt = " a ".join(_n(x) for x in (larg[0], larg[-1])) if len(larg) > 1 else _n(larg[0])
    return f"{len(faixas)} alinhamento(s) da malha, {eixo} = {_n(a.coord)} a {_n(b.coord)} m, b = {lt} m"


def _pico_txt(f, fmt: _Fmt, eixo: str) -> str:
    return (f"pico na faixa {eixo} = {_n(f.coord)} m: m = M/b = {fmt.m(f.m_barra, False)} / {_n(f.largura)} m = "
            f"{fmt.m(abs(f.m_barra) / f.largura)} (barra {f.barra_id}, ponto ({_n(f.ponto[0])}; {_n(f.ponto[1])}) m, "
            f"{f.combinacao})")


def _armadura(cam: dm.Camada, fmt: _Fmt, h: float, cob: float, posicao: str) -> list[str]:
    s = [f"Md = {fmt.m(cam.md)}",
         f"d = {_n(cam.d * 100, 1)} cm (h = {_n(h * 100, 0)} cm, c = {_n(cob * 100, 1)} cm, {posicao})",
         f"As,calc = {_n(cam.as_calc)} cm²/m (flexão simples, NBR 6118:2023 17.2, faixa de 1 m)",
         f"As,mín = {_n(cam.as_min)} cm²/m ({cam.regra_min})",
         f"As,nec = {_n(cam.as_necessaria)} cm²/m ({'cálculo' if cam.as_calc >= cam.as_min else 'mínima'} governa)",
         f"adotado ø{cam.bitola:g} c/{round(cam.espacamento * 100)}: As,ef = {_n(cam.as_efetiva)} cm²/m "
         f"(s ≤ {round(cam.s_max * 100)} cm, NBR 6118:2023 20.1) "
         + ("OK" if cam.ok else "INSUFICIENTE")]
    return s + [f"aviso: {a}" for a in cam.avisos]


def memoria_laje(lp, vizinhas: dict | None = None) -> list[ItemMemoria]:
    """Os itens da memória da laje processada `lp` (`lajes.processamento.LajeProcessada`). `vizinhas`: laje_id →
    LajeProcessada, para o negativo de continuidade (o momento da outra laje)."""
    if lp.dimensionamento is None:
        return [ItemMemoria(lp.nome, [lp.erro or "laje sem dimensionamento"], ok=False)]
    fmt = _Fmt()
    pa, mom, dim = lp.painel, lp.momentos, lp.dimensionamento
    cob = dim.parametros.cobrimento
    saida = [ItemMemoria(f"{lp.nome}: dados", [
        f"vãos entre eixos {_n(pa.vao_x)} × {_n(pa.vao_y)} m, λ = {_n(pa.lam)}: "
        + (f"armada em uma direção (λ > {_n(pa.lambda_lim)})" if pa.uma_direcao else "armada em duas direções"),
        f"h = {_n(pa.h * 100, 0)} cm, fck = {_n(dim.parametros.fck, 0)} MPa, c = {_n(cob * 100, 1)} cm",
        f"esforços: grelha do pavimento, envoltória das combinações de ELU, por metro (M da barra / largura "
        f"tributária); {mom.barras} barras da laje"])]
    d_baixo = max((c.d for c in dim.camadas if c.face == dm.INFERIOR), default=0.0)
    regs = fx.desenho_da_laje(lp, 0.0, vizinhas) if getattr(lp, "faixas_editadas", None) else []
    for cam in dim.camadas:
        it = ItemMemoria("", ok=cam.ok, papel=cam.papel, direcao=cam.direcao, lado=cam.lado)
        if cam.face == dm.INFERIOR:
            eixo = "y" if cam.direcao == "x" else "x"
            it.titulo = f"{cam.papel.capitalize()}: barras em {cam.direcao}, face inferior"
            g = mom.agrupamentos.get(cam.direcao)
            if g is not None and g.faixas:
                it.linhas.append("faixas: " + _faixas_txt(g.faixas, eixo))
                it.linhas.append(_pico_txt(g.pico, fmt, eixo))
                z0, z1 = g.faixa_zona()
                it.linhas.append(
                    f"agrupamento (TQS, %M1 = {_n(g.pm1)}, %M2 = {_n(g.pm2)}; D-444): Mmáx = {fmt.m(g.m_max)}, "
                    f"média ponderada = {fmt.m(g.media)}, M̄ = maior(%M1·Mmáx; média) = {fmt.m(g.m_barra_media)}, "
                    f"Mlim = M̄·(1 + %M2) = {fmt.m(g.m_lim)}")
                it.linhas.append(f"zona do máximo: {eixo} = {_n(z0)} a {_n(z1)} m ({len(g.zona_max)} faixa(s)), "
                                 f"Md = Mmáx = {fmt.m(g.md_zona_max)}")
                if g.demais:
                    como = "por M̄, como o TQS" if g.regra_demais == fx.DEMAIS_MEDIA else \
                        "pelo maior momento entre elas (critério «maior das demais»)"
                    acima = [f for f in g.demais if f.m > g.md_demais + 1e-9]
                    it.linhas.append(f"demais {len(g.demais)} faixa(s): igualadas {como}, {fmt.m(g.md_demais)}"
                                     + (f"; {len(acima)} delas com m até {fmt.m(max(f.m for f in acima))} "
                                        f"(dentro da tolerância %M2)" if acima else ""))
                hom = fx.homogeneizar(g, cam, pa, dim.parametros)
                if hom.separar:
                    it.linhas.append(f"homogeneização: {hom.motivo}; demais faixas com ø{hom.bitola:g} "
                                     f"c/{round(hom.espacamento * 100)} (As,ef = {_n(dm.area_barra(hom.bitola) / hom.espacamento)} cm²/m)")
                else:
                    it.linhas.append(f"homogeneização: uma faixa só na laje, com o Md do máximo ({hom.motivo})")
                it.linhas.append("o detalhamento arma cada região com a sua armadura (zona do máximo e demais "
                                 "separadas)" if hom.separar else "o detalhamento usa a armadura do máximo na laje inteira")
            else:
                it.linhas.append("sem momento positivo na grelha nesta direção: só a armadura mínima")
        elif cam.papel == dm.NEGATIVA_CONTINUIDADE:
            eixo = "y" if cam.direcao == "x" else "x"
            ap = pa.apoios[cam.lado]
            it.titulo = f"{cam.papel.capitalize()}: sobre {ap.viga}, entre {lp.nome} e {ap.vizinha}"
            ma = mom.negativo.get(cam.lado, 0.0)
            outra = (vizinhas or {}).get(ap.vizinha_id)
            mb = outra.momentos.negativo.get(oposto(cam.lado), 0.0) if outra is not None and outra.momentos else None
            fs = mom.faixas.get(cam.lado, [])
            if fs:
                it.linhas.append(f"faixas junto de {ap.viga} em {lp.nome}: " + _faixas_txt(fs, eixo))
                it.linhas.append(_pico_txt(max(fs, key=lambda f: f.m), fmt, eixo))
            it.linhas.append(f"{lp.nome}: {fmt.m(ma)}; {ap.vizinha}: "
                             + (fmt.m(mb) if mb is not None else "—")
                             + " → Md = o maior (hipótese conservadora da D-443)")
        else:
            eixo = "y" if cam.direcao == "x" else "x"
            ap = pa.apoios[cam.lado]
            it.titulo = f"{cam.papel.capitalize()} {cam.lado}: sobre {ap.viga}, barras em {cam.direcao}"
            fs = mom.faixas.get(cam.lado, [])
            if fs:
                it.linhas.append(f"faixas a até b/2 + uma malha do eixo de {ap.viga}: " + _faixas_txt(fs, eixo))
                it.linhas.append(_pico_txt(max(fs, key=lambda f: f.m), fmt, eixo))
            else:
                it.linhas.append(f"sem momento negativo na grelha junto de {ap.viga}: só a armadura mínima")
        h = pa.h
        if cam.papel == dm.NEGATIVA_CONTINUIDADE:
            h = min(h, (vizinhas or {}).get(pa.apoios[cam.lado].vizinha_id, lp).painel.h)
        if cam.face == dm.INFERIOR:
            posicao = "camada de baixo, d = h − c − ø/2" if cam.d >= d_baixo - 1e-9 else \
                "camada de cima, d = h − c − ø de baixo − ø/2"
        else:
            posicao = "face superior, d = h − c − ø/2"
        it.linhas += _armadura(cam, fmt, h, cob, posicao)
        chave = cam.direcao if cam.face == dm.INFERIOR else cam.lado
        editadas = [r for r in regs if r.editada and r.chave == chave and r.laje_id == lp.laje_id]
        if editadas:
            it.linhas += _editadas_txt(editadas, fmt, "y" if cam.direcao == "x" else "x")
            it.ok = it.ok and all(r.as_efetiva >= r.as_ - 1e-6 for r in editadas)
        saida.append(it)
    return saida


def _editadas_txt(regs, fmt: _Fmt, eixo: str) -> list[str]:
    """As faixas editadas pelo engenheiro na planta (Laje.faixas_editadas): elas substituem as automáticas da camada,
    e o Md de cada uma é o maior pico dos alinhamentos da grelha dentro dela."""
    linhas = [f"faixas editadas na planta ({len(regs)}): substituem as automáticas acima no detalhamento"]
    for i, r in enumerate(sorted(regs, key=lambda x: x.intervalos[1][0]), 1):
        (a0, a1), (t0, t1) = r.intervalos
        pk = r.pico
        origem = (f"pico {fmt.m(pk.m)} no alinhamento {eixo} = {_n(pk.coord)} m (barra {pk.barra_id}, {pk.combinacao})"
                  if pk is not None else "sem alinhamento da grelha dentro: Md = 0, armadura mínima")
        escolha = "escolhida no «Usar»" if r.armadura_fixa else "automática"
        linhas.append(f"  {i}) {eixo} = {_n(t0)} a {_n(t1)} m, barras de {_n(a0)} a {_n(a1)} m, "
                      f"{len(r.alinhamentos)} alinhamento(s); {origem}; Md = {fmt.m(r.md)}; "
                      f"As,nec = {_n(r.as_)} cm²/m; ø{r.bitola:g} c/{_n(r.espacamento * 100, 1)} ({escolha}): "
                      f"As,ef = {_n(r.as_efetiva)} cm²/m "
                      + ("OK" if r.as_efetiva >= r.as_ - 1e-6 else "INSUFICIENTE"))
    return linhas


def texto(itens: list[ItemMemoria]) -> str:
    return "\n\n".join(it.titulo + "\n" + "\n".join(f"  {ln}" for ln in it.linhas) for it in itens)
